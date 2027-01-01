"""Bound overlap with a panel sampling at most one run per task."""
import csv
from decimal import Decimal as D
from collections import Counter
from pathlib import Path

here = Path(__file__).resolve().parent


def table(name):
    with (here / name).open(newline="") as src:
        return list(csv.DictReader(src))


rows = table("boundaries.csv")
spans = {r["interaction_id"]: r for r in table("continuity.csv")}
if len(spans) != 8 or len(table("continuity.csv")) != 8:
    raise ValueError("Unexpected continuity records")
changed = Counter()
seen = set()
for r in rows:
    key = r["interaction_id"]
    if key in seen:
        raise ValueError("Duplicate interaction")
    seen.add(key)
    start, end, cut = map(D, (r["new_start_s"], r["new_end_s"], r["next_request_s"]))
    s = spans[key]
    if (start >= cut or start * 1_000_000 != int(s["first_us"])
            or cut * 1_000_000 != int(s["request_us"]) or end - start < 1
            or not 0 <= int(s["before_span_us"]) < int(s["request_us"]) - int(s["first_us"])
            or not 0 < int(s["max_gap_us"]) <= 100_000):
        raise ValueError("Inconsistent timing")
    restored = int(s["before_span_us"]) < 1_000_000 <= int(s["proved_span_us"])
    if int(s["restored"]) != int(restored):
        raise ValueError("Changed timing classification")
    if restored:
        changed[key.split("/")[2]] += 1
counts = {(r["task"], r["scope"]): int(r["new"]) for r in table("tasks.csv")}
tasks = {k[0] for k in counts}
delta = {t: counts[t, "carry"] - counts[t, "leg"] for t in tasks}
if (len(seen) != 8 or any(changed[t] != v for t, v in delta.items())
        or dict(changed) != {"ped_e03": 2, "ped_h06": 3}):
    raise ValueError("Timing and task checks disagree")
print("Changed runs", dict(changed))
print("At most one sampled per task:", len(changed), "of", changed.total())
print("Minimum outside the sample:", changed.total() - len(changed))
