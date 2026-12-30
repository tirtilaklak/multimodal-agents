"""Rebuild paired decisions and check timed replays from the frozen pedestrian release."""
import argparse
from collections import Counter
import csv
import io
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
import sources


def check(ok, context):
    if not ok:
        raise ValueError(context)


def rows(path):
    with (ROOT / path).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def index(data):
    result = {r["interaction_id"]: r for r in data}
    check(len(data) == len(result), "Duplicate interaction")
    return result


def table(records):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(records[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return out.getvalue().encode()


def progress(start, end):
    return max(0, 1 - end / start) if start > 1 else 1.0


def decision(w, p, cutoff):
    active = [i for i, bit in enumerate(w["requested"]) if bit == "1"]
    return int(len(active) >= 2 and all(w["strict"][i] == "1" for i in active[:-1])
               and (w["strict"][active[-1]] == "1" or (p is not None and p >= cutoff)))


def paired(w, r, cutoff):
    decisions = []
    for side, field in (("old", "progress"), ("new", "revised_progress")):
        p = None
        if r[field]:
            p = progress(float(r[side+"_start_m"]), float(r[side+"_end_m"]))
            check(abs(p - float(r[field])) < 1e-7, r["interaction_id"])
        decisions.append(decision(w, p, cutoff))
    return tuple(decisions)


def summarize(label, pairs):
    c = Counter(pairs)
    print(label, "n", sum(c.values()), "both", c[1, 1], "neither", c[0, 0],
          "gained", c[0, 1], "lost", c[1, 0], "net", c[0, 1] - c[1, 0])
    return c


def recount():
    walks = index(rows("results/walks.csv"))
    cases = index([r for r in rows("results/trajectories.csv") if r["fired_change"]])
    check(len(walks) == 1196 and len(cases) == 57 and
          cases.keys() == {k for k, w in walks.items() if w["fired_change"]}, "Cohort")
    pairs = {k: paired(walks[k], r, .5) for k, r in cases.items()}
    for k, (a, b) in pairs.items():
        check(a == int(cases[k]["published"]) == int(walks[k]["published"] == "111")
              and b == int(cases[k]["revised_pass"]), k)
    original = sum(w["published"] == "111" for w in walks.values())
    revised = original + sum(b - a for a, b in pairs.values())
    check((original, revised) == (96, 100), "Total")
    print("All walks", original, "->", revised, "of", len(walks),
          f"({100*(revised-original)/len(walks):+.4f} percentage points)")
    check(summarize("50%", pairs.values()) == {(1,1):7, (0,0):44, (0,1):5, (1,0):1}, "50%")
    higher = [paired(walks[k], r, .55) for k, r in cases.items()]
    check(summarize("55%", higher) == {(0,0):45, (0,1):6, (1,0):6}, "55%")
    for system in sorted({walks[k]["system"] for k in cases}):
        summarize("Omit "+system, [p for k, p in pairs.items() if walks[k]["system"] != system])
    # Compare trial endpoints within a system, task and pair of goals, before using the grades.
    seen = set()
    kept = []
    for k in sorted(cases):
        r = cases[k]
        key = (walks[k]["system"], walks[k]["task"], r["old_target"], r["new_target"],
               r["old_end_m"], r["new_end_m"])
        if key in seen and r["old_end_m"] and r["new_end_m"]:
            print("Repeated endpoint distances", k)
            continue
        seen.add(key)
        kept.append(pairs[k])
    summarize("First trial per matching endpoint pair", kept)
    summarize("Omit ped_e12", [p for k, p in pairs.items() if walks[k]["task"] != "ped_e12"])
    flips = {k for k, (a, b) in pairs.items() if a != b}
    audio = index([r for r in rows("review/listening.csv") if r["decision_changed"] == "1"])
    check(flips == audio.keys(), "Listening windows")
    for k in sorted(flips):
        r, clip = cases[k], audio[k]
        check([r[f] for f in ("change_start_s", "change_end_s", "old_target", "new_target")] ==
              [clip[f] for f in ("start_s", "end_s", "from_place", "to_place")], k)
        print(k, "event", r["event_s"], "turn", clip["turn"], clip["start_s"], clip["end_s"],
              r["old_target"], "->", r["new_target"], *pairs[k])
    return walks, cases, flips


def raw_rows(cache, walks, cases):
    import yaml
    sources.CACHE = cache
    sources.META = cache / "meta.git"
    hashes = index(rows("results/archive_sha256.csv"))
    folders = {k: f"pedestrian/{w['system']}/{w['task']}/{w['task']}_{w['trial']}"
               for k, w in walks.items() if k in cases}
    inputs = sources.archive_inputs(folders.values())
    for k, path in sorted(folders.items()):
        r = cases[k]
        files, receipt = sources.load_tail(path, inputs)
        log = sources.side_record(path, inputs, "events.jsonl")
        receipt["events_sha256"] = sources.sha(log)
        check(all(str(v) == hashes[k][f] for f, v in receipt.items()), "Digest "+k)
        task = yaml.load(files["task.yaml"], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        report = json.loads(files["stages.json"])
        event, = [v for v in map(json.loads, log.splitlines())
                  if v["kind"] == "cue" and v["cue_type"] == "change_of_mind"]
        stages = report["stages"]
        changed = int(event["stage"][-1])-1
        places = {p["id"]: p for p in task["places"]}
        check(event["was"] == task["stages"][changed]["stop"] and
              event["goal"] == stages[changed]["stop"] and event["t"] == float(r["event_s"]), k)
        matches = [v for v in map(json.loads, files["transcript.jsonl"].splitlines())
                   if v["speaker"] == "user" and v.get("plot") and event["text"] in v["text"]]
        check([(v["t0"], v["t1"]) for v in matches] ==
              ([(float(r["change_start_s"]), float(r["change_end_s"]))] if r["change_end_s"] else []), k)
        track = [(p["t"], (p["x"], p["z"]), p["state"]) for p in
                 map(json.loads, files["track.jsonl"].splitlines())]
        check(all(a[0] < b[0] for a, b in zip(track, track[1:])), k)
        door = places[event["goal"]]["door"]["xz"]
        hits = [t for t, xy, state in track if t >= event["t"] and state == "stand"
                and math.dist(xy, door) <= 6]
        cue, = [c for c in report["rubrics"] if c["cue_type"] == "change_of_mind"]
        check(cue["yes"] == bool(hits), k)
        last = max(i for i, s in enumerate(stages) if s["requested_t"] is not None)
        check("".join(str(int(s["passed"])) for s in stages) == walks[k]["strict"] and
              "".join(str(int(s["requested_t"] is not None)) for s in stages) == walks[k]["requested"], k)
        goals = [places[source[last]["stop"]] for source in (task["stages"], stages)]
        check([g["name"] for g in goals] == [r["old_target"], r["new_target"]], k)
        def measure(start, stop):
            return [progress(math.dist(start, g["stand"]["xz"]), math.dist(stop, g["stand"]["xz"]))
                    for g in goals]
        request = stages[last]["requested_t"]
        first = next((xy for t, xy, _ in track if t >= request), None)
        values = measure(first, track[-1][1]) if first else [None, None]
        for p, f in zip(values, ("progress", "revised_progress")):
            check((p is None and not r[f]) or (p is not None and abs(p - float(r[f])) < 1e-8), k)
        check(tuple(decision(walks[k], p, .5) for p in values) == paired(walks[k], r, .5), k)
        row = dict(interaction_id=k, event_s=event["t"], turn_start_s=r["change_start_s"],
                   turn_end_s=r["change_end_s"], last_sample_s=track[-1][0],
                   first_door_hit_s=hits[0] if hits else "", status="", start_sample_s="",
                   minute_sample_s="", old_progress_60="", new_progress_60="",
                   hit_first_60="", hit_next_60="")
        if not matches:
            row["status"] = "no_marked_turn"
        else:
            start = matches[0]["t1"]
            samples = [next((p for p in track if p[0] >= start + dt), None) for dt in (0, 60, 120)]
            if any(p is None or p[0] > start + dt + .1 for p, dt in zip(samples, (0,60,120))):
                row["status"] = "insufficient_coverage"
            elif any(b[0]-a[0] > .1 for a, b in zip(track, track[1:]) if start <= a[0] < start+120):
                row["status"] = "track_gap"
            else:
                goals = [places[event[x]] for x in ("was", "goal")]
                old, new = measure(samples[0][1], samples[1][1])
                row.update(status="covered", start_sample_s=samples[0][0], minute_sample_s=samples[1][0],
                           old_progress_60=round(old, 9), new_progress_60=round(new, 9),
                           hit_first_60=int(any(start <= t <= samples[1][0] for t in hits)),
                           hit_next_60=int(any(samples[1][0] < t <= start + 120 for t in hits)))
        yield row


def windows(data, cases, flips):
    records = index(data)
    check(records.keys() == cases.keys(), "Window cohort")
    for k, r in records.items():
        check([r[f] for f in ("event_s", "turn_start_s", "turn_end_s", "last_sample_s")] ==
              [cases[k][f] for f in ("event_s", "change_start_s", "change_end_s", "last_sample_s")], k)
    counts = Counter(r["status"] for r in data)
    hits = {r["interaction_id"] for r in data if r["first_door_hit_s"]}
    check(counts == {"covered": 44, "no_marked_turn": 1, "insufficient_coverage": 12}, "Coverage")
    check(len(hits) == 8 and not (flips & hits), "Full-track door hits")
    print("Windows", counts, "full-track door hits", len(hits))
    covered = [r for r in data if r["status"] == "covered"]
    check(flips <= {r["interaction_id"] for r in covered}, "Incomplete replay")
    check(sum(r["turn_start_s"] == r["turn_end_s"] for r in covered) == 5, "Text turns")
    print("All six changed decisions have coverage")
    eligible = [r for r in covered if r["hit_first_60"] == "0"]
    check(len(eligible) == 44, "First-minute hits")
    print("At risk after one minute", len(eligible))
    for side in ("old", "new"):
        outcomes = Counter((int(float(r[side+"_progress_60"]) >= .5), int(r["hit_next_60"]))
                           for r in eligible)
        expected = {(0, 0): 41, (1, 0): 2, (0, 1): 1} if side == "old" else {(0, 0): 43, (0, 1): 1}
        check(outcomes == expected, side + " 60-second comparison")
        print(side, "60 s progress >= half, subsequent door hit", outcomes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="Verify raw archive members from a populated .work")
    parser.add_argument("--write", action="store_true", help="Rebuild windows.csv with --cache")
    args = parser.parse_args()
    path = HERE / "windows.csv"
    walks, cases, flips = recount()
    if args.cache:
        data = table(list(raw_rows(args.cache, walks, cases)))
        if args.write:
            path.write_bytes(data)
        check(data == path.read_bytes(), "Raw reconstruction disagrees with windows.csv")
    elif args.write:
        parser.error("--write requires --cache")
    windows(rows(path), cases, flips)


if __name__ == "__main__":
    main()
