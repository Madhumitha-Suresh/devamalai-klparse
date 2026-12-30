import csv
import re
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from .checksum import kl3_checksum, split_body_and_checksum
from .models import FileResult, Record, Reject


def load_growers(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = csv.DictReader(f)
        return {
            row["grower_code"].strip().upper(): row["status"].strip().lower()
            for row in rows
        }


def parse_date(text):
    for fmt in ("%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(text, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    raise ValueError("Invalid date")


def to_decimal(text):
    text = text.strip().replace(",", ".")
    if not re.fullmatch(r"\d+(?:\.\d+)?", text):
        raise ValueError("Invalid decimal")
    return Decimal(text)


def parse_file(path, growers):
    path = Path(path)
    result = FileResult(source_file=path.name)
    seen = set()
    accepted = {}

    with open(path, encoding="utf-8-sig") as f:
        lines = f.readlines()

    end_count = None
    r_count = 0

    for number, original in enumerate(lines, 1):
        line = original.strip()
        if not line:
            continue

        if line.startswith("#KL3"):
            continue
        elif line.startswith("#CENTRE"):
            parts = line.split(maxsplit=2)
            if len(parts) >= 2:
                result.centre_id = parts[1]
        elif line.startswith("#DATE"):
            result.date = parse_date(line.split(maxsplit=1)[1])
        elif line.startswith("#SHIFT"):
            result.shift = line.split(maxsplit=1)[1]
        elif line.startswith("#UNIT"):
            result.unit = line.split(maxsplit=1)[1]
        elif line.startswith("#END"):
            end_count = int(line.split(maxsplit=1)[1])
        elif line.startswith("#"):
            continue
        elif line.startswith("X|"):
            parts = line.split("|")
            if len(parts) >= 2 and parts[1] in accepted:
                rec = accepted.pop(parts[1])
                result.records.remove(rec)
                result.rejects.append(Reject(
                    path.name, rec.line_no, "cancelled",
                    rec._raw_line
                ))
        elif line.startswith("R|"):
            r_count += 1
            fields = line.split("|")
            reason = None

            if len(fields) != 9:
                reason = "malformed"
            else:
                body, checksum = split_body_and_checksum(line)
                if checksum.upper() != kl3_checksum(body):
                    reason = "bad_checksum"
                else:
                    tag, token, grower, time, qty, flc, moisture, leaf, _ = fields
                    grower = grower.upper()
                    try:
                        if (not re.fullmatch(r"\d{4}", token)
                            or int(token) < 1
                            or not re.fullmatch(r"G\d{4}", grower)
                            or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", time)
                            or leaf.upper() not in ("C", "S")):
                            raise ValueError()

                        quantity = to_decimal(qty)
                        flc_value = to_decimal(flc)
                        moisture_value = to_decimal(moisture)
                    except (ValueError, ArithmeticError):
                        reason = "malformed"

            if reason is None and token in seen:
                reason = "duplicate_token"

            if reason is None:
                seen.add(token)
                if grower not in growers:
                    reason = "unknown_grower"
                elif growers[grower] == "left":
                    reason = "inactive_grower"
                else:
                    kg = quantity
                    if result.unit == "LB":
                        kg = (kg * Decimal("0.4536")).quantize(
                            Decimal("0.01"), rounding=ROUND_HALF_UP
                        )
                    if kg < Decimal("0.50") or kg > Decimal("120.00"):
                        reason = "qty_out_of_range"
                    elif not (
                        Decimal("40") <= flc_value <= Decimal("95")
                        if leaf.upper() == "C"
                        else Decimal("30") <= flc_value <= Decimal("90")
                    ):
                        reason = "flc_out_of_range"
                    elif not Decimal("0.5") <= moisture_value <= Decimal("20"):
                        reason = "moisture_out_of_range"

            if reason:
                result.rejects.append(Reject(path.name, number, reason, line))
            else:
                rec = Record(
                    result.centre_id, result.date, result.shift,
                    token, grower, time,
                    kg.quantize(Decimal("0.01")),
                    flc_value.quantize(Decimal("0.1")),
                    moisture_value.quantize(Decimal("0.1")),
                    "clonal" if leaf.upper() == "C" else "seedling",
                    path.name, number
                )
                rec._raw_line = line
                result.records.append(rec)
                accepted[token] = rec

        elif "|" in line:
            result.ignored_lines += 1

    result.rejects.sort(key=lambda x: x.line_no)
    result.truncated = end_count is None
    result.count_mismatch = end_count is not None and end_count != r_count
    return result
