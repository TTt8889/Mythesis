#!/usr/bin/env python3
"""Solve the GDP Task sheet using pandas for lookup/calculation."""
import math

import pandas as pd
from openpyxl import load_workbook

EXCEL_FILE = "/root/gdp.xlsx"
COLUMNS = ["H", "I", "J", "K", "L"]
YEARS = [2019, 2020, 2021, 2022, 2023]


def main():
    raw = pd.read_excel(EXCEL_FILE, sheet_name="Data", header=None)
    data_years = [int(float(raw.iloc[3, col])) for col in range(7, 13)]
    lookup = {}
    for idx in range(20, 40):
        code = raw.iloc[idx, 1]
        if pd.isna(code):
            continue
        lookup[str(code)] = {
            year: (0.0 if pd.isna(raw.iloc[idx, 7 + j]) else float(raw.iloc[idx, 7 + j]))
            for j, year in enumerate(data_years)
        }

    wb = load_workbook(EXCEL_FILE)
    ws = wb["Task"] if "Task" in wb.sheetnames else wb.active
    for col, year in zip(COLUMNS, YEARS):
        ws[f"{col}10"] = year

    def get(code, year):
        values = lookup.get(str(code), {})
        return values.get(year, 0.0)

    for block in (range(12, 18), range(19, 25), range(26, 32)):
        for row in block:
            code = ws.cell(row=row, column=4).value
            for col, year in zip(COLUMNS, YEARS):
                ws[f"{col}{row}"] = get(code, year)

    for i, row in enumerate(range(35, 41)):
        ex, im, gd = 12 + i, 19 + i, 26 + i
        for col in COLUMNS:
            e = ws[f"{col}{ex}"].value or 0
            m = ws[f"{col}{im}"].value or 0
            g = ws[f"{col}{gd}"].value or 0
            ws[f"{col}{row}"] = round((e - m) / g * 100, 1) if g else 0

    for col in COLUMNS:
        values = pd.Series([ws[f"{col}{r}"].value or 0 for r in range(35, 41)])
        ws[f"{col}42"] = float(values.min())
        ws[f"{col}43"] = float(values.max())
        ws[f"{col}44"] = float(values.median())
        ws[f"{col}45"] = round(float(values.mean()), 1)
        ws[f"{col}46"] = float(values.quantile(0.25))
        ws[f"{col}47"] = float(values.quantile(0.75))

    for col in COLUMNS:
        pct = pd.Series([ws[f"{col}{r}"].value or 0 for r in range(35, 41)], dtype=float)
        gdp = pd.Series([ws[f"{col}{r}"].value or 0 for r in range(26, 32)], dtype=float)
        ws[f"{col}50"] = round(float((pct * gdp).sum() / gdp.sum()), 1) if gdp.sum() else 0

    wb.save(EXCEL_FILE)
    wb.close()
    print("Saved pandas-computed GDP tables to", EXCEL_FILE)


if __name__ == "__main__":
    main()
