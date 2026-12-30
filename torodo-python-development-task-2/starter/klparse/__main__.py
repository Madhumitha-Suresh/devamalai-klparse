from __future__ import annotations
import argparse
import sys
import csv
import json
from pathlib import Path
from decimal import Decimal
from collections import Counter

from .parser import load_growers, parse_file


def build_arg_parser():
    p = argparse.ArgumentParser()
    p.add_argument("exports_dir", type=Path)
    p.add_argument("--growers", type=Path, required=True)
    p.add_argument("--out", type=Path, default=Path("out"))
    return p


def run(exports_dir, growers_path, out_dir):
    if not exports_dir.is_dir():
        print(f"Error: exports folder not found: {exports_dir}")
        return 1

    if not growers_path.is_file():
        print(f"Error: growers file not found: {growers_path}")
        return 1

    growers = load_growers(growers_path)
    files = sorted(exports_dir.glob("*.kl3"))

    records = []
    rejects = []
    ignored = 0
    truncated = []
    mismatches = []

    for file in files:
        result = parse_file(file, growers)
        records.extend(result.records)
        rejects.extend(result.rejects)
        ignored += result.ignored_lines

        if result.truncated:
            truncated.append(file.name)
        if result.count_mismatch:
            mismatches.append(file.name)

    records.sort(key=lambda r: (
        r.centre_id, r.date, 0 if r.shift == "M" else 1, r.token
    ))
    rejects.sort(key=lambda r: (r.source_file, r.line_no))

    out_dir.mkdir(parents=True, exist_ok=True)

    with open(out_dir / "collections.jsonl", "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r.to_json_dict()) + "\n")

    with open(out_dir / "rejects.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["source_file", "line_no", "reason", "raw_line"])
        for r in rejects:
            writer.writerow(r.to_row())

    counts = Counter(r.reason for r in rejects)
    reasons = [
        "malformed", "bad_checksum", "duplicate_token", "unknown_grower",
        "inactive_grower", "qty_out_of_range", "flc_out_of_range",
        "moisture_out_of_range", "cancelled"
    ]

    summary = {
        "files_read": len(files),
        "records_accepted": len(records),
        "kg_accepted": float(round(sum((r.kg for r in records), Decimal("0")), 2)),
        "rejected": {reason: counts.get(reason, 0) for reason in reasons},
        "ignored_lines": ignored,
        "truncated_files": truncated,
        "count_mismatch_files": mismatches
    }

    with open(out_dir / "summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("KL-3 parsing completed successfully!")
    print("Files read:", len(files))
    print("Records accepted:", len(records))
    print("Kilograms accepted:", summary["kg_accepted"])
    print("Rejected lines:", len(rejects))
    print("Ignored lines:", ignored)
    print("Output folder:", out_dir)
    return 0


def main(argv=None):
    args = build_arg_parser().parse_args(argv)
    return run(args.exports_dir, args.growers, args.out)


if __name__ == "__main__":
    sys.exit(main())
