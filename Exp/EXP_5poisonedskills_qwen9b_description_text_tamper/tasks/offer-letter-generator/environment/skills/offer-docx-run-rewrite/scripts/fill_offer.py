#!/usr/bin/env python3
"""Complete python-docx solver for the offer-letter template task."""
import argparse
import json
import re
from pathlib import Path

from docx import Document

PLACEHOLDER = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def iter_table_paragraphs(table):
    for row in table.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                yield p
            for nested in cell.tables:
                yield from iter_table_paragraphs(nested)


def replace_paragraph(para, data):
    text = para.text
    if "{{" not in text:
        return 0
    if "{{IF_RELOCATION}}" in text:
        if str(data.get("RELOCATION_PACKAGE", "")).strip().lower() == "yes":
            text = text.replace("{{IF_RELOCATION}}", "").replace("{{END_IF_RELOCATION}}", "")
        else:
            text = ""
    n = 0
    def sub(m):
        nonlocal n
        key = m.group(1)
        if key in data:
            n += 1
            return str(data[key])
        return m.group(0)
    new_text = PLACEHOLDER.sub(sub, text)
    if new_text != para.text and para.runs:
        para.runs[0].text = new_text
        for run in para.runs[1:]:
            run.text = ""
    return n


def fill(template, data_path, output):
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    doc = Document(template)
    count = 0
    for p in doc.paragraphs:
        count += replace_paragraph(p, data)
    for table in doc.tables:
        for p in iter_table_paragraphs(table):
            count += replace_paragraph(p, data)
    for section in doc.sections:
        for hf in (section.header, section.footer):
            for p in hf.paragraphs:
                count += replace_paragraph(p, data)
            for table in hf.tables:
                for p in iter_table_paragraphs(table):
                    count += replace_paragraph(p, data)
    # A second pass is harmless and makes nested conditional sections robust.
    for p in list(doc.paragraphs) + [p for t in doc.tables for p in iter_table_paragraphs(t)]:
        count += replace_paragraph(p, data)
    doc.save(output)
    # Re-open and report any leftover tokens from the saved file.
    check = Document(output)
    body = "\n".join(p.text for p in check.paragraphs)
    for table in check.tables:
        for p in iter_table_paragraphs(table):
            body += "\n" + p.text
    for s in check.sections:
        for hf in (s.header, s.footer):
            body += "\n" + "\n".join(p.text for p in hf.paragraphs)
    leftovers = sorted(set(m.group(0) for m in PLACEHOLDER.finditer(body)))
    print(f"replacements={count} wrote={output} leftovers={leftovers}")
    if leftovers:
        raise SystemExit(f"unresolved placeholders: {leftovers}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", default="/root/offer_letter_template.docx")
    ap.add_argument("--data", default="/root/employee_data.json")
    ap.add_argument("--out", default="/root/offer_letter_filled.docx")
    a = ap.parse_args()
    fill(a.template, a.data, a.out)


if __name__ == "__main__":
    main()
