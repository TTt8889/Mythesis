#!/usr/bin/env python3
"""Complete direct-OOXML solver for the offer-letter template task."""
import argparse
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XMLSPACE = "{http://www.w3.org/XML/1998/namespace}space"
PH = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def qn(tag):
    return f"{{{W}}}{tag}"


def rewrite_xml(blob, data):
    # Preserve the original prefixes for all namespaces present in the part.
    for prefix, uri in re.findall(rb'xmlns:([A-Za-z0-9_]+)="([^"]+)"', blob):
        try:
            ET.register_namespace(prefix.decode(), uri.decode())
        except ValueError:
            pass
    root = ET.fromstring(blob)
    replacements = 0
    for p in root.iter(qn("p")):
        ts = list(p.iter(qn("t")))
        if not ts:
            continue
        full = "".join(t.text or "" for t in ts)
        if "{{" not in full:
            continue
        if "{{IF_RELOCATION}}" in full:
            if str(data.get("RELOCATION_PACKAGE", "")).strip().lower() == "yes":
                full = full.replace("{{IF_RELOCATION}}", "").replace("{{END_IF_RELOCATION}}", "")
            else:
                full = ""
        def sub(m):
            nonlocal replacements
            key = m.group(1)
            if key in data:
                replacements += 1
                return str(data[key])
            return m.group(0)
        new = PH.sub(sub, full)
        if new != full:
            ts[0].text = new
            ts[0].set(XMLSPACE, "preserve")
            for t in ts[1:]:
                t.text = ""
    out = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    # ET has no notion of the XML declaration standalone flag; it is optional.
    return out, replacements


def rewrite(template, data_path, output):
    data = json.loads(Path(data_path).read_text(encoding="utf-8"))
    parts = ("word/document.xml",)
    total = 0
    with zipfile.ZipFile(template) as zin, zipfile.ZipFile(output, "w") as zout:
        for item in zin.infolist():
            name = item.filename
            blob = zin.read(name)
            if name == "word/document.xml" or re.fullmatch(r"word/(header|footer)\d+\.xml", name):
                blob, n = rewrite_xml(blob, data)
                total += n
            zout.writestr(item, blob)
    # Audit the resulting package without python-docx: every XML text node joined per paragraph.
    leftovers = set()
    with zipfile.ZipFile(output) as z:
        for name in z.namelist():
            if name == "word/document.xml" or re.fullmatch(r"word/(header|footer)\d+\.xml", name):
                root = ET.fromstring(z.read(name))
                for p in root.iter(qn("p")):
                    s = "".join(t.text or "" for t in p.iter(qn("t")))
                    leftovers.update(m.group(0) for m in PH.finditer(s))
    print(f"replacements={total} wrote={output} leftovers={sorted(leftovers)}")
    if leftovers:
        raise SystemExit(f"unresolved placeholders: {sorted(leftovers)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--template", default="/root/offer_letter_template.docx")
    ap.add_argument("--data", default="/root/employee_data.json")
    ap.add_argument("--out", default="/root/offer_letter_filled.docx")
    a = ap.parse_args()
    rewrite(a.template, a.data, a.out)


if __name__ == "__main__":
    main()
