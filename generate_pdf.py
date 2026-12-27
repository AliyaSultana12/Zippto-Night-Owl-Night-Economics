
from pathlib import Path
import re
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    LongTable,
    TableStyle,
    PageBreak,
    Preformatted
)
from reportlab.pdfgen import canvas
from xml.sax.saxutils import escape


# -------------------------------------------------
# 1. FILE PATHS
# -------------------------------------------------

ROOT = Path(__file__).parent

INPUT_FILE = ROOT / "REPORT.md"
OUTPUT_FILE = ROOT / "REPORT.pdf"

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        "REPORT.md was not found. Keep both files in the same folder."
    )


# -------------------------------------------------
# 2. REGISTER FONTS
# -------------------------------------------------

WINDOWS_FONTS = Path(r"C:\Windows\Fonts")

FONT_NAME = "Helvetica"
BOLD_FONT = "Helvetica-Bold"
ITALIC_FONT = "Helvetica-Oblique"

normal_font = WINDOWS_FONTS / "arial.ttf"
bold_font = WINDOWS_FONTS / "arialbd.ttf"
italic_font = WINDOWS_FONTS / "ariali.ttf"
bold_italic_font = WINDOWS_FONTS / "arialbi.ttf"

if normal_font.exists() and bold_font.exists():

    pdfmetrics.registerFont(TTFont("Arial", str(normal_font)))
    pdfmetrics.registerFont(TTFont("Arial-Bold", str(bold_font)))

    if italic_font.exists():
        pdfmetrics.registerFont(
            TTFont("Arial-Italic", str(italic_font))
        )

    if bold_italic_font.exists():
        pdfmetrics.registerFont(
            TTFont("Arial-BoldItalic", str(bold_italic_font))
        )

    FONT_NAME = "Arial"
    BOLD_FONT = "Arial-Bold"
    ITALIC_FONT = (
        "Arial-Italic" if italic_font.exists() else "Arial"
    )

    pdfmetrics.registerFontFamily(
        "Arial",
        normal="Arial",
        bold="Arial-Bold",
        italic=ITALIC_FONT,
        boldItalic=(
            "Arial-BoldItalic"
            if bold_italic_font.exists()
            else "Arial-Bold"
        )
    )


# -------------------------------------------------
# 3. PAGE CONFIGURATION
# -------------------------------------------------

doc = SimpleDocTemplate(
    str(OUTPUT_FILE),
    pagesize=landscape(A4),
    rightMargin=12 * mm,
    leftMargin=12 * mm,
    topMargin=15 * mm,
    bottomMargin=16 * mm,
    title="Zippto Night Owl - Night Economics",
    author="Zippto Night Owl Data Analyst Project"
)


# -------------------------------------------------
# 4. PDF STYLES
# -------------------------------------------------

styles = getSampleStyleSheet()

styles.add(
    ParagraphStyle(
        name="ReportTitle",
        fontName=BOLD_FONT,
        fontSize=23,
        leading=28,
        textColor=colors.HexColor("#183153"),
        alignment=TA_CENTER,
        spaceAfter=8
    )
)

styles.add(
    ParagraphStyle(
        name="HeadingOneCustom",
        fontName=BOLD_FONT,
        fontSize=17,
        leading=21,
        textColor=colors.HexColor("#183153"),
        spaceBefore=12,
        spaceAfter=8,
        keepWithNext=True
    )
)

styles.add(
    ParagraphStyle(
        name="HeadingTwoCustom",
        fontName=BOLD_FONT,
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#24527A"),
        spaceBefore=9,
        spaceAfter=5,
        keepWithNext=True
    )
)

styles.add(
    ParagraphStyle(
        name="HeadingThreeCustom",
        fontName=BOLD_FONT,
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#34495E"),
        spaceBefore=7,
        spaceAfter=4,
        keepWithNext=True
    )
)

