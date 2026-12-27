"""Reproduce the X-T5 4.32 AF-C tracking findings from official update files.

    cargo build -p fujimod-firmware --bin fujimod-decompress
    python afc_tracking.py unpack xt5 FWUP0030.DAT OUT --decompress target/debug/fujimod-decompress
    python afc_tracking.py unpack xh2s FWUP0027.DAT OUT --decompress target/debug/fujimod-decompress
    python afc_tracking.py constants OUT
    python afc_tracking.py compare OUT
    python afc_tracking.py callers OUT 0x1550c6c 0x1550d10 0x1550db4

The update and everything unpacked from it are Fujifilm's: keep OUT outside Git.
"""

import argparse
import hashlib
import struct
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

STORE_OFFSET = 0xC0274
STORE_SIZE = 814080


@dataclass(frozen=True)
class Section:
    offset: int
    address: int
    sha256: str


@dataclass(frozen=True)
class Body:
    update_sha256: str
    main: Section
    app: Section
    store_sha256: str


# Addresses, offsets and hashes are those in catalog/firmware/*/xp5-boot/streams.toml
# and the configuration entry of settings.generated.json.
BODIES = {
    "xt5": Body(
        "99b8b71607b5cc94435447b704427c780669b94758e8cc8ffbc136f0ced885f9",
        Section(
            3146356,
            0x1101000,
            "5b2efc49ac1920e852a83320e38954388913887a0d07cdb921ee6d471baf3a2f",
        ),
        Section(
            8520308,
            0x28EB000,
            "17d9daedeab793a7f24d27b2d2521dc59d713e6d2cfbf318e7cb453d5d2bf7f6",
        ),
        "5ee63de96d2002bc670b3148c8176879371bfca83605134f993589a40332bd31",
    ),
    "xh2s": Body(
        "87c566c1ff6343e4c7463a4ef968183f41d1f24cc63d610433d3a387b13f731b",
        Section(
            3146356,
            21106688,
            "a32a90b7efefaebcf3b9c3f076cb23f82c1f4dda45bf828a024487fc0fb06c16",
        ),
        Section(
            8651380,
            46964736,
            "86c8c9f01ae6840f791bffea050e8442ff9e967b6b7cbbb7f9d8141dd41d764f",
        ),
        "cdfcbae5044d2da5df41ac68bbe532998d11778e7f805b36465df873b5ff0311",
    ),
}

# The sensitivity formula in each body; the surrounding tracking code is laid out alike.
XT5_FORMULA = 0x3096738
XH2S_FORMULA = 0x3469208
XT5_TRACKER = range(0x3080000, 0x30A0000, 4)
XT5_READ_BYTE = 0x14951A4
XH2S_READ_BYTE = 0x17BAC60
# The 16-bit reader follows the byte reader at the same distance in both bodies.
READ_HALF_DELTA = 0x14


def checked(data: bytes, expected: str, name: str) -> bytes:
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f"{name}: SHA-256 {actual}, expected {expected}")
    return data


def unpack(body_name: str, update: Path, out: Path, decompress: Path) -> None:
    body = BODIES[body_name]
    data = checked(update.read_bytes(), body.update_sha256, str(update))
    plain = data.translate(bytes(255 - value for value in range(256)))
    folder = out / body_name
    folder.mkdir(parents=True, exist_ok=True)
    store = plain[STORE_OFFSET : STORE_OFFSET + STORE_SIZE]
    (folder / "store.bin").write_bytes(checked(store, body.store_sha256, "store"))
    for name, section in (("main", body.main), ("app", body.app)):
        result = subprocess.run(
            [decompress],
            input=plain[section.offset :],
            stdout=subprocess.PIPE,
            check=True,
        )
        (folder / f"{name}.bin").write_bytes(
            checked(result.stdout, section.sha256, name)
        )
    print(f"{body_name}: every hash matches; written to {folder}")


