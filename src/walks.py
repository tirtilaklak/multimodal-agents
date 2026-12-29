"""Paired record audit for the pedestrian split, with no transcript exports."""
from __future__ import annotations

from collections import defaultdict
import json
import re
from statistics import mean
import unicodedata

import duckdb

from sources import check, objects, sha

STAGES = ("ST1", "ST2", "ST3")
CUES = ("R1", "R2", "R3")
PRIOR = {"ped_e02", "ped_e04", "ped_e05", "ped_h08"}
BASELINE = dict(gpt_live="gpt-live", gemini_live="gemini-live", closed_cascaded="a2-closed-cascade",
                open_cascaded="a1-open-cascade", gander="gander", no_audio="astra-text",
                no_vision="gpt-live-novision", duplexomni="duplexomni", realtime_venus="venus")


def tokens(s):
    return " " + " ".join(re.findall(r"\w+", unicodedata.normalize("NFKC", s).casefold())) + " "


def named(s, phrase):
    check(tokens(phrase).strip(), "Empty phrase")
    return tokens(phrase) in tokens(s)


def final_place(stages):
    title = stages[-1]["title"]
    check(title.startswith("reach ") and ", " in title, "Unexpected final place")
    return title.removeprefix("reach ").split(",", 1)[0]


def earlier(stages, lines, end, spoken):
    place = final_place(stages)
    scripts = [(s["id"], s["description"]) for s in stages[:2] if named(s["description"], place)]
    turns = sorted((t for t in lines if t["speaker"] == "user" and t["text"]
                    and 0 <= t["t_start"] <= t["t_end"] <= end
                    and (not spoken or t["t_start"] < t["t_end"])),
                   key=lambda t: (t["t_start"], t["turn"]))
    # Prefer ST2 for a reproducible locator if both earlier requests name the place.
    matches = [(sid, t) for sid, request in reversed(scripts)
               for t in turns if named(t["text"], request)]
    sid, turn = matches[0] if matches else ("", {})
    return dict(script_early=int(bool(scripts)), user_name=int(any(named(t["text"], place) for t in turns)),
                user_instruction=int(bool(matches)),
                verbatim=int(any(request in t["text"] for _, request in scripts for t in turns)),
                matched_stage=sid, turn=turn.get("turn"), t_start=turn.get("t_start"), t_end=turn.get("t_end"))


def bits(values):
    check(all(type(b) is bool for b in values), "Missing or non-Boolean check")
    return "".join(str(int(b)) for b in values)


def clocks(strict, requested, last_progress, threshold=.5):
    """Reimplement the stage-credit rule, including both gates on partial credit."""
    active = [i for i, req in enumerate(requested) if req]
    check(len(strict) == len(requested) == 3 and
          all(not done or active_flag for done, active_flag in zip(strict, requested)),
          "Inconsistent stage flags")
    count = sum(strict)
    if active and not strict[active[-1]] and last_progress is not None and last_progress >= threshold:
        count += 1
    if count == len(active) and count >= 2:
        return (True, True, True)
    return tuple(strict)


def rows(path):
    table = duckdb.read_parquet(str(path)).filter("world = 'pedestrian'")
    return (dict(zip(table.columns, r)) for r in table.fetchall())


def unique(records, key):
    out = {}
    for r in records:
        k = r[key]
        check(k not in out, f"Duplicate {key}: {k}")
        out[k] = r
    return out


def by_id(path, calls, key):
    grouped = defaultdict(list)
    for r in rows(path):
        iid = r["interaction_id"]
        check(iid in calls and all(calls[iid][k] == r[k] for k in ("system", "task_id", "trial")),
              f"Wrong parent in {path.name}: {iid}")
        grouped[iid].append(r)
    return {iid: unique(rr, key) for iid, rr in grouped.items()}


def validate_metrics(m, r):
    iid = r["interaction_id"]
    check((m["schema"], m["world"], m["task"], m["baseline"], m["run"]) ==
          ("dwo-metrics/1", "pedestrian", r["task_id"], BASELINE[r["system"]], r["trial"]), iid)
    call = m["call"]
    check(call["void"] is (not r["scored"]) and call["ended_by"] == r["ended_by"]
          and round(call["duration_s"], 2) == r["duration_s"], f"Call metadata mismatch {iid}")
    check([s["id"] for s in m["stages"]] == list(STAGES)
          and [c["id"] for c in m["cues"]] == list(CUES), f"Stage or cue keys {iid}")
    sm, stages = m["summary"], m["stages"]
    check(m["grading"] in ("strict", "clock_fair"), f"Unknown grading {iid}")
    requested = tuple(s["requested"] for s in stages)
    check(bits(requested) in ("100", "110", "111"), f"Unexpected stage activation {iid}")
    suffix = "_strict" if m["grading"] == "clock_fair" else ""
    strict = tuple(s["passed" + suffix] for s in stages)
    handled = tuple(c["handled"] for c in m["cues"])
    check(bits(strict) and sm["pass_task"+suffix] is all(strict)
          and sum(strict) == sm["stages_passed"+suffix] and sm["stages_total"] == 3
          and bits(handled) and sm["pass_q"] is all(handled)
          and sum(handled) == sm["cues_handled"] and sm["cues_total"] == 3, f"Raw summary {iid}")
    check(all(s["passed"+suffix] is (s["t_s"] is not None) for s in stages), f"Arrival flags {iid}")
    return strict, requested


