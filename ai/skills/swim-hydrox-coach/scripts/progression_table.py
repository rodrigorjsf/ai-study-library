#!/usr/bin/env python3
"""Print every exercise of plan.json week by week, one row per microcycle, for grading progressions.

Usage: progression_table.py PLAN_JSON

Rows are grouped by session and exercise name, in microcycle order. Each row shows the weeks,
sets x reps, intensity and rest, with a deload mark. A reviewer grading LOAD-4, PRG-2 or CAL-1
reads every group top to bottom instead of sampling session cards.
"""
import json
import sys


def main(argv):
    if len(argv) != 2:
        sys.exit(__doc__)
    with open(argv[1], encoding="utf-8") as fh:
        plan = json.load(fh)
    groups = {}
    micros = sorted(plan.get("microcycles") or [], key=lambda m: (m.get("weeks") or [0])[0])
    for micro in micros:
        weeks = micro.get("weeks") or []
        span = f"{weeks[0]}-{weeks[-1]}" if len(weeks) == 2 and weeks[0] != weeks[1] else str(weeks[0] if weeks else "?")
        mark = " (deload)" if micro.get("deload") else ""
        for ms in micro.get("sessions") or []:
            for block in ms.get("blocks") or []:
                for ex in block.get("exercises") or []:
                    key = (ms.get("session"), ms.get("day"), ex.get("name"))
                    groups.setdefault(key, []).append(
                        f"| {span}{mark} | {ex.get('sets')} × {ex.get('reps')} | {ex.get('intensity')} | {ex.get('rest_s')} s | {block.get('format')} |")
    for (session, day, name), rows in groups.items():
        print(f"\n### {day} · {session} · {name}\n")
        print("| Weeks | Sets × reps | Intensity | Rest | Format |\n|---|---|---|---|---|")
        print("\n".join(rows))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
