# X-T5 4.32 AF-C tracking settings

What the three AF-C custom settings do inside X-T5 firmware 4.32, and how the
same code is tuned on the X-H2S 7.30. The aim is better autofocus for sports.

**Status: static analysis only.** Nothing here has been tested on a camera.
[PLAN.md](PLAN.md) describes the first test and the steps after it.

## Findings

### Tracking sensitivity is a hold time

The tracker adds this time to a stored timestamp and compares the result with
the current frame's, to decide whether to keep holding a lost subject.

| Level | Hold time | Tracking modes 1 and 3 |
| --- | --- | --- |
| 0 | 1 ms | 0 ms |
| 1 | 351 ms | 376 ms |
| 2 | 701 ms | 752 ms |
| 3 | 1313 ms | 1504 ms |
| 4 | 1751 ms | 3008 ms |

The usual formula, at `0x3096738`, uses constants `a` = `0x50a6` (0), `b` =
`0x50a7` (175) and `c` = `0x50a8` (1):

- levels 0 to 2: `a * level² / 10 + 2 * b * level + c`
- higher levels: `a * level² / 10 + 5 * b * level / 2 + c`

Tracking modes 1 and 3 (byte 4 of the tracker's frame record) instead use
`188 * 2^level`, with 188 from `0x50a9`, and 0 for level 0. We have
not identified what those modes are.

The unit is milliseconds because the timestamps include half the exposure
time, which the code derives as `100000 / (100 * 2^Tv)`.

### Speed tracking sensitivity selects motion limits

| Constants | Off | Low | High | Use |
| --- | --- | --- | --- | --- |
| `0x50ac`-`0x50ae` | 25 | 35 | 50 | ×1000: subject speed above which the track state resets |
| `0x50b0`-`0x50b2` | 10 | 12 | 15 | ×1000: limit used by the motion prediction |
| `0x50b4`-`0x50b6` | 78 | 100 | 125 | not traced |
| `0x50b8`-`0x50ba` | 4 | 15 | 20 | not traced |
| `0x50bc`-`0x50be` | 51 | 46 | 41 | not traced |
| `0x50c0`-`0x50c2` | 100 | 128 | 150 | allowed deviation from the prediction |
| `0x50c4`-`0x50c6` | 2 | 1 | 1 | not traced |

The code also multiplies two step limits by 1, 1.2 or 1.5.

### Zone area switching is a three-way choice

The tracker only compares it with 0 (center), 1 (auto) and 2 (front).

### Values beyond the menu

- The menu's conversion accepts only sensitivity 0-4, speed 0-2 and zone 0-2.
- We found no limit on sensitivity in the tracker. Level 5 would give 2188 ms.
- Speed 3 mostly takes the "off" branch, so it is not a faster setting.
- `0x50ac`-`0x50ae` are multiplied by 1000 into 16 bits: values above 65 wrap.

### X-H2S 7.30

The matching sensitivity formula is at `0x3469208`. It and the three speed
branches have the same instructions and constant IDs, and `0x50a6`-`0x50c7`
hold identical values.

Of 661 tracker constants we could compare, 15 differ. Several, such as `0x1c004`
(7740 and 6240), look like image-size scaling. These may affect behaviour:

| ID | X-T5 | X-H2S | Use |
| --- | --- | --- | --- |
| `0x4ef4` | 20 | 8 | added to a tracker threshold in one mode |
| `0x5153` | 7 | 1 | smallest focus change that counts as movement |
| `0x535a` | 5 | 10 | not traced |
| `0x535c` | 0 | 50 | ×1000: a threshold, not traced further |
| `0x535e` | 50 | 10 | ×10: longest gap in ms between two frames |
| `0x57fc` | 1 | 3 | not traced |

This suggests that the X-H2S's advantage comes mostly from elsewhere, such as
its faster sensor readout. That is an inference: subject detection and focus
measurement were not compared.

## Path from the menu to the tracker

| Step | Sensitivity | Speed | Zone |
| --- | --- | --- | --- |
| Setting IDs, sets 1-6 | `0x74e`-`0x753` | `0x756`-`0x75b` | `0x75e`-`0x763` |
| Active value | `0x25bcd28` | `0x25bcd2c` | `0x25bcd30` |
| AF context reader | `0x1559dec` | `0x1559e14` | `0x1559e3c` |
| Reader used by AF code | `0x1550c6c` | `0x1550d10` | `0x1550db4` |
| Tracker copy, per frame | `0x44ce424` | `0x44ce425` | `0x44ce426` |

`0x3094ebc` prepares the tracker's parameters for each frame, and `0x3098c18`
does the tracking.

Constant ID `N` is byte `N` of the factory configuration store, at `0xC0274` in
the bit-inverted update. A camera's saved store can override factory values,
so a body's live values may differ.

## Reproducing

`afc_tracking.py` needs only Python and the repository's decompressor. It checks
every file against the catalogued hashes. Download links are the `xt5-432` and
`xh2s-730` entries in `configurations/firmware-downloads.json`.

```sh
cargo build -p fujimod-firmware --bin fujimod-decompress
python afc_tracking.py unpack xt5 FWUP0030.DAT OUT --decompress target/debug/fujimod-decompress
python afc_tracking.py unpack xh2s FWUP0027.DAT OUT --decompress target/debug/fujimod-decompress
python afc_tracking.py constants OUT
python afc_tracking.py compare OUT
```

Keep `OUT` outside Git: the updates and their contents are Fujifilm's. The
addresses above came from reading the unpacked `app.bin` (loaded at
`0x28eb000`) and `main.bin` (`0x1101000`) in a disassembler.
