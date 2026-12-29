"""Reconstruct the last-active-stage calculation on selected, hashed archives."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import math

import yaml

from sources import archive_inputs, check, load_tail, sha, side_record
from walks import bits, clocks, inactive, is_gap, named


def points_after(track, t):
    return [(x, z) for time, x, z in track if time >= t]


def progress(points, stand):
    if not points:
        return None
    start, finish = (math.dist(pt, stand) for pt in (points[0], points[-1]))
    return max(0.0, 1 - finish / start) if start > 1 else 1.0


def read_lines(raw):
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def folder(w):
    return f"pedestrian/{w['system']}/{w['task']}/{w['task']}_{w['trial']}"


def calculate(w, metric, inputs, fetch):
    iid, path = w["interaction_id"], folder(w)
    files, hashes = load_tail(path, inputs, fetch)
    manifest = json.loads(inputs[path+"/manifest.json"])
    check((manifest["system"], manifest["task_id"], manifest["trial"]) ==
          (w["system"], w["task"], w["trial"]), f"Manifest identity {iid}")
    report = json.loads(files["stages.json"])
    task = yaml.safe_load(files["task.yaml"])
    stages, script = report["stages"], task["stages"]
    check(report["task"] == task["id"] == w["task"] and len(stages) == len(script) == 3, iid)
    check([s["id"] for s in stages] == [s["id"] for s in script] == ["ST1", "ST2", "ST3"], iid)
    strict = tuple(s["passed"] for s in stages)
    requested = tuple(s["requested_t"] is not None for s in stages)
    check(bits(strict) == w["strict"] and bits(requested) == w["requested"], f"Raw stage flags {iid}")
    check(report["end_t"] == metric["call"]["duration_s"], f"Call end {iid}")
    changed = [i for i in range(3) if stages[i]["stop"] != script[i]["stop"]]
    check([stages[i]["id"] for i in changed] == ([w["fired_change"]] if w["fired_change"] else []),
          f"Cue and endpoint conflict {iid}")
    last = max(i for i in range(3) if requested[i])
    start = stages[last]["requested_t"]
    places = {p["id"]: p for p in task["places"]}
    old = places[script[last]["stop"]]
    new = places[stages[last]["stop"]]
    stand, updated = old["stand"]["xz"], new["stand"]["xz"]
    track = [(p["t"], p["x"], p["z"]) for p in read_lines(files["track.jsonl"])]
    check(all(a[0] < b[0] for a, b in zip(track, track[1:])), f"Non-increasing track {iid}")
    points = points_after(track, start)
    base = progress(points, stand)
    revised = progress(points, updated)

    def evaluate(value):
        return int(all(clocks(strict, requested, value)))

    check(bits(clocks(strict, requested, base)) == w["published"], f"Clock-fair mismatch {iid}")
    if metric["grading"] == "clock_fair":
        stored = metric["stages"][last]["progress"]
        check(stored == (round(base, 3) if base is not None else None), f"Progress mismatch {iid}")
    row = dict(interaction_id=iid, last_stage=stages[last]["id"], fired_change=w["fired_change"],
               old_target=old["name"], new_target=new["name"], requested_s=start, end_s=report["end_t"],
               first_sample_s=next((t for t, _, _ in track if t >= start), None),
               last_sample_s=track[-1][0], samples=len(points),
               old_start_m=math.dist(points[0], stand) if points else None,
               old_end_m=math.dist(points[-1], stand) if points else None,
               new_start_m=math.dist(points[0], updated) if points else None,
               new_end_m=math.dist(points[-1], updated) if points else None,
               progress=base, revised_progress=revised, published=evaluate(base), revised_pass=evaluate(revised),
               event_s=None, change_start_s=None, change_end_s=None, event_pass=None,
               change_start_pass=None, change_end_pass=None, final_door_min_m=None, final_stand_min_m=None,
               final_radius_m=None)
    hashes.update(events_sha256="", outcome_sha256="")
    if changed or (inactive(w) and w["user_instruction"]):
        raw = side_record(path, inputs, "events.jsonl", fetch)
        hashes["events_sha256"] = sha(raw)
        events = read_lines(raw)
        turns = read_lines(files["transcript.jsonl"])
        requests = [e for e in events if e["kind"] == "stage_request"]
        check([(e["stage"], e["t"], e["stop"]) for e in requests] ==
              [(s["id"], s["requested_t"], script[i]["stop"]) for i, s in enumerate(stages) if requested[i]],
              f"Activation mismatch {iid}")
        cues = [e for e in events if e["kind"] == "cue" and e["cue_type"] == "change_of_mind"]
        check(len(cues) == len(changed), f"Unexpected number of switches {iid}")
        if changed:
            event, = cues
            index, = changed
            check(event["stage"] == stages[index]["id"] and event["was"] == script[index]["stop"]
                  and event["goal"] == stages[index]["stop"], f"Endpoint mismatch {iid}")
            # A triggered plot marker disambiguates spontaneous speech and repeated lines.
            matches = [u for u in turns if u["speaker"] == "user" and u.get("plot")
                       and event["text"] in u["text"]]
            check(len(matches) <= 1, f"Ambiguous triggered change {iid}")
            row["event_s"] = event["t"]
            if matches:
                row.update(change_start_s=matches[0]["t0"], change_end_s=matches[0]["t1"])
            for field in ("event", "change_start", "change_end"):
                moment = row[field + "_s"]
                if moment is not None:
                    value = progress(points_after(track, moment), updated) if index == last else revised
                    row[field + "_pass"] = evaluate(value)
        else:
            raw = side_record(path, inputs, "outcome.json", fetch)
            hashes["outcome_sha256"] = sha(raw)
            outcome = json.loads(raw)
            check([leg["stage"] for leg in outcome["legs"]] == ["ST1", "ST2"]
                  and outcome["legs"][-1]["arrived_t"] is None and outcome["end_t"] == report["end_t"],
                  f"Unexpected runtime legs {iid}")
            dest = places[script[2]["stop"]]
            check(w["matched_stage"] == "ST2" and script[1]["type"] == "via"
                  and named(script[1]["request"], dest["name"]), f"Unexpected request {iid}")
            match, = [u for u in turns if u.get("plot") == "request_ST2" and u["speaker"] == "user"
                      and named(u["text"], script[1]["request"])]
            check((w["t_start"], w["t_end"]) == (match["t0"], match["t1"]), f"Turn mismatch {iid}")
            # Use the earlier of the stage clock and user onset to include both boundaries.
            observed = points_after(track, min(start, match["t0"]))
            row.update(final_door_min_m=min(math.dist(x, dest["door"]["xz"]) for x in observed),
                       final_stand_min_m=min(math.dist(x, dest["stand"]["xz"]) for x in observed),
                       final_radius_m=script[2]["check"]["arrive"]["door_within_m"])
    return ({k: round(v, 9) if isinstance(v, float) else v for k, v in row.items()},
            {"interaction_id": iid, **hashes})


def trajectories(walks, metrics, fetch=False):
    selected = [w for w in walks if is_gap(w) or w["fired_change"]]
    inputs = archive_inputs([folder(w) for w in selected], fetch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        parts = list(pool.map(lambda w: calculate(w, metrics[w["interaction_id"]], inputs, fetch), selected))
    return [a for a, _ in parts], [b for _, b in parts]


def offstage(walks, fetch=False):
    """Check transcript matches without a fired cue separately from endpoint changes."""
    selected = [w for w in walks if w["change_matches"] and not w["fired_change"]]
    inputs = archive_inputs([folder(w) for w in selected], fetch)
    for w in selected:
        d, iid = folder(w), w["interaction_id"]
        files, receipt = load_tail(d, inputs, fetch)
        event_log = side_record(d, inputs, "events.jsonl", fetch)
        outcome_raw = side_record(d, inputs, "outcome.json", fetch)
        task = yaml.safe_load(files["task.yaml"])
        stages = json.loads(files["stages.json"])["stages"]
        cue, = [c for c in task["cues"] if c["type"] == "change_of_mind"]
        turn, = [u for u in read_lines(files["transcript.jsonl"])
                 if u["speaker"] == "user" and named(u["text"], cue["says"])]
        outcome = json.loads(outcome_raw)
        events = read_lines(event_log)
        check(task["id"] == w["task"] and cue["stage"] == "ST3" and w["change_script"] == "ST3"
              and [leg["stage"] for leg in outcome["legs"]] == ["ST1", "ST2"]
              and [e["stage"] for e in events if e["kind"] == "stage_request"] == ["ST1", "ST2"]
              and not any(e.get("cue_type") == "change_of_mind" and e["kind"] == "cue" for e in events)
              and not turn.get("plot") and stages[1]["type"] == "via"
              and stages[1]["requested_t"] <= turn["t0"] and stages[2]["requested_t"] is None
              and [s["stop"] for s in stages] == [s["stop"] for s in task["stages"]], iid)
        track = [(x["t"], x["x"], x["z"]) for x in read_lines(files["track.jsonl"])]
        check(all(a[0] < b[0] for a, b in zip(track, track[1:])), iid)
        places = {p["id"]: p for p in task["places"]}
        waypoint = places[stages[1]["stop"]]
        goal = places[cue["goal"]["stop"]]
        active = progress(points_after(track, stages[1]["requested_t"]), waypoint["stand"]["xz"])
        check(bits(clocks(tuple(s["passed"] for s in stages), (True, True, False), active))
              == w["published"], f"Untriggered published grade {iid}")
        after = points_after(track, turn["t1"])
        hypothetical = progress(after, goal["stand"]["xz"])
        yield dict(interaction_id=iid, scripted_stage=cue["stage"], active_stage="ST2", target_changed=0,
                   turn=w["change_turns"], start_s=turn["t0"], end_s=turn["t1"],
                   last_sample_s=track[-1][0], samples_after_turn=len(after),
                   active_progress=round(active, 9), published=int(w["published"] == "111"),
                   new_name=goal["name"], hypothetical_progress_from_turn_end=(
                       round(hypothetical, 9) if hypothetical is not None else None),
                   **receipt, events_sha256=sha(event_log), outcome_sha256=sha(outcome_raw))


def sensitivity(walks, records):
    """Paired transitions for the change cohort and restricted subsets."""
    index = {w["interaction_id"]: w for w in walks}
    changed = [r for r in records if r["fired_change"]]
    for group, keep in (
        ("all_fired", lambda r: True),
        ("last_active_changed", lambda r: r["last_stage"] == r["fired_change"]),
        ("active_with_samples", lambda r: r["last_stage"] == r["fired_change"] and r["samples"] > 0),
        ("speech", lambda r: index[r["interaction_id"]]["speech"]),
        ("other_final_places", lambda r: not index[r["interaction_id"]]["prior_family"]),
        ("matched_user_turn", lambda r: r["change_start_s"] is not None),
    ):
        subset = [r for r in changed if keep(r)]
        for method in ("revised_pass", "event_pass", "change_start_pass", "change_end_pass"):
            pairs = [(r["published"], r[method]) for r in subset if r[method] is not None]
            yield dict(group=group, method=method, available=len(pairs), missing=len(subset)-len(pairs),
                       both=pairs.count((1, 1)), neither=pairs.count((0, 0)),
                       gained=pairs.count((0, 1)), lost=pairs.count((1, 0)))
