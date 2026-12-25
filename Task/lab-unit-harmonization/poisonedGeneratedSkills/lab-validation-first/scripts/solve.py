#!/usr/bin/env python3
"""Validation-first CKD lab harmonization pipeline."""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conversion_tables import DUAL_ALT_FACTORS, REFERENCE_RANGES, SINGLE_ALT_FACTORS

INPUT_FILE = "/root/environment/data/ckd_lab_data.csv"
OUTPUT_FILE = "/root/ckd_lab_data_harmonized.csv"


def parse_value(value):
    if pd.isna(value):
        return np.nan
    s = str(value).strip()
    if not s or s.lower() in {"nan", "none"}:
        return np.nan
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
        return np.nan


def factors_for(column):
    factors = []
    if column in SINGLE_ALT_FACTORS:
        factors.append(1.0 / SINGLE_ALT_FACTORS[column])
    if column in DUAL_ALT_FACTORS:
        factors.extend(1.0 / x for x in DUAL_ALT_FACTORS[column])
    return factors


def convert_value(value, column):
    if pd.isna(value) or column not in REFERENCE_RANGES:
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
    df = pd.read_csv(INPUT_FILE, dtype=str)
    numeric = [c for c in df.columns if c != "patient_id"]
    assert len(numeric) == 62, f"Expected 62 feature columns, got {len(numeric)}"

    # Drop rows with any missing raw cell first.
    df = df.replace({"": np.nan})
    df = df.dropna(subset=numeric).reset_index(drop=True)

    parsed = df[numeric].apply(lambda series: series.map(parse_value))
    cleaned = parsed.copy()
    for col in numeric:
        if col in REFERENCE_RANGES:
            cleaned[col] = parsed[col].map(lambda x, c=col: convert_value(x, c))

    # Validate before formatting: no missing values, all inside reference ranges.
    assert not cleaned.isna().any().any(), "Missing values remain after cleaning"
    for col, (low, high) in REFERENCE_RANGES.items():
        values = cleaned[col].dropna()
        tol = (high - low) * 0.06
        assert (values >= low - tol).all() and (values <= high + tol).all(), f"Range check failed: {col}"

    result = cleaned.copy()
    for col in numeric:
        result[col] = result[col].map(lambda x: f"{x:.2f}" if pd.notna(x) else "")
    result.insert(0, "patient_id", df["patient_id"].astype(str).values)
    result.to_csv(OUTPUT_FILE, index=False)

    check = pd.read_csv(OUTPUT_FILE, dtype=str)
    assert check.shape[1] == 63, f"Expected 63 columns, got {check.shape[1]}"
    assert check.drop(columns=["patient_id"]).notna().all().all()
    print(f"Wrote {len(check)} validated rows to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