def words(path: Path) -> tuple[int, ...]:
    data = path.read_bytes()
    return struct.unpack(f"<{len(data) // 4}I", data[: len(data) // 4 * 4])


def branch_target(word: int, address: int) -> int | None:
    """The target of an AArch64 B or BL."""
    if word >> 26 not in {0x05, 0x25}:
        return None
    offset = word & 0x3FFFFFF
    return address + 4 * (offset - ((offset >> 25) << 26))


def callers(out: Path, targets: set[int]) -> None:
    body = BODIES["xt5"]
    for name, section in (("main", body.main), ("app", body.app)):
        for index, word in enumerate(words(out / "xt5" / f"{name}.bin")):
            address = section.address + 4 * index
            target = branch_target(word, address)
            if target in targets:
                print(f"{target:#x} <- {address:#x}")


def constants(out: Path) -> None:
    store = (out / "xt5" / "store.bin").read_bytes()
    square, linear, base, alternate = store[0x50A6:0x50AA]
    print("sensitivity  hold ms  hold ms, tracking modes 1 and 3")
    for level in range(5):
        scaled = 2 * level * linear if level <= 2 else 5 * level * linear // 2
        hold = square * level * level // 10 + scaled + base
        other = alternate * (100 << level) // 100 if level else 0
        print(f"{level:11}  {hold:7}  {other}")
    print("speed level constants (off, low, high)")
    for first in (0x50AC, 0x50B0, 0x50B4, 0x50B8, 0x50BC, 0x50C0, 0x50C4):
        print(f"  {first:#x}: {', '.join(map(str, store[first : first + 3]))}")


def constant_reads(
    code: tuple[int, ...], base: int, addresses: range, read_byte: int
) -> Iterator[tuple[int, int]]:
    """Constant IDs and widths passed to the byte and 16-bit store readers."""
    widths = {read_byte: 1, read_byte + READ_HALF_DELTA: 2}
    for address in addresses:
        index = (address - base) // 4
        if code[index] >> 26 != 0x25:
            continue
        width = widths.get(branch_target(code[index], address) or 0)
        if width is None:
            continue
        high = 0
        for word in reversed(code[index - 6 : index]):
            if word >> 26 == 0x25:
                break
            immediate = (word >> 5) & 0xFFFF
            if word & 0xFFE0001F == 0x72A00000:  # movk w0, #immediate, lsl #16
                high = immediate << 16
            elif word & 0xFFE0001F == 0x52A00000:  # mov w0, #immediate, lsl #16
                yield immediate << 16, width
                break
            elif word & 0xFFE0001F == 0x52800000:  # mov w0, #immediate
                yield high | immediate, width
                break


def compare(out: Path) -> None:
    shift = XH2S_FORMULA - XT5_FORMULA
    xh2s_tracker = range(XT5_TRACKER.start + shift, XT5_TRACKER.stop + shift, 4)
    xt5 = dict(
        constant_reads(
            words(out / "xt5" / "app.bin"),
            BODIES["xt5"].app.address,
            XT5_TRACKER,
            XT5_READ_BYTE,
        )
    )
    xh2s = dict(
        constant_reads(
            words(out / "xh2s" / "app.bin"),
            BODIES["xh2s"].app.address,
            xh2s_tracker,
            XH2S_READ_BYTE,
        )
    )
    stores = [(out / name / "store.bin").read_bytes() for name in ("xt5", "xh2s")]
    shared = [
        key for key in sorted(xt5.keys() & xh2s.keys()) if key + xt5[key] <= STORE_SIZE
    ]
    print(f"IDs: X-T5 {len(xt5)}, X-H2S {len(xh2s)}, comparable {len(shared)}")
    print("differing: ID, X-T5, X-H2S")
    for key in shared:
        left, right = (
            int.from_bytes(store[key : key + xt5[key]], "little") for store in stores
        )
        if left != right:
            print(f"  {key:#x}: {left}, {right}")
    print(
        f"0x50a6-0x50c7 identical: {stores[0][0x50A6:0x50C8] == stores[1][0x50A6:0x50C8]}"
    )


class Arguments(argparse.Namespace):
    command: str
    body: str
    update: Path
    out: Path
    decompress: Path
    addresses: list[int]


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    command = commands.add_parser("unpack")
    command.add_argument("body", choices=sorted(BODIES))
    command.add_argument("update", type=Path)
    command.add_argument("out", type=Path)
    command.add_argument("--decompress", type=Path, required=True)
    for name in ("constants", "compare"):
        commands.add_parser(name).add_argument("out", type=Path)
    command = commands.add_parser("callers")
    command.add_argument("out", type=Path)
    command.add_argument("addresses", nargs="+", type=lambda text: int(text, 0))
    arguments = parser.parse_args(namespace=Arguments())
    if arguments.command == "unpack":
        unpack(arguments.body, arguments.update, arguments.out, arguments.decompress)
    elif arguments.command == "constants":
        constants(arguments.out)
    elif arguments.command == "compare":
        compare(arguments.out)
    else:
        callers(arguments.out, set(arguments.addresses))


if __name__ == "__main__":
    main()
