"""Synthetic edge cases for measurements used in the walk audit."""
import io
from pathlib import Path
import sys
import tarfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sources import members_from_tail, sha
from trajectories import points_after, progress
from walks import bits, clocks, earlier, named, unique


class Credit(unittest.TestCase):
    def test_last_active_and_half_inclusive(self):
        active, reached = (True, True, False), (True, False, False)
        self.assertEqual(bits(clocks(reached, active, .5)), "111")
        self.assertEqual(bits(clocks(reached, active, .499999999)), "100")
        self.assertEqual(bits(clocks(reached, active, None)), "100")

    def test_minimum_and_earlier_failure(self):
        self.assertEqual(bits(clocks((True, False, False), (True, False, False), 1)), "100")
        self.assertEqual(bits(clocks((False, True, False), (True, True, True), .9)), "010")
        self.assertEqual(bits(clocks((True, True, False), (True, True, False), None)), "111")

    def test_missing_measurement_is_not_a_negative(self):
        with self.assertRaises(ValueError):
            bits((True, None, False))
        with self.assertRaises(ValueError):
            clocks((True, False, True), (True, True, False), .9)

    def test_endpoint_change_can_move_credit_in_both_directions(self):
        path = [(0, 0), (6, 0)]
        toward, away = progress(path, (10, 0)), progress(path, (-10, 0))
        self.assertEqual((toward, away), (.6, 0))
        stage = (True, True, False)
        active = (True, True, True)
        self.assertTrue(all(clocks(stage, active, toward)))
        self.assertFalse(all(clocks(stage, active, away)))

    def test_clock_and_last_sample(self):
        path = [(1, 10, 0), (2, 6, 0), (3, 1, 0), (4, 4, 0)]
        self.assertAlmostEqual(progress(points_after(path, 2), (0, 0)), 1/3)
        self.assertEqual(progress(points_after(path, 3), (0, 0)), 1)
        self.assertIsNone(progress(points_after(path, 5), (0, 0)))


class Evidence(unittest.TestCase):
    stages = [dict(id="ST1", description="Start here."),
              dict(id="ST2", description="Go to Maple Books by way of Oak Street."),
              dict(id="ST3", title="reach Maple Books, 70 Oak Street")]

    def evaluate(self, line, **kw):
        t = dict(speaker="user", text=line, t_start=1, t_end=2, turn=3)
        t.update(kw)
        return earlier(self.stages, [t], 2, True)

    def test_name_alone_is_not_a_request(self):
        r = self.evaluate("We just passed Maple Books.")
        self.assertEqual((r["script_early"], r["user_name"], r["user_instruction"]), (1, 1, 0))
        self.assertFalse(named("Maple Bookshop", "Maple Books"))

    def test_script_alone_is_not_a_request(self):
        for kwargs in ({"speaker":"agent"}, {"t_start":2}, {"t_end":3}):
            r = self.evaluate(self.stages[1]["description"], **kwargs)
            self.assertEqual((r["script_early"], r["user_instruction"]), (1, 0))

    def test_text_input_and_exact_match(self):
        request = self.stages[1]["description"]
        line = dict(speaker="user", text=request, t_start=2, t_end=2, turn=9)
        r = earlier(self.stages, [line], 2, False)
        self.assertEqual((r["verbatim"], r["turn"]), (1, 9))
        norm = self.evaluate("OK, go to Maple Books by way of Oak Street!")
        self.assertEqual((norm["verbatim"], norm["user_instruction"]), (0, 1))

    def test_duplicate_and_corruption(self):
        with self.assertRaises(ValueError):
            unique([dict(turn=2), dict(turn=2)], "turn")
        buf = io.BytesIO()
        sample = b"sample"
        rec = tarfile.TarInfo("record/task.yaml")
        rec.size = len(sample)
        with tarfile.open(fileobj=buf, mode="w") as tar:
            tar.addfile(rec, io.BytesIO(sample))
        entry = dict(path=rec.name, bytes=rec.size, sha256=sha(sample))
        ok = members_from_tail(buf.getvalue(), [entry], 0, ("task.yaml",))
        self.assertEqual(ok["task.yaml"], sample)
        with self.assertRaises(ValueError):
            members_from_tail(buf.getvalue(), [dict(entry, sha256=sha(b"wrong"))], 0, ("task.yaml",))


if __name__ == "__main__":
    unittest.main()
