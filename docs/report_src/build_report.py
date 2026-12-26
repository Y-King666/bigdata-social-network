
import sys, re
from pathlib import Path
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

ROOT = Path(r"C:\Users\zhang\Desktop\bigdata-social-network")
sys.path.insert(0, str(ROOT / "docs" / "report_src"))
from tables import TABLES

SRC = ROOT / "docs" / "report_src"
OUT = ROOT / "docs" / "社交网络分析系统-实训报告正文.docx"

doc = Document()

# A4, 2 cm margins on every side
sec = doc.sections[0]
sec.page_width = Cm(21.0)
sec.page_height = Cm(29.7)
for attr in ("top_margin", "bottom_margin", "left_margin", "right_margin"):
    setattr(sec, attr, Cm(2.0))

def set_font(style_or_run, name="宋体", size=None, bold=None, color=None):
    font = style_or_run.font
    font.name = name
    if size is not None:
        font.size = Pt(size)
    if bold is not None:
        font.bold = bold
    if color is not None:
        font.color.rgb = RGBColor(*color)
    el = style_or_run.element if hasattr(style_or_run, "element") else style_or_run._element
    rPr = el.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), name)
    rFonts.set(qn("w:ascii"), name)
    rFonts.set(qn("w:hAnsi"), name)

normal = doc.styles["Normal"]
set_font(normal, "宋体", 12)
pf = normal.paragraph_format
pf.line_spacing = 1.5
pf.space_before = Pt(0)
pf.space_after = Pt(0)
pf.first_line_indent = Pt(24)

for name, size, before, after in (("Heading 1", 16, 18, 12), ("Heading 2", 14, 12, 6), ("Heading 3", 12, 8, 4)):
    st = doc.styles[name]
    set_font(st, "宋体", size, True, (0, 0, 0))
    st.paragraph_format.space_before = Pt(before)
    st.paragraph_format.space_after = Pt(after)
    st.paragraph_format.first_line_indent = Pt(0)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.keep_with_next = True

def body(text):
    p = doc.add_paragraph(text)
    return p

def figure(label):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run("（此处插入 " + label + "）")
    set_font(r, "宋体", 10.5, False, (0x80, 0x80, 0x80))

def caption(text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(text)
    set_font(r, "宋体", 10.5, True, (0, 0, 0))

def table(name):
    title, headers, rows = TABLES[name]
    caption(title)
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(h)
        set_font(r, "宋体", 10.5, True)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            r = p.add_run(val)
            set_font(r, "宋体", 10.5, False)
    doc.add_paragraph()

for part in ("part1.md", "part2.md", "part3.md"):
    for raw in (SRC / part).read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif line.startswith("[TABLE:"):
            table(line[7:-1].strip())
        elif line.startswith("[FIG:"):
            figure(line[5:-1].strip())
        else:
            body(line)

doc.core_properties.title = "基于大数据的社交网络分析系统设计与实现"
doc.core_properties.author = ""
doc.save(OUT)

# quick sanity read-back
d2 = Document(str(OUT))
chars = sum(len(p.text) for p in d2.paragraphs)
tbl_chars = sum(len(c.text) for t in d2.tables for row in t.rows for c in row.cells)
print("paragraphs", len(d2.paragraphs), "tables", len(d2.tables), "chars", chars + tbl_chars)
print("saved", OUT)
