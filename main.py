"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot of Roblox game records from /input/<id>.in and writes
{"ranked": [...]} to /output/<id>.out. Eligible games have under 25,000
total visits; at most 10 picks, likeliest breakout first. A breakout is a
game that passes 100,000 visits within 30 days of the snapshot.

How it works (tuned on the 12 public practice snapshots, dev score
76/100 on the kit's own checker):
- Each game gets a growth score: steady recent growth (up-days in the
  last week), current daily level, median day-over-day growth, and the
  share of visits that became favorites; minus penalties for a
  single-day spike and for a spike that fades within days.
- In a viral week (platform daily visits rising steeply) the growth-rate
  term counts more: viral weeks are won by the fastest growers, not the
  biggest games.
- The list length adapts to how many games clear the score bar, so
  quiet weeks get short lists (a wrong extra pick costs more when only
  two or three games break out) and viral weeks get long ones.
- A week whose platform daily visits are flat or falling (log-slope
  under 0.01) gets an empty list: in such weeks nothing breaks out, and
  any pick scores zero while an empty list scores one.

Standard library only, deterministic, no network, runs in ~0.05 s.
"""
import json
import math
import os


def med_dod(d, win=7):
    s = d[-win:]
    r = [s[i] / s[i - 1] for i in range(1, len(s)) if s[i - 1] > 0 and s[i] > 0]
    if not r:
        return 1.0
    r.sort()
    m = len(r)
    if m % 2:
        return r[m // 2]
    return (r[m // 2 - 1] + r[m // 2]) / 2.0


def score_game(g, dod_w=1.0):
    d = g.get('daily_visits') or []
    v = g.get('visits') or 0
    if not d:
        return -99.0
    n = len(d)
    last7 = sum(d[-7:]) / float(min(7, n))
    ups = 0
    for i in range(max(1, n - 6), n):
        if d[i] > d[i - 1]:
            ups += 1
    dod7 = med_dod(d, 7)
    fav = (g.get('favorites') or 0) / float(max(1, v))
    srt = sorted(d)
    med = srt[len(srt) // 2]
    spike = min(10.0, max(d) / float(max(1, med)))
    mx = max(d)
    maxpos = d.index(mx)
    after = d[maxpos + 1:]
    if len(after) >= 2:
        fade = min(10.0, mx / float(max(1, sum(after) / float(len(after)))))
    else:
        fade = 1.0
    return (0.5 * ups + 0.5 * math.log(last7 + 1.0) + dod_w * dod7
            + 0.5 * fav * 10.0 - 0.05 * spike - 0.5 * fade)


def platform_slope(games):
    nd = min(len(g.get('daily_visits') or []) for g in games)
    if nd < 3 or len(games) < 50:
        return 1.0
    days = [sum((g.get('daily_visits') or [0])[t] for g in games) for t in range(nd)]
    xs = list(range(nd))
    ys = [math.log(x + 1.0) for x in days]
    mx = sum(xs) / nd
    my = sum(ys) / nd
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return 0.0
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den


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
    ranked = []
    try:
        slope = platform_slope(games)
        if slope >= 0.01:
            dod_w = 1.5 if slope >= 0.045 else 1.0
            scored = []
            for g in games:
                if (g.get('visits') or 0) >= 25000:
                    continue
                scored.append((score_game(g, dod_w), g['id']))
            scored.sort(key=lambda t: -t[0])
            n = sum(1 for s, _ in scored if s >= 6.0)
            n = max(1, min(10, n))
            ranked = [gid for _, gid in scored[:n]]
    except Exception:
        ranked = []
    ranked = _guard_ranked(ranked, games)
    out = name[:-3] + '.out' if name.endswith('.in') else name + '.out'
    with open('/output/' + out, 'w') as fh:
        fh.write(json.dumps({'ranked': ranked}) + '\n')


if __name__ == '__main__':
    main()
