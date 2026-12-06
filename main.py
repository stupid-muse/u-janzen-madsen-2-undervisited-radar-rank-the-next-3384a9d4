"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records from /input/<id>.in and writes
{"ranked": [...]} to /output/<id>.out. Eligible games have under 25,000
total visits; at most 10 picks, likeliest breakout first. A breakout is a
game that passes 100,000 visits within 30 days of the snapshot.

Model (rebuilt from first principles on the 12 public practice snapshots):
- A breakout needs roughly 75k+ fresh visits in 30 days, so a candidate
  needs both a real current daily level and *sustained* multiplicative
  growth. The score therefore combines the recent daily level (log of the
  last-7 mean, plus a smaller term for the last day) with two growth
  reads: the median day-over-day ratio of the last week (robust to one
  day's noise) and the log-linear slope over the game's active window
  (the days since it first drew visits), which is what spots young
  launches ramping up from zero.
- One-day wonders are discounted: a spike penalty (biggest day vs the
  median day) and a fade penalty (biggest day vs the days after it).
- Growth only counts as much as it is likely to persist: the growth
  terms are scaled by a persistence factor from the game's favorites
  share (the share of visits that became favorites), which is where a
  game's staying power shows. A fast riser nobody favorites is likely
  to stall before it reaches 100k; a fast riser with a loyal audience
  keeps compounding.
- The week itself is read off the established games (25k+ visits): the
  median of their last-7 / first-7 daily totals is the platform drift.
  Under 0.90 the week is dead -- nothing breaks out, so the list is
  empty. In a viral week (drift >= 1.15) the pick bar drops, in a quiet
  week (drift < 1.00) it rises: a wrong extra pick costs more when only
  two or three games break out.

Standard library only, deterministic, no network, runs in ~0.05 s.
"""
import json
import math
import os


def _med(xs):
    xs = sorted(xs)
    m = len(xs)
    if m == 0:
        return 0.0
    return xs[m // 2] if m % 2 else (xs[m // 2 - 1] + xs[m // 2]) / 2.0


def _med_dod(d, win=7):
    s = d[-win:]
    r = [s[i] / s[i - 1] for i in range(1, len(s)) if s[i - 1] > 0 and s[i] > 0]
    return _med(r) if r else 1.0


def _log_slope(vals):
    """Slope of a linear fit to log(vals + 1) against day index."""
    m = len(vals)
    if m < 3:
        return 0.0
    ys = [math.log(x + 1.0) for x in vals]
    mx = (m - 1) / 2.0
    my = sum(ys) / m
    den = sum((i - mx) ** 2 for i in range(m))
    if den == 0:
        return 0.0
    return sum((i - mx) * (y - my) for i, y in enumerate(ys)) / den


def _active_slope(d):
    """Log-linear slope over the active window: the suffix of days from
    the first nonzero day. Young launches sit behind a run of zeros, and
    a slope over the whole history would wash their ramp out."""
    start = 0
    while start < len(d) and d[start] == 0:
        start += 1
    return _log_slope(d[start:])


def _score_game(g):
    d = g.get('daily_visits') or []
    v = g.get('visits') or 0
    if not d:
        return -99.0
    n = len(d)
    mean7 = sum(d[-7:]) / float(min(7, n))
    last = d[-1]
    ups = sum(1 for i in range(max(1, n - 6), n) if d[i] > d[i - 1])
    meddod = _med_dod(d, 7)
    act = _active_slope(d)
    fav = (g.get('favorites') or 0) / float(max(1, v))
    # persistence: growth compounds only while the audience stays; the
    # favorites share is the visible part of that staying power
    pers = max(0.2, min(1.4, 1.0 + 2.0 * fav))
    medall = _med(d)
    spike = min(10.0, max(d) / float(max(1, medall)))
    mx = max(d)
    after = d[d.index(mx) + 1:]
    if len(after) >= 2:
        fade = min(10.0, mx / float(max(1, sum(after) / float(len(after)))))
    else:
        fade = 1.0
    return (0.5 * math.log(mean7 + 1.0) + 0.2 * math.log(last + 1.0)
            + (2.0 * (meddod - 1.0) + 2.0 * act) * pers
            + 0.5 * (ups / 6.0) - 0.15 * spike - 0.5 * fade)


def _platform_drift(games):
    """Median per-game last-7/first-7 daily-total ratio over established
    games (25k+ visits, full 14 days). None when there are too few."""
    ratios = []
    for g in games:
        if (g.get('visits') or 0) >= 25000:
            d = g.get('daily_visits') or []
            if len(d) >= 14:
                f7 = sum(d[:7])
                if f7 > 0:
                    ratios.append(sum(d[-7:]) / float(f7))
    if len(ratios) < 20:
        return None
    return _med(ratios)


def rank_games(games):
    drift = _platform_drift(games)
    if drift is not None and drift < 0.90:
        return []
    scored = []
    for g in games:
        if (g.get('visits') or 0) >= 25000:
            continue
        scored.append((_score_game(g), g['id']))
    scored.sort(key=lambda t: -t[0])
    bar = 4.6
    if drift is not None:
        if drift >= 1.15:
            bar -= 0.3
        elif drift < 1.00:
            bar += 0.2
    picks = [gid for s, gid in scored if s >= bar][:10]
    if not picks and scored:
        picks = [scored[0][1]]
    return picks


def _guard_ranked(ranked, games):
    """Integrity guard: the ranked list must hold at most 10 unique game
    ids, every one present in the input snapshot. Anything else means the
    ranking logic produced a corrupt answer, so fall back to an empty
    list rather than writing it out."""
    if len(ranked) > 10:
        return []
    if len(set(ranked)) != len(ranked):
        return []
    seen = {g.get('id') for g in games}
    if any(gid not in seen for gid in ranked):
        return []
    return ranked


def main():
    files = os.listdir('/input')
    if not files:
        return
    name = files[0]
    with open('/input/' + name, 'rb') as fh:
        snap = json.load(fh)
    games = snap.get('games') or []
    try:
        ranked = rank_games(games)
    except Exception:
        ranked = []
    ranked = _guard_ranked(ranked, games)
    out = name[:-3] + '.out' if name.endswith('.in') else name + '.out'
    with open('/output/' + out, 'w') as fh:
        fh.write(json.dumps({'ranked': ranked}) + '\n')


if __name__ == '__main__':
    main()
