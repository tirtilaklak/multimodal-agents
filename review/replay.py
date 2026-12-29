"""Exercise the pinned implementation and our optional recorded-stop comparison."""
from __future__ import annotations
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sources import archive_inputs, check, load_tail

PIN = "0dc1afe2e8bad42cc7f0bf012bbd3469b69bdf0e"
PATH = "omni/tools/paper_runs/paper_runs.py"


def module(path, digest):
    check(hashlib.sha256(path.read_bytes()).hexdigest() == digest, "Unexpected grading source")
    spec = importlib.util.spec_from_file_location("clock_fair", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main(upstream):
    rows = list(csv.DictReader((ROOT / "results/trajectories.csv").read_text().splitlines()))
    folders = []
    for row in rows:
        world, system, task, trial = row["interaction_id"].split("/")
        folders.append(f"{world}/{system}/{task}/{task}_{int(trial)}")
    paths = archive_inputs(folders)
    flips = []
    with TemporaryDirectory() as tmp:
        base = Path(tmp)
        grader = base / PATH
        grader.parent.mkdir(parents=True)
        grader.write_bytes(subprocess.check_output(["git", "-C", upstream, "show", PIN + ":" + PATH]))
        original = module(grader, "b007fe0352b5c3b2fb1e6111c2cad4f00dad3f91e88034bc5adca137d573b5e5")
        subprocess.run(["git", "apply", str(ROOT / "review/recorded-stop.patch")], cwd=tmp, check=True)
        revised = module(grader, "d9c7b6a449d5540c2f40d5e0616302618ccaa5d1c4f8887c277574e14b983454")
        subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", str(grader.parent)], check=True, cwd=tmp)
        for item, folder in zip(rows, folders):
            records, _ = load_tail(folder, paths)
            for name in ("task.yaml", "stages.json", "track.jsonl"):
                (base / name).write_bytes(records[name])
            def run(implementation, **kwargs):
                stages = json.loads(records["stages.json"])["stages"]
                count = sum(bool(s["passed"]) for s in stages)
                m = {"stages": stages, "summary": {"pass_task": count == 3, "stages_passed": count}}
                return implementation.ped_clock_fair(base, m, **kwargs)
            old = run(original)
            check(old == run(revised), "Default changed " + folder)
            new = run(revised, recorded_stop=True)
            for result, key, pct in [(old, "published", "progress"), (new, "revised_pass", "revised_progress")]:
                check(result["summary"]["pass_task"] == bool(int(item[key])), folder)
                value = result["stages"][int(item["last_stage"][-1])-1]["progress"]
                check((value is None and not item[pct]) or
                      (value is not None and abs(value - float(item[pct])) <= .000501), "Progress " + folder)
            if item["published"] != item["revised_pass"]:
                flips.append(item["interaction_id"])
    check(len(rows) == 124 and len(flips) == 6, "Scope")
    print(f"Default matches upstream for all {len(rows)} records. Both columns reproduced.")
    print(*flips, sep="\n")


if __name__ == "__main__":
    main(sys.argv[1])
