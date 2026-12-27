"""Render the memo's small Markdown subset and check the saved A4 page."""
import os
import re
import sys
from pathlib import Path
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/".deps/memo"))
import pymupdf
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont

base = ROOT/"reports/cfo_memo"
source = base.with_suffix(".md").read_text(encoding="utf8")
folder = Path(os.getenv("MEMO_FONTS", "C:/Windows/Fonts"))
for face, name in [("Text","arial.ttf"), ("Bold","arialbd.ttf")]:
    font = TTFont(face, str(folder/name))
    assert all(ord(c) in font.face.charToGlyph for c in source if not c.isspace())
    fonts.registerFont(font)

width, height = A4
left = 40
right = width-left
ink, teal, muted = "#102E44","#00695D","#385364"
buf = BytesIO()
page = Canvas(buf,pagesize=A4,initialFontName="Text",invariant=1)
page.setTitle("Zippto Night Owl | CFO decision memo")
page.setAuthor("Zippto Night Owl")
y = height-40
plain = []


def draw(x, text, size, face="Text", color=ink, align=False):
    page.setFont(face,size)
    page.setFillColor(color)
    length = fonts.stringWidth(text,face,size)
    if align:
        x -= length
    assert x >= left-.01 and x+length <= right+.01, text
    page.drawString(x,y,text)
    return x+length


def paragraph(text):
    global y
    x = left
    for i,part in enumerate(text.split("**")):
        face = "Bold" if i%2 else "Text"
        for word in part.split():
            length = fonts.stringWidth(word,face,11.5)
            if x+length > right:
                y -= 16
                x = left
            x = draw(x,word,11.5,face)+fonts.stringWidth(" ",face,11.5)
    y -= 25


def table(block):
    global y
    rows = [[v.strip() for v in line.strip("|").split("|")]
            for i,line in enumerate(block.splitlines()) if i!=1]
    ends = [left+8, left+183,left+352,right-8] if len(rows[0])==4 else [left+8,left+316,right-8]
    for i,row in enumerate(rows):
        plain.extend(row)
        total = row[0]=="All cities"
        page.setFillColor(ink if not i else "#DFF2ED" if total else "#F1F5F7" if i%2 else "#FFFFFF")
        page.rect(left,y-6.5,right-left,22,fill=1,stroke=0)
        for j,value in enumerate(row):
            draw(ends[j],value,10 if not i else 10.6,"Bold" if not i or total else "Text",
                 "#FFFFFF" if not i else teal if total else ink,j>0)
        y -= 22
    y -= 6


page.setFillColor(teal)
page.rect(left,y+14,right-left,3,fill=1,stroke=0)
for i,block in enumerate(source.strip().split("\n\n")):
    if block.startswith("|"):
        table(block)
        continue
    text = block.lstrip("# ").replace("**","")
    plain.append(text)
    if not i:
        brand, label = re.split(" {5,}",text)
        draw(left,brand,10,"Bold",teal)
        draw(right,label,10,"Bold",muted,True)
        y -= 34
    elif block.startswith("# "):
        draw(left,text,22,"Bold")
        y -= 20
    elif i==2:
        draw(left,text,10.5,"Text",muted)
        y -= 26
    elif block.startswith("## "):
        y -= 5
        draw(left,text,14,"Bold",teal)
        y -= 22
    else:
        paragraph(block)
page.save()
doc = pymupdf.open(stream=buf.getvalue(),filetype="pdf")
assert len(doc)==1 and max(abs(a-b) for a,b in zip(doc[0].rect[2:],A4)) < .01
assert all(doc.extract_font(f[0])[3] for f in doc[0].get_fonts())
actual = doc[0].get_text()
assert actual.split() == " ".join(plain).split(), actual
bottom = max(b[3] for b in doc[0].get_text("blocks"))
print("Bottom margin in points",height-bottom,"Rupee signs",actual.count("₹"))
assert height-bottom >= 28
preview = ROOT/".deps/cfo_preview.png"
preview.parent.mkdir(exist_ok=True)
doc[0].get_pixmap(dpi=108).save(str(preview))
base.with_suffix(".pdf").write_bytes(buf.getvalue())
