"""Reconstruct door profiles from the verified public source cache."""
import json
import math
from pathlib import Path
import sys
from decimal import Decimal

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
import sources


def ms(value):
    t = Decimal(str(value)) * 1_000_000
    sources.check(int(t) == t, "Time precision")
    return int(t)


def profile(samples, radius, index, end):
    """Maximum duration between qualifying standing samples. Negative codes below."""
    best = -2  # No observed position in the circle.
    last = first = None
    span = -2
    for row in samples:
        t, standing = row[:2]
        if row[index] <= radius:
            best = max(best, -1)  # Inside, no stand yet.
            if standing:
                if last is None or t - last > 100_000:
                    first = t
                best = max(best, t - first)
                if end is not None and first < end <= t:
                    span = max(span, t - first)
                last = t
                continue
        last = None
    return best, span


def unpack(cache, cases, walks, hashes):
    import yaml
    sources.CACHE = cache
    sources.META = cache / "meta.git"
    folders = {k: f"pedestrian/{r['system']}/{r['task']}/{r['task']}_{r['trial']}"
               for k, r in walks.items() if k in cases}
    inputs = sources.archive_inputs(folders.values())
    for key, folder in sorted(folders.items()):
        case = cases[key]
        files, receipt = sources.load_tail(folder, inputs)
        log = sources.side_record(folder, inputs, "events.jsonl")
        receipt["events_sha256"] = sources.sha(log)
        sources.check(all(str(v) == hashes[key][f] for f, v in receipt.items()), key)
        task = yaml.load(files["task.yaml"], Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        report = json.loads(files["stages.json"])
        event, = [e for e in map(json.loads, log.splitlines()) if e["kind"] == "cue"
                  and e["cue_type"] == "change_of_mind"]
        i = int(event["stage"][-1]) - 1
        stages = report["stages"]
        doors = {p["id"]: p["door"]["xz"] for p in task["places"] if p.get("door")}
        old, new = (doors[event[k]] for k in ("was", "goal"))
        sources.check(event["was"] == task["stages"][i]["stop"] and
                      event["goal"] == stages[i]["stop"] and old != new, key)
        later = [ms(s["requested_t"]) for s in stages[i+1:] if s["requested_t"] is not None]
        end = min(later) if later else None
        clock = ms(event["t"])
        sources.check(clock == ms(case["event_s"]) and (end is None or clock < end), key)
        turns = [ms(t["t1"]) for t in map(json.loads, files["transcript.jsonl"].splitlines())
                 if t["speaker"] == "user" and t.get("plot") and event["text"] in t["text"]]
        sources.check(turns == ([ms(case["turn_end_s"])] if case["turn_end_s"] else []), key)
        track = []
        for p in map(json.loads, files["track.jsonl"].splitlines()):
            t = ms(p["t"])
            xy = (p["x"], p["z"])
            track.append((t, p["state"] == "stand", math.dist(xy, old), math.dist(xy, new)))
        sources.check(all(a[0] < b[0] for a, b in zip(track, track[1:])) and
                      track[-1][0] == ms(case["last_sample_s"]), key)
        hits = [t for t, stand, _, d in track if t >= clock and stand and d <= 6]
        cue, = [r for r in report["rubrics"] if r["cue_type"] == "change_of_mind"]
        sources.check(cue["yes"] == bool(hits) and
                      hits[:1] == ([ms(case["first_door_hit_s"])] if case["first_door_hit_s"] else []), key)
        for start, value in [("cue", clock)] + [("turn", t) for t in turns]:
            data = [r for r in track if r[0] >= value]
            for scope in ["leg", "full"]:
                rows = [r for r in data if end is None or scope == "full" or r[0] < end]
                longest = 0
                prev = first = None
                for t, *_ in rows:
                    if prev is None or t - prev > 100_000:
                        first = t
                    longest = max(longest, t - first)
                    prev = t
                for radius in [3, 6, 10]:
                    oldspan, old_across = profile(rows, radius, 2, end)
                    newspan, across = profile(rows, radius, 3, end)
                    yield [key, start, scope, radius, len(rows), longest, oldspan, newspan, old_across, across]