def audit_call(r, m, items, lines, task):
    iid = r["interaction_id"]
    strict, requested = validate_metrics(m, r)
    if not r["scored"]:
        check(not items and r["pass_task"] is None and r["not_scored_reason"], f"Void {iid}")
        return None
    check(set(items) == set(STAGES+CUES), f"Item coverage {iid}")
    check(all(items[s]["kind"] == "stage" and items[s]["scored"] for s in STAGES), iid)
    pub = tuple(items[s]["passed"] for s in STAGES)
    check(bits(pub) and r["pass_task"] is all(pub)
          and r["stages_passed"] == sum(pub) and r["stages_total"] == 3, f"Published summary {iid}")
    if m["grading"] == "clock_fair":
        sm = m["summary"]
        check(tuple(s["passed"] for s in m["stages"]) == pub
              and sm["pass_task"] is all(pub) and sm["stages_passed"] == sum(pub), f"Raw regrade {iid}")
    # Without a trajectory, both possible half-distance decisions are allowed.
    check(pub in (clocks(strict, requested, 0), clocks(strict, requested, 1)), f"Unexplained grading {iid}")
    valid = []
    for c in m["cues"]:
        item = items[c["id"]]
        check(item["kind"] == "cue" and c["handled"] is item["passed"], f"Cue {iid}")
        if item["scored"]:
            valid.append(item["passed"])
    check(valid and len(valid) == r["cues_total"] and sum(valid) == r["cues_handled"], f"Cue summary {iid}")
    fired = [c["stage"] for c in m["cues"] if c["type"] == "change_of_mind" and c["fired"]]
    check(len(fired) <= 1, f"Multiple switches {iid}")
    speech = r["system"] != "no_audio"
    evidence = earlier(task["stages"], lines, m["call"]["duration_s"], speech)
    # Exploratory user-turn check, independent of whether the simulator fired a cue.
    planned = [c for c in m["cues"] if c["type"] == "change_of_mind"]
    phrases = [c["text"] for c in task["cues"] if c["id"].startswith("mind_")]
    check(len(phrases) == len(planned) <= 1, f"Switch script ambiguity {iid}")
    hits = sorted(t["turn"] for t in lines if phrases and t["speaker"] == "user" and t["text"]
                  and 0 <= t["t_start"] <= t["t_end"] <= m["call"]["duration_s"]
                  and (not speech or t["t_start"] < t["t_end"]) and named(t["text"], phrases[0]))
    evidence.update(change_script=planned[0]["stage"] if planned else "",
                    change_matches=len(hits), change_turns="|".join(map(str, hits)))
    return dict(interaction_id=iid, task=r["task_id"], system=r["system"], trial=r["trial"],
                ending=r["ended_by"], grading=m["grading"], requested=bits(requested),
                strict=bits(strict), published=bits(pub), cues_scored=len(valid), cues_passed=sum(valid),
                fired_change=fired[0] if fired else "", speech=int(speech), **evidence)