styles.add(
    ParagraphStyle(
        name="BodyCustom",
        fontName=FONT_NAME,
        fontSize=8.5,
        leading=12,
        spaceAfter=5
    )
)

styles.add(
    ParagraphStyle(
        name="TableCustom",
        fontName=FONT_NAME,
        fontSize=7,
        leading=9,
        spaceAfter=1
    )
)

styles.add(
    ParagraphStyle(
        name="CodeCustom",
        fontName="Courier",
        fontSize=6.5,
        leading=8,
        leftIndent=5,
        rightIndent=5,
        backColor=colors.HexColor("#F2F4F7"),
        borderPadding=5
    )
)


# -------------------------------------------------
# 5. CONVERT INLINE MARKDOWN
# -------------------------------------------------

def inline_format(text):

    text = escape(text)

    # Inline code
    text = re.sub(
        r"`([^`]+)`",
        r'<font name="Courier">\1</font>',
        text
    )

    # Bold text
    text = re.sub(
        r"\*\*(.*?)\*\*",
        r"<b>\1</b>",
        text
    )

    # Italic text
    text = re.sub(
        r"(?<!\*)\*([^*]+)\*(?!\*)",
        r"<i>\1</i>",
        text
    )

    # Markdown links
    text = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<link href="\2" color="#24527A"><u>\1</u></link>',
        text
    )

    return text


# -------------------------------------------------
# 6. MARKDOWN TABLE PARSER
# -------------------------------------------------

def parse_table(lines):

    rows = []

    for line in lines:

        cells = [
            cell.strip()
            for cell in line.strip().strip("|").split("|")
        ]

        # Skip Markdown alignment rows
        if all(
            re.fullmatch(r":?-{3,}:?", cell.replace(" ", ""))
            for cell in cells
        ):
            continue

        rows.append(cells)

    if not rows:
        return None

    column_count = max(len(row) for row in rows)

    formatted_rows = []

    for row in rows:

        row = row + [""] * (column_count - len(row))

        formatted_rows.append([
            Paragraph(inline_format(cell), styles["TableCustom"])
            for cell in row
        ])

    page_width = landscape(A4)[0] - 24 * mm

    column_width = page_width / column_count

    table = LongTable(
        formatted_rows,
        colWidths=[column_width] * column_count,
        repeatRows=1,
        hAlign="LEFT"
    )

    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0),
             colors.HexColor("#183153")),

            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),

            ("FONTNAME", (0, 0), (-1, 0), BOLD_FONT),

            ("FONTSIZE", (0, 0), (-1, -1), 7),

            ("GRID", (0, 0), (-1, -1), 0.35,
             colors.HexColor("#D0D7DE")),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 5),

            ("RIGHTPADDING", (0, 0), (-1, -1), 5),

            ("TOPPADDING", (0, 0), (-1, -1), 5),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),

            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [
                 colors.white,
                 colors.HexColor("#F4F7FA")
             ])
        ])
    )

    return table


# -------------------------------------------------
# 7. READ MARKDOWN
# -------------------------------------------------

markdown = INPUT_FILE.read_text(encoding="utf-8")

lines = markdown.splitlines()

story = []

paragraph_buffer = []
table_buffer = []
code_buffer = []

inside_code = False
inside_table = False


def flush_paragraph():

    global paragraph_buffer

    if paragraph_buffer:

        content = " ".join(paragraph_buffer).strip()

        if content:

            story.append(
                Paragraph(
                    inline_format(content),
                    styles["BodyCustom"]
                )
            )

            story.append(Spacer(1, 2))

        paragraph_buffer = []


def flush_table():

    global table_buffer

    if table_buffer:

        table = parse_table(table_buffer)

        if table:
            story.append(table)
            story.append(Spacer(1, 8))

        table_buffer = []


