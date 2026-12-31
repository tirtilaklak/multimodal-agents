"""Second calculation of every credited stop, directly from hashed tracks."""
import argparse
import csv
import itertools
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check import data, require, table
sys.path.insert(0, str(HERE.parents[1]/"src"))
import sources


def segments(track, start, point):
    """Group by adjacent sample index, then split qualifying groups at gaps."""
    x, z = point
    matches = [(i, p["t"]) for i, p in enumerate(track) if p["t"] >= start
               and p["state"] == "stand" and (p["x"]-x)**2 + (p["z"]-z)**2 <= 36]
    for _, group in itertools.groupby(enumerate(matches), lambda item: item[1][0] - item[0]):
        times = [pair[1] for _, pair in group]
        first = times[0]
        for a, b in zip(times, times[1:]):
            if round(b - a, 6) > .1:
                yield first, a
                first = b
        yield first, times[-1]


def verify(cache):
    import yaml
    sources.CACHE, sources.META = cache, cache/"meta.git"
    walks, hashes = data("results/walks.csv"), data("results/archive_sha256.csv")
    hits = {k: v for k, v in data("followup/windows.csv").items() if v["first_door_hit_s"]}
    folders = {k: f"pedestrian/{r['system']}/{r['task']}/{r['task']}_{r['trial']}"
               for k, r in walks.items() if k in hits}
    inputs = sources.archive_inputs(folders.values())
    rows = []
    require(len(hits) == 8, "Hit count")
    with (HERE/"profiles.csv").open() as stream:
        profiles = {(r["interaction_id"], r["scope"]): r for r in csv.DictReader(stream)
                    if r["start"] == "cue" and r["metres"] == "6"}
    for k, path in sorted(folders.items()):
        files, report = sources.load_tail(path, inputs)
        require(all(str(v) == hashes[k][name] for name, v in report.items()), k)
        task = yaml.load(files["task.yaml"], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        doors = {p["id"]: p["door"]["xz"] for p in task["places"] if p.get("door")}
        stages = json.loads(files["stages.json"])["stages"]
        track = [json.loads(line) for line in files["track.jsonl"].splitlines()]
        boundary = stages[2]["requested_t"]
        require(boundary is not None and stages[1]["stop"] != task["stages"][1]["stop"], k)
        row = [k, boundary]
        for name, destination in [("old", task["stages"][1]), ("new", stages[1])]:
            blocks = list(segments(track, float(hits[k]["event_s"]), doors[destination["stop"]]))
            if name == "new":
                require(blocks and blocks[0][0] == float(hits[k]["first_door_hit_s"]), k)
            longest = max(blocks, key=lambda pair: pair[1]-pair[0], default=None)
            row += list(longest) if longest else ["", ""]
            for scope in ("leg", "full"):
                spans = []
                for a, b in blocks:
                    times = [p["t"] for p in track if a <= p["t"] <= b
                             and (scope == "full" or p["t"] < boundary)]
                    if times:
                        spans.append(round((times[-1] - times[0]) * 1e6))
                require(max(spans, default=-1) == max(-1, int(profiles[k, scope][name+"_us"])), k)
        rows.append(row)
    return table("interaction_id next_request_s old_start_s old_end_s new_start_s new_end_s", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    raw = verify(args.cache)
    target = HERE/"boundaries.csv"
    if args.write:
        target.write_bytes(raw)
    require(raw == target.read_bytes(), "Boundary calculations")
    print("Checked longest stops at both doors in all eight credited calls.")