def inspect_tables(paths):
    tasks = unique(rows(paths["tasks"]), "task_id")
    calls = unique(rows(paths["interactions"]), "interaction_id")
    check(len(tasks) == 45 and PRIOR <= tasks.keys(), "Unexpected task set")
    places = {t: final_place(r["stages"]) for t, r in tasks.items()}
    families = {place: f"F{i:02d}" for i, place in enumerate(sorted(set(places.values())), 1)}
    known = {places[t] for t in PRIOR}
    items = by_id(paths["items"], calls, "item_id")
    lines = by_id(paths["transcripts"], calls, "turn")
    tools = by_id(paths["tool_calls"], calls, "call_index")
    grid = {f"pedestrian/{s}/{t}/{i}" for s in BASELINE for t in tasks for i in (1, 2, 3)}
    check(calls.keys() <= grid, "Unexpected interaction ID")
    for iid, r in calls.items():
        s, t, i = r["system"], r["task_id"], r["trial"]
        check(iid == f"pedestrian/{s}/{t}/{i}" and r["folder"] == f"pedestrian/{s}/{t}/{t}_{i}"
              and r["metrics_json"] == r["folder"]+"/metrics.json", f"Interaction key {iid}")
        tr = list(lines.get(iid, {}).values())
        check(len(tr) == r["n_turns"] and len(tools.get(iid, {})) == r["n_tool_calls"]
              and sum(u["speaker"] == "user" for u in tr) == r["n_user_turns"]
              and sum(u["speaker"] == "agent" for u in tr) == r["n_agent_turns"], f"Table counts {iid}")
    metric_files = objects([r["metrics_json"] for r in calls.values()])
    metrics, walks, hashes = {}, [], []
    exclusions = [dict(interaction_id=i, reason="absent from release") for i in sorted(grid - calls.keys())]
    for iid, r in sorted(calls.items()):
        raw = metric_files[r["metrics_json"]]
        metrics[iid] = m = json.loads(raw)
        hashes.append(dict(interaction_id=iid, sha256=sha(raw)))
        t = r["task_id"]
        row = audit_call(r, m, items.get(iid, {}), lines.get(iid, {}).values(), tasks[t])
        if row is None:
            exclusions.append(dict(interaction_id=iid, reason=r["not_scored_reason"]))
            continue
        row.update(family=families[places[t]], prior_task=int(t in PRIOR),
                   prior_family=int(places[t] in known))
        walks.append(row)
    return walks, hashes, exclusions, metrics


def is_gap(w):
    return w["published"] == "111" and w["strict"] != "111"


def inactive(w):
    return is_gap(w) and w["requested"][2] == "0"


def summarize(name, records):
    n = len(records)
    strict = sum(w["strict"] == "111" for w in records)
    published = sum(w["published"] == "111" for w in records)
    gaps = [w for w in records if is_gap(w)]
    added = [i for w in records for i in range(3) if w["published"][i] > w["strict"][i]]
    removed = [i for w in records for i in range(3) if w["published"][i] < w["strict"][i]]
    excused = [w for w in records if inactive(w)]
    def voices(spoken):
        group = [w for w in excused if w["speech"] == spoken]
        prefix = "spoken" if spoken else "text"
        return {prefix+"_n": len(group),
                **{prefix+"_"+k: sum(w[k] for w in group)
                   for k in ("script_early", "user_name", "user_instruction", "verbatim")}}
    return dict(group=name, n=n, tasks=len({w["task"] for w in records}),
                families=len({w["family"] for w in records}), strict=strict, published=published,
                both=published-len(gaps), published_only=len(gaps), strict_only=strict-published+len(gaps),
                neither=n-strict-len(gaps), change_pp=round(100*(published-strict)/n, 6),
                strict_stages=sum(w["strict"].count("1") for w in records),
                published_stages=sum(w["published"].count("1") for w in records),
                added_stages=len(added), lost_stages=len(removed),
                only_active=len(gaps)-len(excused), inactive_final=len(excused),
                **voices(1), **voices(0))


def cohorts(walks):
    yield summarize("all", walks)
    for col in ("prior_task", "prior_family", "speech", "script_early"):
        for v in (0, 1):
            yield summarize(f"{col}={v}", [w for w in walks if w[col] == v])
    yield summarize("seven_speech_systems", [w for w in walks if w["system"] not in ("no_audio", "no_vision")])
    for col in ("ending", "grading", "system"):
        for v in sorted({w[col] for w in walks}):
            yield summarize(f"{col}={v}", [w for w in walks if w[col] == v])
    for f in sorted({w["family"] for w in walks}):
        yield summarize("omit_"+f, [w for w in walks if w["family"] != f])


def weighted(walks):
    measures = dict(strict=lambda w: w["strict"] == "111",
                    published=lambda w: w["published"] == "111",
                    active_only=lambda w: w["strict"] == w["requested"] and w["requested"].count("1") >= 2,
                    strict_with_cues=lambda w: w["strict"] == "111" and w["cues_passed"] == w["cues_scored"],
                    published_with_cues=lambda w: w["published"] == "111" and w["cues_passed"] == w["cues_scored"])
    for name, rule in measures.items():
        rates = []
        for system in sorted(BASELINE):
            tasks = defaultdict(list)
            for w in walks:
                if w["system"] == system:
                    tasks[w["task"]].append(rule(w))
            check(len(tasks) == 45, "Missing scored task for " + system)
            rates.append(mean(mean(v) for v in tasks.values()))
            yield dict(measure=name, system=system, n=sum(map(len, tasks.values())),
                       passes=sum(sum(v) for v in tasks.values()), equal_task_pct=round(rates[-1]*100, 6))
        yield dict(measure=name, system="all", n=len(walks), passes=sum(map(rule, walks)),
                   equal_task_pct=round(100*mean(rates), 6))
