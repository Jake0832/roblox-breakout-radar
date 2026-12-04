# Roblox Breakout Radar

[![make.fun · u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Jake0832/roblox-breakout-radar/rank.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/Jake0832/roblox-breakout-radar/reward.svg)](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4?utm_source=github&utm_medium=readme&utm_campaign=u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

A forecaster that reads one Roblox snapshot and ranks the undervisited
games (under 25,000 total visits) most likely to pass 100,000 visits
within the next 30 days. Entry for the make.fun bounty
[Undervisited Radar: Rank the Next Roblox Breakout](https://make.fun/bounty/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4).

## How it works

`main.py` (Python 3.13 stdlib only, no network, deterministic) reads the
snapshot from `/input/<id>.in` and writes `{"ranked": [...]}` to
`/output/<id>.out`.

1. **Growth rate, robustly.** For each eligible game, fit a Theil–Sen
   slope to `log(daily_visits + 1)` over the days since its release
   (at most 14). Using only post-release days keeps pre-release zeros
   out of the fit, and the median pairwise slope ignores one-day spikes
   that fade within days.
2. **Shrinkage.** Each slope is shrunk toward the platform-wide median
   slope — more when the game has only a few days of history — then
   clipped to [-0.02, 0.15] per day, and the fitted end level is
   projected forward 30 days at that rate.
3. **Staying power.** The projection is weighted by the favorites share
   and the average session length, the snapshot's noisy signals of
   whether growth keeps going.
4. **Week kind.** The platform-wide drift (median ratio of the last 3
   days to the earlier days) sets how many picks to emit: below 0.91
   the whole platform is falling and nothing breaks out, so the answer
   is the empty list; quiet weeks get 3 picks, normal weeks 6, viral
   weeks 10. Only games predicted to clear 100,000 visits are picked.

## Validation on the public examples

Scored with the kit's reference checker (`node
examples/reference/checker/pack/main.ts`), bar 0.4:

| case | score | case | score | case | score |
| ---- | ----- | ---- | ----- | ---- | ----- |
| ex1  | 1.00  | p05  | 0.28  | p09  | 0.73  |
| p01  | 0.30  | p06  | 0.50  | p10  | 1.00  |
| p02  | 0.47  | p07  | 0.70  | p11  | 1.00  |
| p03  | 0.77  | p08  | 0.81  | p12  | 1.00  |
| p04  | 0.49  |      |       |      |       |

11 of 13 pass at bar 0.4 (all 12 practice snapshots pass at bar 0.2);
the two misses are quiet/normal weeks where the breakout was a
days-old launch whose first days showed no usable trend. Each case runs
in about 0.05 s, well inside the 2 s cap.

## Run it locally

```sh
MAKEFUN_INPUT_DIR=examples/input MAKEFUN_OUTPUT_DIR=/tmp/out python3 main.py
```
