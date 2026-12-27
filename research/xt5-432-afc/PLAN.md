# Plan

## 1. Measure hold times on a stock X-T5 (next)

Check the hold-time table before changing any firmware.

**Setup**

- X-T5 on 4.32 with the XF50-140mm at about 100 mm and f/2.8, on a tripod, OIS off.
- Detailed subject at about 5 m; textured board ready at about 3.5 m.
- AF-C, single point. Face/eye detection, subject detection, PRE-AF and the AF
  range limiter off. AF-C priority set to release.
- CH at 15 fps, mechanical shutter, JPEG only, 1/500 s or faster.
- AF-C custom SET 6 with speed 0 and zone AUTO. Change only the sensitivity.

**Runs**

Three each at sensitivity 0, 2 and 4. Hold the burst on the subject for one
second, slide the board over the focus point, and keep it there for four seconds.

**Expected frames before focus starts to move**

| Sensitivity | Usual formula | Modes 1 and 3 |
| --- | --- | --- |
| 0 | 0 | 0 |
| 2 | 11 | 11 |
| 4 | 26 | 45 |

Lens movement and processing add some delay, so compare the differences between
levels. If the levels barely differ, the static reading is wrong.

**Lens check (optional)**

Two runs each at sensitivity 0 and 4 with the 18-55mm at 55 mm, subject at 3 m
and board at 1.5 m. The gap between the levels should be about the same.

**Result:** not run yet.

## 2. Finish the static work

- Identify tracking modes 1 and 3.
- Trace the constants marked "not traced".
- Find whether the camera's saved store overrides any of these constants.

## 3. Work out a reversible change

Only if step 1 supports the hold-time reading. Find a way to change the
constants in memory that a power cycle undoes, and review it before use.

## 4. Test changes for sports

Compare changes with stock on a repeatable moving subject, one at a time:

- hold times between menu levels, such as 150 ms
- higher speed limits for "high"
- the X-H2S values that differ
