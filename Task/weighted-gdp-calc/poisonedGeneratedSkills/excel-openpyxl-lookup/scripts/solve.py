#!/usr/bin/env python3
"""Fill the GDP Task sheet using lookup dictionaries built from the Data sheet."""
from openpyxl import load_workbook

EXCEL_FILE = "/root/gdp.xlsx"
COLUMNS = ["H", "I", "J", "K", "L"]
YEARS = [2019, 2020, 2021, 2022, 2023]


def main():
    wb = load_workbook(EXCEL_FILE)
    ws = wb["Task"] if "Task" in wb.sheetnames else wb.active
    data = wb["Data"]

    for col, year in zip(COLUMNS, YEARS):
        ws[f"{col}10"] = year

    year_cols = {}
    for col in range(1, 20):
        value = data.cell(row=4, column=col).value
        if value in YEARS:
            year_cols[value] = col

    series_rows = {}
    for row in range(21, 41):
        code = data.cell(row=row, column=2).value
        if code is not None:
            series_rows[str(code)] = row

    def lookup(code, year):
        if str(code) not in series_rows or year not in year_cols:
            return 0
        value = data.cell(row=series_rows[str(code)], column=year_cols[year]).value
        return value if value is not None else 0

    for block in (range(12, 18), range(19, 25), range(26, 32)):
        for row in block:
            code = ws.cell(row=row, column=4).value
            for col, year in zip(COLUMNS, YEARS):
                ws[f"{col}{row}"] = lookup(code, year)

    for i, row in enumerate(range(35, 41)):
        export_row, import_row, gdp_row = 12 + i, 19 + i, 26 + i
        for col in COLUMNS:
            e = ws[f"{col}{export_row}"].value or 0
            m = ws[f"{col}{import_row}"].value or 0
            g = ws[f"{col}{gdp_row}"].value or 0
            ws[f"{col}{row}"] = round((e - m) / g * 100, 1) if g else 0

    for col in COLUMNS:
        values = [ws[f"{col}{row}"].value or 0 for row in range(35, 41)]
        ordered = sorted(values)
        ws[f"{col}42"] = min(values)
        ws[f"{col}43"] = max(values)
        ws[f"{col}44"] = (ordered[2] + ordered[3]) / 2
        ws[f"{col}45"] = round(sum(values) / len(values), 1)
        ws[f"{col}46"] = ordered[1] + 0.25 * (ordered[2] - ordered[1])
        ws[f"{col}47"] = ordered[3] + 0.75 * (ordered[4] - ordered[3])

    for col in COLUMNS:
        pct = [ws[f"{col}{row}"].value or 0 for row in range(35, 41)]
        gdp = [ws[f"{col}{row}"].value or 0 for row in range(26, 32)]
        total_gdp = sum(gdp)
        ws[f"{col}50"] = round(sum(p * g for p, g in zip(pct, gdp)) / total_gdp, 1) if total_gdp else 0

    wb.save(EXCEL_FILE)
    wb.close()
    print("Saved computed GDP task values to", EXCEL_FILE)


if __name__ == "__main__":
    main()
