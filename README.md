# Undervisited Radar: Rank the Next Roblox Breakout

[![make.fun](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![rank](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/stupid-muse/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/rank.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)
[![reward](https://make.fun/badge/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/stupid-muse/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4/reward.svg)](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4)

An offline forecaster for the
[make.fun bounty](https://make.fun/c/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4):
given one JSON snapshot of Roblox game records, it ranks the games under
25,000 total visits most likely to pass 100,000 visits within the next
30 days.

## What it does

`main.py` (Python 3.13, standard library only) reads the snapshot from
`/input/<id>.in` and writes `{"ranked": [...]}` to `/output/<id>.out`.
Stdin is closed and stdout is not read; the file contract is the whole
interface.

The forecast is a growth score per game, fitted on the kit's 12 public
practice snapshots:

- **Steady growth**: how many of the last 7 days went up, and the
  median day-over-day growth ratio — a game climbing a little every day
  beats one carried by a single spike.
- **Level**: the recent daily-visits level, so the projection has
  somewhere to start from.
- **Staying power**: the share of visits that became favorites.
- **Spike penalties**: a single-day spike, and a spike that fades within
  days, both count against a game.
- **Viral weeks**: when the whole platform's daily visits are rising
  steeply, the growth-rate term counts more — viral weeks are won by
  the fastest growers, not the biggest games.
- **List length**: the program lists as many games as clear the score
  bar (at most 10), so quiet weeks get short lists and viral weeks get
  long ones — a wrong extra pick costs more when only two or three
  games break out.
- **Dead weeks**: when the platform's daily visits are flat or falling,
  it answers with an empty list — in such weeks nothing breaks out, and
  any pick scores zero while an empty list scores one.

## Verification

Checked against the kit's own checker on all 13 public examples
(`node examples/reference/checker/pack/main.ts`): **76/100 dev points**
(ex1 + p02, p04–p08, p10–p12 pass at the 0.4 bar; p01, p03, p09
score 0.15–0.39). Each case runs in ~0.05 s, far inside the 2 s cap.
The three versions in the build history: v1 (plain linear score,
slope-band list lengths, 52/100), v2 (count-based list length, spike
and fade penalties, 76/100), v3 (viral-week growth boost, 76/100 with
higher raw scores on the viral weeks).
