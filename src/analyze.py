"""Run from study/ with Python 3.11. See METHODS.md for the precise denominators."""
from __future__ import annotations

import argparse
from pathlib import Path

from sources import CACHE, ROOT, fetch_meta, table_files, write_csv
from trajectories import trajectories, offstage, sensitivity
from walks import cohorts, inspect_tables, weighted


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true", help="Fetch missing public inputs at the fixed revision")
    p.add_argument("--tables", type=Path, default=CACHE/"tables", help="Directory with five pinned parquet files")
    p.add_argument("--out", type=Path, default=ROOT/"results")
    p.add_argument("--tables-only", action="store_true", help="Skip selected archive checks, use metrics and tables")
    args = p.parse_args()
    if args.fetch:
        fetch_meta()
    files = table_files(args.tables, args.fetch)
    walks, hashes, exclusions, metrics = inspect_tables(files)
    results = dict(walks=walks, metrics_sha256=hashes, exclusions=exclusions,
                   cohorts=list(cohorts(walks)), weighted=list(weighted(walks)))
    if not args.tables_only:
        records, receipts = trajectories(walks, metrics, args.fetch)
        results.update(trajectories=records, archive_sha256=receipts,
                       untriggered=list(offstage(walks, args.fetch)),
                       sensitivity=list(sensitivity(walks, records)))
        flips = [r for r in records if r["published"] != r["revised_pass"]]
        print(f"{len(records)} trajectories verified. Changing the endpoint changed {len(flips)} labels.")
    for name, rows in results.items():
        write_csv(args.out / (name+".csv"), rows)
    summary = results["cohorts"][0]
    print(f"{summary['n']} scored. {summary['strict']} strict and {summary['published']} published passes.")


if __name__ == "__main__":
    main()
