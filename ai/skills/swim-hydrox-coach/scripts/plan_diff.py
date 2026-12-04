#!/usr/bin/env python3
"""Compare the numbers of two versions of plan.json, to prove a revision changed wording only.

Usage: plan_diff.py OLD_PLAN NEW_PLAN [--allow PATH_PREFIX ...]

Compares weeks_total, session keys and durations, the microcycle, session and block layout,
block formats, rounds and minutes, and per exercise: sets, rest_s, the numbers in reps, and the
kg and % values in intensity. Text may change freely. Prints each numeric difference and exits 1
when any is left after the --allow prefixes (e.g. --allow "mc[0].s[2].b[0].minutes").
"""
import json
import re
import sys


def numbers(text):
    return sorted(re.findall(r"\d+(?:[.,]\d+)?", str(text or "")))


def tagged(text, unit):
    return re.findall(r"(\d+(?:[.,]\d+)?)\s*" + unit, str(text or ""))


def diff(old, new):
    out = []
    if old.get("weeks_total") != new.get("weeks_total"):
        out.append(f"weeks_total: {old.get('weeks_total')} -> {new.get('weeks_total')}")
    os_, ns = old.get("sessions") or {}, new.get("sessions") or {}
    if set(os_) != set(ns):
        out.append(f"session keys: {sorted(os_)} -> {sorted(ns)}")
    for key in sorted(set(os_) & set(ns)):
        if os_[key].get("duration_min") != ns[key].get("duration_min"):
            out.append(f"sessions.{key}.duration_min: {os_[key].get('duration_min')} -> {ns[key].get('duration_min')}")
    om, nm = old.get("microcycles") or [], new.get("microcycles") or []
    if len(om) != len(nm):
        out.append(f"microcycles: {len(om)} -> {len(nm)}")
    for i, (m, n) in enumerate(zip(om, nm)):
        for f in ("weeks", "phase", "deload"):
            if m.get(f) != n.get(f):
                out.append(f"mc[{i}].{f}: {m.get(f)} -> {n.get(f)}")
        if len(m.get("sessions") or []) != len(n.get("sessions") or []):
            out.append(f"mc[{i}].sessions: {len(m.get('sessions') or [])} -> {len(n.get('sessions') or [])}")
        for j, (a, b) in enumerate(zip(m.get("sessions") or [], n.get("sessions") or [])):
            w = f"mc[{i}].s[{j}]"
            for f in ("session", "day"):
                if a.get(f) != b.get(f):
                    out.append(f"{w}.{f}: {a.get(f)} -> {b.get(f)}")
            if len(a.get("blocks") or []) != len(b.get("blocks") or []):
                out.append(f"{w}.blocks: {len(a.get('blocks') or [])} -> {len(b.get('blocks') or [])}")
            for k, (x, y) in enumerate(zip(a.get("blocks") or [], b.get("blocks") or [])):
                wb = f"{w}.b[{k}]"
                for f in ("format", "rounds", "minutes"):
                    if x.get(f) != y.get(f):
                        out.append(f"{wb}.{f}: {x.get(f)} -> {y.get(f)}")
                xe, ye = x.get("exercises") or [], y.get("exercises") or []
                if len(xe) != len(ye):
                    out.append(f"{wb}.exercises: {len(xe)} -> {len(ye)}")
                for e, (p, q) in enumerate(zip(xe, ye)):
                    we, label = f"{wb}.e[{e}]", str(p.get("name"))[:40]
                    for f in ("sets", "rest_s"):
                        if p.get(f) != q.get(f):
                            out.append(f"{we}.{f}: {p.get(f)} -> {q.get(f)} ({label})")
                    for unit, tag in (("kg", "kg"), ("%", "%")):
                        if tagged(p.get("intensity"), unit) != tagged(q.get("intensity"), unit):
                            out.append(f"{we}.intensity {tag}: {tagged(p.get('intensity'), unit)} -> "
                                       f"{tagged(q.get('intensity'), unit)} ({label})")
                    if numbers(p.get("reps")) != numbers(q.get("reps")):
                        out.append(f"{we}.reps: {p.get('reps')!r} -> {q.get('reps')!r}")
    return out


def main(argv):
    args = argv[1:]
    allow = [args[i + 1] for i, a in enumerate(args) if a == "--allow" and i + 1 < len(args)]
    paths = [a for i, a in enumerate(args) if a != "--allow" and (i == 0 or args[i - 1] != "--allow")]
    if len(paths) != 2:
        sys.exit(__doc__)
    plans = []
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            plans.append(json.load(fh))
    found = diff(*plans)
    allowed = [d for d in found if any(d.startswith(a) for a in allow)]
    left = [d for d in found if d not in allowed]
    print(f"allowed: {len(allowed)}")
    for d in allowed:
        print("  ", d)
    print(f"numeric differences: {len(left)}")
    for d in left:
        print("  ", d)
    return 1 if left else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
