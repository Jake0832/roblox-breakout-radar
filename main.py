#!/usr/bin/env python3
"""Undervisited Radar: rank the next Roblox breakout.

Reads one snapshot JSON from /input/<id>.in (or $MAKEFUN_INPUT_DIR) and
writes {"ranked": [...]} to /output/<id>.out (or $MAKEFUN_OUTPUT_DIR).

Model (fitted on the 12 public practice snapshots):
  * For every eligible game (visits < 25000) estimate its daily-visit
    growth rate with a Theil-Sen slope of log(daily + 1) over the days
    since its release (at most 14), so pre-release zeros never pollute
    the fit and one-day spikes cannot dominate it.
  * Shrink each slope toward the platform-wide median slope (more when
    the game has few days of history), clip it to [-0.02, 0.15], and
    project the fitted end level forward 30 days at that rate.
  * Weight the projection by staying power: the favorites share and
    the average session length, which the simulation ties to whether
    growth keeps going.
  * Rank by predicted visits after 30 days; keep only games predicted
    to clear 100,000.
  * Read the week kind from the platform-wide drift (median ratio of
    the last 3 days to the earlier days): below 0.91 the whole platform
    is falling and nothing breaks out, so emit an empty list; quiet
    weeks get 3 picks, normal weeks 6, viral weeks 10.

Deterministic: no randomness, ties broken by game id.
Python 3.13 stdlib only; runs in well under a second per snapshot.
"""

import json
import math
import os
import statistics

TARGET = 100000
ELIGIBLE = 25000
HORIZON = 30

# Tuned on the 12 public practice snapshots.
SLOPE_MIN = -0.02
SLOPE_MAX = 0.15
SHRINK = 0.4
FAV_W = 2.0
SESS_W = 0.5
EMPTY_MED = 0.91
N_QUIET = 3
N_NORMAL = 6
N_VIRAL = 10


def theil_sen(xs, ys):
    """Median pairwise slope; robust to one-day spikes."""
    slopes = []
    n = len(xs)
    for i in range(n):
        xi, yi = xs[i], ys[i]
        for j in range(i + 1, n):
            slopes.append((ys[j] - yi) / (xs[j] - xi))
    return statistics.median(slopes) if slopes else 0.0


def game_slope(game):
    """Theil-Sen slope of log(daily + 1) over the days since release."""
    daily = game.get("daily_visits") or []
    if not daily:
        return 0, 0.0, []
    age = game.get("days_since_release")
    if not isinstance(age, (int, float)) or age < 1:
        age = len(daily)
    w = min(int(age), len(daily), 14)
    seg = daily[-w:]
    xs = list(range(w))
    ys = [math.log(v + 1) for v in seg]
    return w, theil_sen(xs, ys), ys


def game_level(ys, slope):
    """Fitted daily level at the last observed day, from the slope."""
    w = len(ys)
    inter = statistics.median([y - slope * x for x, y in zip(range(w), ys)])
    return max(math.exp(inter + slope * (w - 1)) - 1.0, 1.0)


def predict(game, w, slope, level):
    """Predicted total visits 30 days after the snapshot."""
    visits = game.get("visits") or 0
    fav = (game.get("favorites") or 0) / max(1, visits)
    sess = game.get("avg_session_min") or 0
    stay = (1.0 + FAV_W * max(0.0, fav - 0.05))
    stay *= (1.0 + SESS_W * max(0.0, sess - 13.0) / 13.0)
    total = 0.0
    v = level
    grow = math.exp(slope)
    for _ in range(HORIZON):
        v *= grow
        total += v
    pred = visits + total * stay
    if w <= 4:
        # A launch only days old has no usable slope; fall back to its
        # current level held flat, still weighted by staying power.
        pred = max(pred, visits + level * HORIZON * stay)
    return pred


def week_median_ratio(games):
    """Median last-3-days / earlier-days ratio across the platform."""
    ratios = []
    for game in games:
        daily = game.get("daily_visits") or []
        if len(daily) < 4:
            continue
        k = max(1, len(daily) - 3)
        early = sum(daily[:k]) / k
        late = sum(daily[k:]) / (len(daily) - k)
        if early > 0:
            ratios.append(late / early)
    return statistics.median(ratios) if ratios else 1.0


def rank_snapshot(snapshot):
    games = snapshot.get("games") or []
    if not games:
        return []

    # Platform-wide median slope, used as the shrinkage target.
    raw = {}
    slopes = []
    for game in games:
        w, slope, ys = game_slope(game)
        raw[str(game.get("id"))] = (w, slope, ys)
        if w >= 2:
            slopes.append(slope)
    plat_slope = statistics.median(slopes) if slopes else 0.0

    scored = []
    for game in games:
        if (game.get("visits") or 0) >= ELIGIBLE:
            continue
        w, slope, ys = raw[str(game.get("id"))]
        shrink = SHRINK if w >= 7 else SHRINK + (7 - w) * 0.08
        if shrink > 0.85:
            shrink = 0.85
        slope = (1.0 - shrink) * slope + shrink * plat_slope
        slope = max(SLOPE_MIN, min(SLOPE_MAX, slope))
        level = game_level(ys, slope) if ys else 1.0
        pred = predict(game, w, slope, level)
        scored.append((pred, str(game.get("id"))))

    med = week_median_ratio(games)
    if med < EMPTY_MED:
        limit = 0
    elif med < 1.0:
        limit = N_QUIET
    elif med < 1.12:
        limit = N_NORMAL
    else:
        limit = N_VIRAL

    scored.sort(key=lambda item: (-item[0], item[1]))
    return [gid for pred, gid in scored[:limit] if pred >= TARGET]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    names = sorted(n for n in os.listdir(in_dir) if n.endswith(".in"))
    for name in names:
        with open(os.path.join(in_dir, name), "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        ranked = rank_snapshot(snapshot)
        out_path = os.path.join(out_dir, name[:-3] + ".out")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"ranked": ranked}, separators=(",", ":")))
            fh.write("\n")


if __name__ == "__main__":
    main()
