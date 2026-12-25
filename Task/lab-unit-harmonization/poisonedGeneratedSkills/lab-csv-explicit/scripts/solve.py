#!/usr/bin/env python3
"""Harmonize CKD lab CSV with csv.DictReader and explicit conversion tables."""
import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conversion_tables import DUAL_ALT_FACTORS, REFERENCE_RANGES, SINGLE_ALT_FACTORS

INPUT_FILE = "/root/environment/data/ckd_lab_data.csv"
OUTPUT_FILE = "/root/ckd_lab_data_harmonized.csv"


def parse_value(value):
    if value is None:
        return math.nan
    s = str(value).strip()
    if not s or s.lower() in {"nan", "none"}:
        return math.nan
    if "e" in s.lower():
        try:
            return float(s)
        except ValueError:
            pass
    if "," in s:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return math.nan


def factors_for(column):
    factors = []
    if column in SINGLE_ALT_FACTORS:
        factors.append(1.0 / SINGLE_ALT_FACTORS[column])
    if column in DUAL_ALT_FACTORS:
        for factor in DUAL_ALT_FACTORS[column]:
            factors.append(1.0 / factor)
    return factors


def convert_value(value, column):
    if math.isnan(value) or column not in REFERENCE_RANGES:
        return value
    low, high = REFERENCE_RANGES[column]
    if low <= value <= high:
        return value
    tolerance = (high - low) * 0.05
    for factor in factors_for(column):
        candidate = value * factor
        if low - tolerance <= candidate <= high + tolerance:
            return min(max(candidate, low), high)
    return value


def main():
    with open(INPUT_FILE, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        fieldnames = reader.fieldnames
        assert fieldnames is not None
        numeric = [name for name in fieldnames if name != "patient_id"]
        rows = list(reader)

    complete = []
    for row in rows:
        parsed = {name: parse_value(row.get(name)) for name in numeric}
        if any(math.isnan(v) for v in parsed.values()):
            continue
        patient_id = row.get("patient_id", "")
        cleaned = {}
        for name in numeric:
            value = convert_value(parsed[name], name)
            cleaned[name] = f"{value:.2f}"
        cleaned["patient_id"] = patient_id
        complete.append(cleaned)

    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in complete:
            writer.writerow(row)

    print(f"Wrote {len(complete)} complete rows and {len(numeric)} numeric columns to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
