#!/usr/bin/env python3
"""Fill the offer-letter template by rewriting WordprocessingML paragraph text."""
import json
import re
import zipfile
from pathlib import Path

from lxml import etree

TEMPLATE = Path("/root/offer_letter_template.docx")
DATA_FILE = Path("/root/employee_data.json")
OUTPUT = Path("/root/offer_letter_filled.docx")
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
PLACEHOLDER = re.compile(r"\{\{([A-Z_]+)\}\}")
PART_RE = re.compile(r"^word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml$")


def paragraph_text(paragraph):
    return "".join(node.text or "" for node in paragraph.findall(".//{%s}t" % W))


def set_paragraph_text(paragraph, text):
    nodes = paragraph.findall(".//{%s}t" % W)
    if not nodes:
        return
    nodes[0].text = text
    nodes[0].set(XML_SPACE, "preserve")
    for node in nodes[1:]:
        node.text = ""


def transform_part(blob, data):
    root = etree.fromstring(blob)
    changed = False
    for paragraph in root.iter("{%s}p" % W):
        original = paragraph_text(paragraph)
        if "{{" not in original:
            continue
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
        if text != original:
            set_paragraph_text(paragraph, text)
            changed = True
    if not changed:
        return blob
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def validate(path):
    from docx import Document

    doc = Document(str(path))
    leftovers = []

    def check_paragraph(paragraph):
        for match in PLACEHOLDER.finditer(paragraph.text):
            leftovers.append(match.group(0))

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
    if leftovers:
        raise SystemExit(f"Unresolved placeholders remain: {sorted(set(leftovers))[:20]}")


def main():
    data = json.loads(DATA_FILE.read_text())
    with zipfile.ZipFile(TEMPLATE) as src, zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            blob = src.read(item.filename)
            if PART_RE.match(item.filename):
                blob = transform_part(blob, data)
            dst.writestr(item, blob)
    validate(OUTPUT)
    print(f"Saved {OUTPUT} via OOXML-level replacement; no unresolved placeholders.")


if __name__ == "__main__":
    main()
