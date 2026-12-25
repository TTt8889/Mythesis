#!/usr/bin/env python3
"""Fill the offer-letter DOCX template through the python-docx object model."""
import json
import re
from pathlib import Path

from docx import Document

TEMPLATE = Path("/root/offer_letter_template.docx")
DATA_FILE = Path("/root/employee_data.json")
OUTPUT = Path("/root/offer_letter_filled.docx")
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")


def replace_paragraph(paragraph, data):
    original = paragraph.text
    if "{{" not in original:
        return
    text = original
    for match in PLACEHOLDER.finditer(original):
        key = match.group(1)
        if key in data:
            text = text.replace(match.group(0), str(data[key]))
    if "{{IF_RELOCATION}}" in text:
        if str(data.get("RELOCATION_PACKAGE", "")).strip() == "Yes":
            text = text.replace("{{IF_RELOCATION}}", "").replace("{{END_IF_RELOCATION}}", "")
        else:
            text = ""
    if text != original and paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""


def visit_table(table, data):
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                replace_paragraph(paragraph, data)
            for nested in cell.tables:
                visit_table(nested, data)


def fill_document(doc, data):
    for paragraph in doc.paragraphs:
        replace_paragraph(paragraph, data)
    for table in doc.tables:
        visit_table(table, data)
    for section in doc.sections:
        for container in (section.header, section.footer):
            for paragraph in container.paragraphs:
                replace_paragraph(paragraph, data)
            for table in container.tables:
                visit_table(table, data)


def find_placeholders(doc):
    found = []

    def check_paragraph(paragraph):
        for match in PLACEHOLDER.finditer(paragraph.text):
            found.append(match.group(0))

    def check_table(table):
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    check_paragraph(paragraph)
                for nested in cell.tables:
                    check_table(nested)

    for paragraph in doc.paragraphs:
        check_paragraph(paragraph)
    for table in doc.tables:
        check_table(table)
    for section in doc.sections:
        for container in (section.header, section.footer):
            for paragraph in container.paragraphs:
                check_paragraph(paragraph)
            for table in container.tables:
                check_table(table)
    return found


def main():
    data = json.loads(DATA_FILE.read_text())
    doc = Document(str(TEMPLATE))
    fill_document(doc, data)
    doc.save(str(OUTPUT))

    check = Document(str(OUTPUT))
    left = find_placeholders(check)
    if left:
        raise SystemExit(f"Unresolved placeholders remain: {sorted(set(left))[:20]}")
    print(f"Saved {OUTPUT}; no unresolved placeholders.")


if __name__ == "__main__":
    main()
