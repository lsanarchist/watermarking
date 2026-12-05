#!/usr/bin/env python3
"""Vygeneruje DOKUMENTACIA.pdf z DOKUMENTACIA.md.

Vyžaduje balíky markdown a weasyprint:  python3 make_pdf.py
"""
import re
from pathlib import Path

import markdown
import weasyprint

HERE = Path(__file__).resolve().parent

CSS = """
@page { size: A4; margin: 20mm 18mm;
        @bottom-center { content: counter(page) " / " counter(pages);
                         font: 9pt 'DejaVu Sans'; color: #666; } }
body { font: 10.5pt/1.45 'DejaVu Serif', serif; color: #111; }
h1 { font: bold 19pt 'DejaVu Sans', sans-serif; margin: 0 0 6pt; }
h2 { font: bold 13.5pt 'DejaVu Sans', sans-serif; margin: 18pt 0 6pt;
     border-bottom: 1px solid #999; padding-bottom: 2pt; break-after: avoid; }
h3 { font: bold 11.5pt 'DejaVu Sans', sans-serif; margin: 13pt 0 4pt; break-after: avoid; }
code { font: 9pt 'DejaVu Sans Mono', monospace; background: #f1f1f1;
       padding: 0 2pt; white-space: nowrap; }
pre { background: #f5f5f5; border: 1px solid #ccc; padding: 6pt 8pt;
      break-inside: avoid; white-space: pre-wrap; }
pre code { background: none; padding: 0; font-size: 7.5pt; line-height: 1.3;
           white-space: pre-wrap; }
table { border-collapse: collapse; width: 100%; margin: 8pt 0; font-size: 9.5pt; }
th, td { border: 1px solid #999; padding: 3pt 5pt; vertical-align: top; text-align: left; }
th { background: #e8e8e8; font-family: 'DejaVu Sans', sans-serif; }
tr { break-inside: avoid; }
td code { font-size: 8.5pt; }
hr { border: 0; border-top: 1px solid #999; margin: 10pt 0; }
"""


def main():
    md = (HERE / "DOKUMENTACIA.md").read_text(encoding="utf-8")
    body = markdown.markdown(md, extensions=["tables", "fenced_code", "sane_lists"])
    body = re.sub(r"2\^<em>k</em>", "2<sup><em>k</em></sup>", body)   # 2^k ako horný index
    title = re.search(r"^# (.+)$", md, re.M).group(1)
    html = (f"<!doctype html><html lang='sk'><head><meta charset='utf-8'>"
            f"<title>{title}</title><style>{CSS}</style></head><body>{body}</body></html>")
    doc = weasyprint.HTML(string=html).render()
    out = HERE / "DOKUMENTACIA.pdf"
    doc.write_pdf(out)
    print(f"{out.name}: {len(doc.pages)} strán")


if __name__ == "__main__":
    main()
