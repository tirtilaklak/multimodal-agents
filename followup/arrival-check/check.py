"""Verify changes of destination and reconstruct arrival decisions."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
INPUTS = {
    "results/walks.csv": "37159f2d08d7de7e55b912f99a7bc86237b0ef2e831c4048fb7b616acf902077",
    "results/archive_sha256.csv": "7bdf388ecf217a2751b2be7cf8111ed45353474c9f846218f3f92885e0240e0f",
    "followup/windows.csv": "020a4bdfe4b80f97b6b4efeac60aec6e947e7cdcced07182cc82bf5f88604e35",
}
PLAN = "2a47f22eb74fee8fe4cb6311bf7005ca9be908900d29274345327bb719b774cd"
FIELDS = "interaction_id start scope metres samples longest_us old_us new_us across_old_us across_new_us"
DECISIONS = [("position", -1), ("standing", 0), ("1s", 1_000_000), ("5s", 5_000_000)]


def require(ok, context):
    if not ok:
        raise ValueError(context)


def data(path):
    raw = (ROOT/path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == INPUTS[path], path)
    rows = list(csv.DictReader(io.StringIO(raw.decode())))
    out = {r["interaction_id"]: r for r in rows}
    require(len(rows) == len(out), path)
    return out


def table(header, lines):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(header.split())
    writer.writerows(lines)
    return text.getvalue().encode()


def read_profiles(raw, cases):
    reader = csv.reader(io.StringIO(raw.decode()))
    require(next(reader) == FIELDS.split(), "Fields")
    profile = {}
    for k, start, scope, rad, *values in reader:
        key = k, start, scope, int(rad)
        rows, longest, old, new, a, b = map(int, values)
        require(key not in profile and rows >= 0 and 0 <= longest <= max(0, rows - 1)*100000, key)
        require(-2 <= old <= longest and -2 <= new <= longest, key)
        require((a == -2 or 0 < a <= old) and (b == -2 or 0 < b <= new), key)
        require(scope == "full" or a == b == -2, key)
        require(rows or old == new == -2, key)
        profile[key] = rows, longest, old, new, a, b
    expected = {(k, start, scope, rad) for k, v in cases.items()
                for start in ("cue", "turn") if start == "cue" or v["turn_end_s"]
                for scope in ("leg", "full") for rad in (3, 6, 10)}
    require(set(profile) == expected, "Incomplete profiles")
    for k, start, scope, rad in profile:
        row = profile[k, start, scope, rad]
        full = profile[k, start, "full", rad]
        wider = profile[k, start, scope, {3: 6, 6: 10, 10: 10}[rad]]
        require(row[:2] == wider[:2], 'Sample windows cannot depend on radius')
        require(all(x <= y and x <= z for x, y, z in zip(row, full, wider)), k)
        if scope == "leg":
            require(all(a < 0 or b >= 0 for a,b in zip(full[4:], row[2:4])), k)
        if (start, scope, rad) == ("cue", "full", 6):
            require((row[3] >= 0) == bool(cases[k]["first_door_hit_s"]), k)
    return profile


def results(profiles, cases, walks):
    hits = {k for k, v in cases.items() if v["first_door_hit_s"]}
    require(len(hits) == 8, "Published door decisions")
    header = ("start scope metres check calls no_samples under_1s neither old_only both "
              "new_only original_hits_with_new original_hits_new_only")
    output, by_task = [], []
    for start in ("cue", "turn"):
        ids = sorted(k for k in cases if start == "cue" or cases[k]["turn_end_s"])
        for scope in ("leg", "carry", "full"):
            for radius in (3, 6, 10):
                for mode, cutoff in DECISIONS:
                    if scope == "carry" and cutoff <= 0:
                        continue
                    old, new, empty, short = set(), set(), 0, 0
                    for k in ids:
                        leg = profiles[k, start, "leg", radius]
                        full = profiles[k, start, "full", radius]
                        samples, longest, x, y = (full if scope == "full" else leg)[:4]
                        empty += not samples
                        short += longest < 1_000_000
                        if scope == "carry":
                            x, y = max(x, full[4]), max(y, full[5])
                        if x >= cutoff:
                            old.add(k)
                        if y >= cutoff:
                            new.add(k)
                    output.append([start, scope, radius, mode, len(ids), empty, short,
                                   len(set(ids)-old-new), len(old-new), len(old & new), len(new-old),
                                   len(hits & new), len((hits & new)-old)])
                    if start == "cue" and radius == 6 and mode == "1s":
                        for task in sorted({walks[k]["task"] for k in ids}):
                            group = {k for k in ids if walks[k]["task"] == task}
                            by_task.append([task, scope, len(group), len(group & hits),
                                            len(group & old), len(group & new), len(group & (new-old))])
    return {"results.csv": table(header, output),
            "tasks.csv": table("task scope calls original_hits old new new_only", by_task)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Rebuild using the public-source .work cache.")
    parser.add_argument("--write", action="store_true", help="Regenerate CSVs from the cache.")
    args = parser.parse_args()
    if args.write and not args.cache:
        parser.error("--write requires --cache")
    require(hashlib.sha256((HERE/"plan.md").read_bytes()).hexdigest() == PLAN, "Plan")
    walks, hashes, cases = [data(k) for k in INPUTS]
    require(len(cases) == 57 and set(cases) == {k for k in walks if walks[k]["fired_change"]}, "Cohort")
    path = HERE / "profiles.csv"
    if args.cache:
        sys.path.insert(0, str(HERE))
        from rebuild import unpack
        raw = table(FIELDS, unpack(args.cache, cases, walks, hashes))
        if args.write:
            path.write_bytes(raw)
        require(raw == path.read_bytes(), path)
    profiles = read_profiles(path.read_bytes(), cases)
    for name, raw in results(profiles, cases, walks).items():
        if args.write:
            (HERE/name).write_bytes(raw)
        require(raw == (HERE/name).read_bytes(), name)
    print(f"Verified {len(cases)} simulated calls and {len(profiles)} door profiles.")


if __name__ == "__main__":
    main()
