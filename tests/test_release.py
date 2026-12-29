"""Independent counts from the small derived CSVs. Uses the Python standard library."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
import csv
import hashlib
import unittest

ROOT = Path(__file__).resolve().parents[1]


def rows(filename):
    with (ROOT / "results" / (filename + ".csv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calls = rows("walks")
        cls.records = rows("trajectories")
        cls.switches = [r for r in cls.records if r["fired_change"]]

    def test_plans(self):
        for stem in ("PROTOCOL", "TRAJECTORY-PLAN", "CHANGE-PLAN"):
            digest = (ROOT / (stem + ".sha256")).read_text().split()[0]
            self.assertEqual(hashlib.sha256((ROOT / (stem + ".md")).read_bytes()).hexdigest(), digest)

    def test_coverage(self):
        keys = {r["interaction_id"] for r in self.calls}
        void_or_absent = {r["interaction_id"] for r in rows("exclusions")}
        metrics = {r["interaction_id"] for r in rows("metrics_sha256")}
        self.assertEqual((len(keys), len(self.calls), len(void_or_absent), len(metrics)), (1196,1196,19,1197))
        self.assertEqual(len(keys | void_or_absent), 9*45*3)
        self.assertEqual(metrics-keys, {"pedestrian/no_audio/ped_m09/2"})
        self.assertEqual(len({r["interaction_id"] for r in self.records}), 124)
        self.assertEqual({r["interaction_id"] for r in self.records},
                         {r["interaction_id"] for r in self.calls
                          if r["fired_change"] or r["strict"] != r["published"]})
        self.assertEqual({r["interaction_id"] for r in self.records},
                         {r["interaction_id"] for r in rows("archive_sha256")})

    def test_paired_outcomes(self):
        pairs = Counter((r["strict"] == "111", r["published"] == "111") for r in self.calls)
        self.assertEqual(pairs, {(True,True):21, (False,True):75, (False,False):1100})
        self.assertEqual([sum(r[k].count("1") for r in self.calls) for k in ("strict","published")],
                         [611,736])
        self.assertEqual(Counter(r["requested"] for r in self.calls if r["strict"] != r["published"]),
                         {"111":25,"110":50})

    def test_published_world_column(self):
        # Table 5, pedestrian column, arXiv 2612.14354v1.
        reported = dict(gpt_live=23.0, gemini_live=5.9, no_audio=13.3, no_vision=10.4,
                        closed_cascaded=17.0, open_cascaded=4.4, realtime_venus=0,
                        gander=0, duplexomni=0)
        for system, rate in reported.items():
            by_task = defaultdict(list)
            for row in self.calls:
                if row["system"] == system:
                    by_task[row["task"]].append(row["published"] == "111")
            self.assertEqual(len(by_task), 45)
            self.assertEqual(round(100*mean(mean(v) for v in by_task.values()),1), rate)

    def test_instruction_evidence(self):
        subset = [r for r in self.calls if r["published"] == "111" and r["requested"] == "110"]
        self.assertEqual(Counter((r["speech"], r["user_instruction"]) for r in subset),
                         {("1","1"):7,("1","0"):33,("0","1"):4,("0","0"):6})
        self.assertEqual(sum(int(r["user_name"]) for r in subset), 21)
        self.assertEqual({r["interaction_id"] for r in self.records if r["final_door_min_m"]},
                         {r["interaction_id"] for r in subset if r["verbatim"] == "1"})
        self.assertTrue(all(float(r["final_door_min_m"]) > float(r["final_radius_m"])
                            for r in self.records if r["final_door_min_m"]))

    def test_early_changes(self):
        untriggered = rows("untriggered")
        self.assertEqual(len(untriggered), 5)
        self.assertEqual(sum(r["samples_after_turn"] == "0" for r in untriggered), 1)
        self.assertEqual({r["interaction_id"] for r in untriggered},
                         {r["interaction_id"] for r in self.calls
                          if not r["fired_change"] and int(r["change_matches"])})
        self.assertTrue(all(r["active_stage"] == "ST2" and r["scripted_stage"] == "ST3"
                            and r["target_changed"] == "0" for r in untriggered))

    def test_transitions_and_start_times(self):
        self.assertEqual(len(self.switches), 57)
        self.assertEqual(Counter((r["published"],r["revised_pass"]) for r in self.switches),
                         {("0","1"):5,("1","0"):1,("1","1"):7,("0","0"):44})
        for r in self.switches:
            for key in ("event_pass", "change_start_pass", "change_end_pass"):
                if r[key]:
                    self.assertEqual(r[key], r["revised_pass"])
        self.assertEqual(sum(not r["change_start_pass"] for r in self.switches), 1)
        self.assertEqual(sum(r["samples"] == "0" for r in self.switches), 2)
        self.assertEqual(len({r["interaction_id"].split("/")[2] for r in self.switches
                              if r["published"] != r["revised_pass"]}), 5)


if __name__ == "__main__":
    unittest.main()