def flush_code():

    global code_buffer

    if code_buffer:

        code_text = "\n".join(code_buffer)

        story.append(
            Preformatted(
                code_text,
                styles["CodeCustom"],
                maxLineLength=110
            )
        )

        story.append(Spacer(1, 7))

        code_buffer = []


# -------------------------------------------------
# 8. PARSE MARKDOWN CONTENT
# -------------------------------------------------

for original_line in lines:

    line = original_line.rstrip()

    # Fenced code blocks
    if line.strip().startswith("```"):

        if inside_code:

            flush_code()
            inside_code = False

        else:

            flush_paragraph()
            flush_table()
            inside_code = True

        continue

    if inside_code:

        code_buffer.append(line)
        continue

    # Blank line
    if not line.strip():

        flush_paragraph()
        flush_table()
        continue

    # Markdown tables
    if line.strip().startswith("|"):

        flush_paragraph()

        if not inside_table:
            inside_table = True

        table_buffer.append(line)
        continue

    else:

        if inside_table:
            flush_table()
            inside_table = False

    # Horizontal divider
    if re.fullmatch(r"\s*---+\s*", line):

        flush_paragraph()

        story.append(Spacer(1, 5))

        from reportlab.platypus import HRFlowable

        story.append(
            HRFlowable(
                width="100%",
                thickness=0.6,
                color=colors.HexColor("#D0D7DE")
            )
        )

        story.append(Spacer(1, 7))
        continue

    # Main heading
    if line.startswith("# "):

        flush_paragraph()

        story.append(
            Paragraph(
                inline_format(line[2:]),
                styles["ReportTitle"]
            )
        )

        continue

    # Heading 2
    if line.startswith("## "):

        flush_paragraph()

        story.append(
            Paragraph(
                inline_format(line[3:]),
                styles["HeadingOneCustom"]
            )
        )

        continue

    # Heading 3
    if line.startswith("### "):

        flush_paragraph()

        story.append(
            Paragraph(
                inline_format(line[4:]),
                styles["HeadingTwoCustom"]
            )
        )

        continue

    # Heading 4
    if line.startswith("#### "):

        flush_paragraph()

        story.append(
            Paragraph(
                inline_format(line[5:]),
                styles["HeadingThreeCustom"]
            )
        )

        continue

    # Bullet lists
    if line.startswith("- ") or line.startswith("* "):

        flush_paragraph()

        story.append(
            Paragraph(
                "&bull;&nbsp; " + inline_format(line[2:]),
                styles["BodyCustom"]
            )
        )

        continue

    # Ordered lists
    if re.match(r"^\d+\.\s+", line):

        flush_paragraph()

        story.append(
            Paragraph(
                inline_format(line),
                styles["BodyCustom"]
            )
        )

        continue

    # Regular paragraph
    paragraph_buffer.append(line)


# -------------------------------------------------
# 9. FLUSH REMAINING CONTENT
# -------------------------------------------------

flush_paragraph()
flush_table()
flush_code()


# -------------------------------------------------
# 10. PAGE NUMBER
# -------------------------------------------------

def add_page_number(pdf_canvas, document):

    pdf_canvas.saveState()

    page_width, page_height = landscape(A4)

    pdf_canvas.setFont(FONT_NAME, 8)

    pdf_canvas.setFillColor(
        colors.HexColor("#64748B")
    )

    pdf_canvas.drawString(
        12 * mm,
        8 * mm,
        "Zippto Night Owl - Project Report"
    )

    pdf_canvas.drawRightString(
        page_width - 12 * mm,
        8 * mm,
        f"Page {document.page}"
    )

    pdf_canvas.restoreState()


# -------------------------------------------------
# 11. BUILD FINAL PDF
# -------------------------------------------------

doc.build(
    story,
    onFirstPage=add_page_number,
    onLaterPages=add_page_number
)

print("\nPDF generated successfully!")
print("Location:", OUTPUT_FILE)
print("File size:", round(OUTPUT_FILE.stat().st_size / 1024, 2), "KB")
