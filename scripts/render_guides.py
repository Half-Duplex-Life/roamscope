"""Regenerate the two PDF user guides from their Markdown (developer only: reportlab)."""
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, PageBreak

ROOT=Path(__file__).resolve().parents[1]
NAVY=colors.HexColor("#132944")
TEAL=colors.HexColor("#087f85")
GRAY=colors.HexColor("#34475b")

def footer(canvas, doc):
    w,h=letter
    canvas.setStrokeColor(colors.HexColor("#d7e1e8"))
    canvas.line(44, 39, w-44, 39)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY)
    canvas.drawString(44, 27, "ROAMSCOPE 2.0 | DEVELOPMENT CANDIDATE")
    canvas.drawRightString(w-44,27, f"Page {doc.page}")

def render(name):
    source=ROOT / "docs" / f"{name}.md"
    dest=source.with_suffix(".pdf")
    styles={
        "title": ParagraphStyle("title", fontName="Helvetica-Bold",fontSize=25,leading=30,textColor=NAVY,spaceAfter=6),
        "subtitle": ParagraphStyle("subtitle",fontName="Helvetica-Bold",fontSize=11,leading=15,textColor=TEAL,spaceAfter=12),
        "heading": ParagraphStyle("heading",fontName="Helvetica-Bold",fontSize=14,leading=18,textColor=NAVY,keepWithNext=True,spaceBefore=11,spaceAfter=5),
        "body": ParagraphStyle("body",fontName="Helvetica",fontSize=10.5,leading=14.5,textColor=GRAY,spaceAfter=7),
        "bullet": ParagraphStyle("bullet",fontName="Helvetica",fontSize=10.5,leading=14.5,textColor=GRAY,leftIndent=13,firstLineIndent=-10,spaceAfter=5)}
    story=[]
    for line in source.read_text().splitlines():
        if not line: continue
        line=line.replace("—","-").replace("–","-")
        if line.startswith("# "):
            style="title"; text=line[2:]
        elif line.startswith("## RoamScope"):
            style="subtitle"; text=line[3:]
        elif line.startswith("## "):
            if line.startswith("## 4."): story.append(PageBreak())
            style="heading"; text=line[3:]
        elif line.startswith("- "):
            style="bullet"; text="• "+line[2:]
        else:
            style="body"; text=line
        story.append(Paragraph(escape(text),styles[style]))
    doc=SimpleDocTemplate(str(dest), pagesize=letter, leftMargin=44,rightMargin=44,
                          topMargin=42,bottomMargin=52,title=name.replace("_"," "))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)

if __name__=="__main__":
    for name in ("macOS_User_Guide","Windows_User_Guide"):
        render(name)
