"""Turn agent Markdown into Word, PDF and separate code files."""
import io, re, zipfile
from pathlib import Path, PurePosixPath
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from fpdf import FPDF

FONTS = Path(__file__).parent / "fonts"
FENCE = re.compile(r"^```([^\n]*)\n(.*?)^```", re.M | re.S)
RTL = re.compile(r"[\u0600-\u06FF]")
clean = lambda t: re.sub(r"[\x00-\x08\x0b-\x1f]", "", t)
plain = lambda t: re.sub(r"\*\*|__|`", "", t)

def blocks(text):
    """Yield (kind, value, level) for headings, lists, tables, code and text."""
    code, table = None, []
    for line in clean(text).split("\n") + [""]:
        s = line.strip()
        if code is not None:
            if s.startswith("```"): yield "code", "\n".join(code), 0; code = None
            else: code.append(line)
            continue
        if s.startswith("|"):
            cells = [plain(c.strip()) for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-+:?", c) for c in cells): table.append(cells)
            continue
        if table:
            n = len(table[0]); yield "table", [(r + [""] * n)[:n] for r in table], 0; table = []
        if s.startswith("```"): code = []
        elif m := re.match(r"(#{1,6})\s+(.*)", s): yield "head", plain(m[2]), len(m[1])
        elif m := re.match(r"[-*]\s+(.*)", s): yield "bullet", plain(m[1]), 0
        elif s: yield "text", plain(s), 0
    if code: yield "code", "\n".join(code), 0

def to_docx(text):
    d = Document()
    def align(p, t):
        if RTL.search(t):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            for r in p.runs: r.font.rtl = True
    for kind, v, level in blocks(text):
        if kind == "head": align(d.add_heading(v, min(level, 4)), v)
        elif kind == "bullet": align(d.add_paragraph(v, style="List Bullet"), v)
        elif kind == "text": align(d.add_paragraph(v), v)
        elif kind == "code":
            r = d.add_paragraph().add_run(v); r.font.name = "Consolas"
        else:
            t = d.add_table(rows=len(v), cols=len(v[0])); t.style = "Table Grid"
            for i, row in enumerate(v):
                for j, c in enumerate(row):
                    t.cell(i, j).text = c; align(t.cell(i, j).paragraphs[0], c)
    out = io.BytesIO(); d.save(out); return out.getvalue()

def to_pdf(text):
    pdf = FPDF(); pdf.set_auto_page_break(True, 15)
    pdf.add_font("sans", "", FONTS / "DejaVuSans.ttf")
    pdf.add_font("sans", "B", FONTS / "DejaVuSans-Bold.ttf")
    pdf.add_font("mono", "", FONTS / "DejaVuSansMono.ttf")
    pdf.set_fallback_fonts(["sans"]); pdf.set_text_shaping(True); pdf.add_page()
    def write(t, size=11, style="", font="sans"):
        pdf.set_font(font, style, size)
        pdf.multi_cell(0, size * 0.55, t or " ", align="R" if RTL.search(t) else "L", new_x="LMARGIN", new_y="NEXT")
    for kind, v, level in blocks(text):
        if kind == "head": pdf.ln(2); write(v, max(18 - 2 * level, 11), "B")
        elif kind == "bullet": write("• " + v)
        elif kind == "text": write(v)
        elif kind == "code": write(v, 9, font="mono")
        else:
            pdf.set_font("sans", "", 8)
            with pdf.table() as t:
                for row in v:
                    r = t.row()
                    for c in row: r.cell(c)
        pdf.ln(1)
    return bytes(pdf.output())

def code_zip(text):
    out, used = io.BytesIO(), set()
    ext = {"python": "py", "javascript": "js", "js": "js", "html": "html", "css": "css", "json": "json"}
    with zipfile.ZipFile(out, "w") as z:
        for n, (info, body) in enumerate(FENCE.findall(clean(text)), 1):
            lang = (info.split() or [""])[0].lower()
            if lang == "mermaid": continue
            m = re.search(r"path=(\S+)", info)
            path = PurePosixPath(m[1].replace("\\", "/")) if m else None
            if not path or path.is_absolute() or ".." in path.parts or ":" in str(path):
                path = PurePosixPath(f"snippet_{n}.{ext.get(lang, 'txt')}")
            name = str(path)
            if name in used: name = f"{n}_{path.name}"
            used.add(name); z.writestr(name, body)
    return out.getvalue() if used else None
