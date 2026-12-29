"""Verify audio source digests. Store only requested listening windows under .work."""
import argparse
import csv
import io
from pathlib import Path
import re
import sys
import wave
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from sources import CACHE, check, request, sha


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    scope = parser.add_mutually_exclusive_group(required=True)
    scope.add_argument("--all", action="store_true")
    scope.add_argument("--flips", action="store_true")
    scope.add_argument("--interaction")
    args = parser.parse_args()
    with (ROOT / "review/listening.csv").open() as f:
        rows = list(csv.DictReader(f))
    check(len(rows) == 64, "Window count")
    if args.interaction:
        rows = [r for r in rows if r["interaction_id"] == args.interaction]
    if args.flips:
        rows = [r for r in rows if int(r["decision_changed"])]
        check(len(rows) == 6, "Flip count")
    check(rows, "No such interaction")
    dest = CACHE / "listening"
    dest.mkdir(parents=True, exist_ok=True)
    source = None
    for r in rows:
        key = r["interaction_id"]
        check(re.fullmatch(r"pedestrian/[a-z_]+/ped_[emh][0-9]{2}/[123]", key), key)
        _, system, task, trial = key.split("/")
        if source != key:
            path = f"pedestrian/{system}/{task}/{task}_{trial}/audio/user.wav"
            size = int(r["bytes"])
            check(0 < size < 40_000_000, "Size guard")
            data = request(path, size)
            source = key
        check(sha(data) == r["wav_sha256"], key)
        out = dest / (key.replace("/", "_") + "_" + str(int(r["turn"])) + ".wav")
        with wave.open(io.BytesIO(data)) as wav:
            sr = wav.getframerate()
            start = max(0, int((float(r["start_s"]) - .5) * sr))
            end = min(wav.getnframes(), int((float(r["end_s"]) + .5) * sr))
            check(end > start, "Empty window")
            wav.setpos(start)
            with wave.open(str(out), "wb") as clip:
                clip.setparams(wav.getparams())
                clip.writeframes(wav.readframes(end-start))
        print(out.name, r["purpose"], r["from_place"], "->", r["to_place"])


if __name__ == "__main__":
    run()
