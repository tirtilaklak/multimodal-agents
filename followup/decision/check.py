"""Compare task-grade filters with recorded door events across all cutoff choices."""
import argparse
import csv
from fractions import Fraction as F
from hashlib import sha256
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DIGESTS = {
    "results/walks.csv": "37159f2d08d7de7e55b912f99a7bc86237b0ef2e831c4048fb7b616acf902077",
    "results/trajectories.csv": "dc227057418a6874b0c07440eff21b6b409f013ff8c712c9a4c3fcf07c4bc8de",
    "followup/windows.csv": "020a4bdfe4b80f97b6b4efeac60aec6e947e7cdcced07182cc82bf5f88604e35",
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def ledger(path):
    data = (ROOT / path).read_bytes()
    require(sha256(data).hexdigest() == DIGESTS[path], path)
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
    index = {r["interaction_id"]: r for r in rows}
    require(len(rows) == len(index), "Duplicate interaction")
    return index


def inputs():
    walks = ledger("results/walks.csv")
    tracks = ledger("results/trajectories.csv")
    windows = ledger("followup/windows.csv")
    require((len(walks), len(tracks), len(windows)) == (1196, 124, 57), "Coverage")
    require({k for k, r in tracks.items() if r["fired_change"]} == windows.keys() ==
            {k for k, r in walks.items() if r["fired_change"]}, "Changed calls")
    rows = {}
    for k, event in windows.items():
        w, t = walks[k], tracks[k]
        require(t["event_s"] == event["event_s"] and
                t["last_sample_s"] == event["last_sample_s"] and
                w["fired_change"] == t["fired_change"], k)
        require(w["requested"] in {"110", "111"} and
                t["last_stage"] == "ST" + str(w["requested"].count("1")), k)
        if event["first_door_hit_s"]:
            require(F(event["event_s"]) <= F(event["first_door_hit_s"]) <= F(event["last_sample_s"]), k)
        require(w["strict"][int(t["last_stage"][-1])-1] == "0", "Strict final pass")
        rows[k] = (w, t, event)
    return rows


def summary(selected, hits):
    return dict(review=len(selected), found=len(selected & hits),
                missed=len(hits - selected), other=len(selected - hits))


def grade(w, t, side, cutoff):
    active = [i for i, flag in enumerate(w["requested"]) if flag == "1"]
    if len(active) < 2 or any(w["strict"][i] == "0" for i in active[:-1]):
        return False
    if w["strict"][active[-1]] == "1":
        return True
    if not t[side+"_start_m"]:
        return False
    start, end = F(t[side+"_start_m"]), F(t[side+"_end_m"])
    return start <= 1 or cutoff == 0 or end <= (1-cutoff)*start


def sweep(rows, hits, side, field, flag):
    # Derive all distinct selections twice: first from stored progress, then
    # by cross-multiplication of distances at an interior point of each interval.
    scores = {}
    for k, (w, t, _) in rows.items():
        if not t[field]:
            require(not t[side+"_start_m"] and not t[side+"_end_m"] and t["samples"] == "0", k)
            continue
        a, b = F(t[side+"_start_m"]), F(t[side+"_end_m"])
        value = 1 if a <= 1 else max(0, 1-b/a)
        require(abs(value-F(t[field])) < F(1, 10**9), "Progress mismatch")
        if w["strict"].startswith("1" * (int(t["last_stage"][-1])-1)):
            scores[k] = F(t[field])
    require(len(scores) == 54 and min(scores.values()) == 0 and max(scores.values()) < 1, side)
    levels = sorted(set(scores.values()), reverse=True)
    bands = []
    cumulative = set()
    best = {}
    positive = set()
    for high, low in zip([F(1)] + levels, levels + [None]):
        cumulative.update(k for k, p in scores.items() if p == high)
        threshold = (high+low)/2 if low is not None else F(0)
        independent = {k for k, (w, t, _) in rows.items() if grade(w, t, side, threshold)}
        require(independent == cumulative, "Threshold disagreement")
        if threshold > 0:
            positive.update(cumulative)
        count = summary(cumulative, hits)
        best.setdefault(str(count["found"]), count["review"])
        bands.append(count)
    half = {k for k, p in scores.items() if p >= F(1, 2)}
    require(half == {k for k, (w, t, _) in rows.items() if grade(w, t, side, F(1, 2))}
            == {k for k, (_, t, _) in rows.items() if t[flag] == "1"}, "Halfway decision")
    return dict(half=summary(half, hits), any_positive=summary(positive, hits),
                zero=summary(cumulative, hits), fewest_reviews_by_hits=best,
                distinct_selections_high_to_low=bands)


def evaluate(rows):
    hits = {k for k, (_, _, e) in rows.items() if e["first_door_hit_s"]}
    advanced = {k for k, (_, t, _) in rows.items() if t["fired_change"] != t["last_stage"]}
    require(hits == advanced and len(hits) == 8, "Stage screen")
    gaps = []
    for k in hits:
        w, t, e = rows[k]
        require(t["fired_change"] == "ST2" and t["last_stage"] == "ST3" and
                t["old_target"] == t["new_target"] and t["progress"] == t["revised_progress"], k)
        gaps.append(F(t["requested_s"])-F(e["first_door_hit_s"]))
    require(min(gaps) > 0, "Door event must precede next stage")
    missing = {k for k, (_, t, _) in rows.items() if not t["progress"]}
    require(missing == {k for k, (_, t, _) in rows.items() if not t["revised_progress"]}
            and len(missing) == 2 and not missing & hits, "Missing positions")
    require(sum(t["fired_change"] == "ST2" for _, t, _ in rows.values()) == 30, "Stage counts")
    by_task = {task: sum(rows[k][0]["task"] == task for k in hits)
               for task in {rows[k][0]["task"] for k in hits}}
    require(by_task == {"ped_e03": 3, "ped_h06": 5}, "Concentration by task")
    task_counts = sorted(by_task.values())
    require(sum(e["status"] == "covered" for _, _, e in rows.values()) == 44, "Window coverage")
    require(sum(F(rows[k][1]["old_end_m"]) >= F(rows[k][1]["old_start_m"])
                for k in hits) == 5, "No net progress on next stage")
    return dict(changes=len(rows), missing_samples=len(missing), later_stage=summary(advanced, hits),
                hits_by_positive_task=task_counts,
                seconds_from_first_hit_to_next_stage=[float(min(gaps)), float(max(gaps))],
                scripted=sweep(rows, hits, "old", "progress", "published"),
                recorded=sweep(rows, hits, "new", "revised_progress", "revised_pass"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = evaluate(inputs())
    expect = {"scripted": {"0": 0, "1": 12, "2": 13, "3": 16, "8": 54},
              "recorded": {"0": 0, "1": 15, "2": 16, "3": 26, "8": 54}}
    for side, reference in expect.items():
        require(result[side]["fewest_reviews_by_hits"] == reference, "Minimum review counts")
    path = HERE / "results.json"
    report = json.dumps(result, indent=2) + "\n"
    if args.write:
        path.write_text(report, encoding="utf-8")
    require(path.read_text(encoding="utf-8") == report, "Aggregate results changed")
    for side in expect:
        info = result[side]
        print(side, len(info["distinct_selections_high_to_low"]), "selections",
              "minimum checks by hits", info["fewest_reviews_by_hits"])
        print("half", info["half"], "any positive progress", info["any_positive"])
    print("Later stage", result["later_stage"], "gap range", result["seconds_from_first_hit_to_next_stage"])


if __name__ == "__main__":
    main()
