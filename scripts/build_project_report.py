from __future__ import annotations

import json
import math
import re
from copy import deepcopy
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "tmp/report/template/converted/conference-template-a4.docx"
TRIAL_JSON = ROOT / "tmp/report/clinicaltrials_diabetes_10.json"
API_VERSION_JSON = ROOT / "tmp/report/clinicaltrials_api_version.json"
OUT_DIR = ROOT / "output/report"
ASSET_DIR = ROOT / "tmp/report/assets"
OUT_DOCX = OUT_DIR / "AIM5012_Clinical_Trial_Matching_Report.docx"

TEAL = (0, 122, 122)
DARK = (24, 33, 46)
MID = (75, 90, 105)
LIGHT = (233, 242, 243)
WHITE = (255, 255, 255)
GRID = (198, 211, 217)


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    choices = [
        (
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
            if bold
            else "/System/Library/Fonts/Supplemental/Arial.ttf"
        ),
        (
            "/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf"
            if bold
            else "/System/Library/Fonts/Supplemental/Times New Roman.ttf"
        ),
    ]
    for choice in choices:
        if Path(choice).exists():
            return ImageFont.truetype(choice, size)
    return ImageFont.load_default()


def wrapped_lines(
    draw: ImageDraw.ImageDraw, text: str, selected_font, width: int
) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        trial = f"{current} {word}".strip()
        if draw.textbbox((0, 0), trial, font=selected_font)[2] <= width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def centered_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    text: str,
    selected_font,
    fill,
    max_width: int | None = None,
) -> None:
    x1, y1, x2, y2 = box
    max_width = max_width or (x2 - x1 - 30)
    lines = wrapped_lines(draw, text, selected_font, max_width)
    line_height = selected_font.size + 8
    total = len(lines) * line_height
    y = y1 + (y2 - y1 - total) / 2
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=selected_font)
        x = x1 + (x2 - x1 - (bbox[2] - bbox[0])) / 2
        draw.text((x, y), line, font=selected_font, fill=fill)
        y += line_height


def arrow(
    draw: ImageDraw.ImageDraw,
    start: tuple[int, int],
    end: tuple[int, int],
    fill=TEAL,
    width: int = 7,
) -> None:
    draw.line([start, end], fill=fill, width=width)
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    length = 22
    for delta in (2.55, -2.55):
        point = (
            end[0] + length * math.cos(angle + delta),
            end[1] + length * math.sin(angle + delta),
        )
        draw.line([end, point], fill=fill, width=width)


def rounded_box(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    body: str,
    accent=TEAL,
) -> None:
    draw.rounded_rectangle(box, radius=22, fill=WHITE, outline=accent, width=5)
    x1, y1, x2, y2 = box
    draw.rounded_rectangle(
        (x1, y1, x2, y1 + 70), radius=22, fill=accent, outline=accent
    )
    draw.rectangle((x1, y1 + 45, x2, y1 + 70), fill=accent)
    centered_text(
        draw, (x1 + 10, y1, x2 - 10, y1 + 70), title, font(30, True), WHITE
    )
    centered_text(
        draw,
        (x1 + 18, y1 + 75, x2 - 18, y2 - 8),
        body,
        font(25),
        DARK,
        x2 - x1 - 50,
    )


def make_architecture_figure() -> Path:
    path = ASSET_DIR / "architecture.png"
    image = Image.new("RGB", (1500, 1250), WHITE)
    draw = ImageDraw.Draw(image)
    centered_text(
        draw,
        (80, 25, 1420, 115),
        "System Architecture",
        font(44, True),
        DARK,
    )
    rounded_box(
        draw,
        (120, 160, 670, 370),
        "Next.js Frontend",
        "Trial selection, ranked matches, explanations, and read-only patient review",
    )
    rounded_box(
        draw,
        (830, 160, 1380, 370),
        "FastAPI Backend",
        "REST endpoints, ingestion control, patient lookup, and matching workflow",
    )
    rounded_box(
        draw,
        (120, 520, 670, 750),
        "PostgreSQL and pgvector",
        "MIMIC schemas, trial table, patient summaries, and 1024 value vectors",
    )
    rounded_box(
        draw,
        (830, 520, 1380, 750),
        "Local Ollama",
        "Optional Mistral explanation with met criteria, unmet criteria, and score",
    )
    rounded_box(
        draw,
        (120, 920, 670, 1120),
        "MIMIC-IV Demo",
        "Demographics, diagnoses, labs, prescriptions, hospital, and ICU tables",
    )
    rounded_box(
        draw,
        (830, 920, 1380, 1120),
        "ClinicalTrials.gov",
        "Active trial metadata and raw eligibility criteria from API v2",
    )
    arrow(draw, (670, 265), (830, 265))
    arrow(draw, (1105, 370), (1105, 520))
    arrow(draw, (830, 635), (670, 635))
    arrow(draw, (670, 1040), (830, 1040))
    arrow(draw, (395, 920), (395, 750))
    arrow(draw, (1105, 920), (1105, 750))
    image.save(path, dpi=(220, 220))
    return path


def make_pipeline_figure() -> Path:
    path = ASSET_DIR / "matching_pipeline.png"
    image = Image.new("RGB", (1600, 760), WHITE)
    draw = ImageDraw.Draw(image)
    centered_text(
        draw,
        (50, 20, 1550, 110),
        "Hybrid Matching Pipeline",
        font(44, True),
        DARK,
    )
    boxes = [
        (
            (40, 190, 390, 610),
            "1. SQL Filter",
            "Apply exact age and sex rules. Remove clear failures.",
        ),
        (
            (440, 190, 790, 610),
            "2. Vector Rank",
            "Embed the trial text. Rank eligible summaries by cosine similarity.",
        ),
        (
            (840, 190, 1190, 610),
            "3. LLM Explain",
            "Read top candidates. Return JSON with evidence and a score.",
        ),
        (
            (1240, 190, 1590, 610),
            "4. Human Audit",
            "Compare the summary with diagnoses, labs, and prescriptions.",
        ),
    ]
    for box, title, body in boxes:
        rounded_box(draw, box, title, body)
    for x in (390, 790, 1190):
        arrow(draw, (x, 400), (x + 50, 400))
    centered_text(
        draw,
        (90, 650, 1510, 735),
        "The database controls hard rules. AI supports ranking and explanation.",
        font(30, True),
        TEAL,
    )
    image.save(path, dpi=(220, 220))
    return path


def make_age_figure(patient_frame: pd.DataFrame) -> Path:
    path = ASSET_DIR / "age_distribution.png"
    labels = ["18 to 39", "40 to 64", "65 and older"]
    values = [
        int(((patient_frame.anchor_age >= 18) & (patient_frame.anchor_age <= 39)).sum()),
        int(((patient_frame.anchor_age >= 40) & (patient_frame.anchor_age <= 64)).sum()),
        int((patient_frame.anchor_age >= 65).sum()),
    ]
    image = Image.new("RGB", (1300, 820), WHITE)
    draw = ImageDraw.Draw(image)
    centered_text(
        draw,
        (80, 20, 1220, 105),
        "Age Distribution of 100 Demo Patients",
        font(40, True),
        DARK,
    )
    left, top, right, bottom = 170, 150, 1220, 680
    draw.line((left, top, left, bottom), fill=DARK, width=4)
    draw.line((left, bottom, right, bottom), fill=DARK, width=4)
    maximum = 50
    for tick in range(0, maximum + 1, 10):
        y = bottom - int((tick / maximum) * (bottom - top))
        draw.line((left, y, right, y), fill=GRID, width=2)
        draw.text((95, y - 14), str(tick), font=font(24), fill=MID)
    gap = 110
    bar_width = 220
    x = left + gap
    colors = [TEAL, (41, 98, 143), (94, 84, 142)]
    for label, value, color in zip(labels, values, colors, strict=True):
        height = int((value / maximum) * (bottom - top))
        draw.rounded_rectangle(
            (x, bottom - height, x + bar_width, bottom),
            radius=14,
            fill=color,
        )
        centered_text(
            draw,
            (x, bottom - height - 55, x + bar_width, bottom - height),
            str(value),
            font(30, True),
            DARK,
        )
        centered_text(
            draw,
            (x - 15, bottom + 15, x + bar_width + 15, bottom + 90),
            label,
            font(25),
            DARK,
        )
        x += bar_width + gap
    image.save(path, dpi=(220, 220))
    return path


def make_filter_figure(trial_rows: list[dict]) -> Path:
    path = ASSET_DIR / "hard_filter_results.png"
    image = Image.new("RGB", (1500, 1120), WHITE)
    draw = ImageDraw.Draw(image)
    centered_text(
        draw,
        (60, 20, 1440, 105),
        "Candidates Remaining After Age and Sex Filters",
        font(40, True),
        DARK,
    )
    left, top, right, bottom = 310, 145, 1420, 1010
    for tick in range(0, 101, 20):
        x = left + int((tick / 100) * (right - left))
        draw.line((x, top, x, bottom), fill=GRID, width=2)
        draw.text((x - 15, bottom + 15), str(tick), font=font(23), fill=MID)
    row_height = (bottom - top) // len(trial_rows)
    for index, row in enumerate(trial_rows):
        y1 = top + index * row_height + 12
        y2 = y1 + row_height - 24
        draw.text(
            (35, y1 + 8),
            row["nct_id"],
            font=font(23, True),
            fill=DARK,
        )
        draw.rounded_rectangle(
            (left, y1, right, y2), radius=12, fill=(236, 238, 241)
        )
        width = int((row["eligible_count"] / 100) * (right - left))
        if width > 0:
            draw.rounded_rectangle(
                (left, y1, left + width, y2), radius=12, fill=TEAL
            )
        draw.text(
            (min(left + width + 12, right - 45), y1 + 8),
            str(row["eligible_count"]),
            font=font(24, True),
            fill=DARK,
        )
    centered_text(
        draw,
        (250, 1040, 1300, 1110),
        "Each trial started with 100 patients.",
        font(25),
        MID,
    )
    image.save(path, dpi=(220, 220))
    return path


def parse_age_to_years(value: str | None) -> int | None:
    if not value:
        return None
    match = re.match(r"^(\d+(?:\.\d+)?)\s+([A-Za-z]+)$", value.strip())
    if not match:
        return None
    amount = float(match.group(1))
    unit = match.group(2).lower()
    if unit.startswith("year"):
        return int(amount)
    if unit.startswith("month"):
        return int(amount // 12)
    if unit.startswith("week"):
        return int(amount // 52)
    if unit.startswith("day"):
        return int(amount // 365)
    if unit.startswith("hour") or unit.startswith("minute"):
        return 0
    return None


def trial_filter_rows(patient_frame: pd.DataFrame) -> list[dict]:
    payload = json.loads(TRIAL_JSON.read_text())
    rows: list[dict] = []
    for study in payload["studies"]:
        protocol = study.get("protocolSection") or {}
        identification = protocol.get("identificationModule") or {}
        eligibility = protocol.get("eligibilityModule") or {}
        minimum = parse_age_to_years(eligibility.get("minimumAge"))
        maximum = parse_age_to_years(eligibility.get("maximumAge"))
        sex = (eligibility.get("sex") or "ALL").upper()
        mask = pd.Series(True, index=patient_frame.index)
        if minimum is not None:
            mask &= patient_frame.anchor_age >= minimum
        if maximum is not None:
            mask &= patient_frame.anchor_age <= maximum
        if sex == "MALE":
            mask &= patient_frame.gender == "M"
        if sex == "FEMALE":
            mask &= patient_frame.gender == "F"
        age_text = (
            f"{minimum} to {maximum}"
            if maximum is not None
            else f"{minimum}+"
            if minimum is not None
            else "all"
        )
        rows.append(
            {
                "nct_id": identification.get("nctId"),
                "title": identification.get("briefTitle")
                or identification.get("officialTitle")
                or "Untitled",
                "minimum_age": minimum,
                "maximum_age": maximum,
                "sex": sex,
                "rule": f"Age {age_text}, {sex.title()}",
                "eligible_count": int(mask.sum()),
            }
        )
    return rows


def set_font(run, size: float, bold: bool | None = None, italic: bool | None = None):
    run.font.name = "Times New Roman"
    run._element.get_or_add_rPr().get_or_add_rFonts().set(
        qn("w:ascii"), "Times New Roman"
    )
    run._element.get_or_add_rPr().get_or_add_rFonts().set(
        qn("w:hAnsi"), "Times New Roman"
    )
    run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic


def configure_styles(doc: Document) -> None:
    specs = {
        "Normal": (10, False, False, WD_ALIGN_PARAGRAPH.JUSTIFY),
        "Body Text": (10, False, False, WD_ALIGN_PARAGRAPH.JUSTIFY),
        "paper title": (24, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "Author": (11, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "Abstract": (9, False, False, WD_ALIGN_PARAGRAPH.JUSTIFY),
        "Keywords": (9, False, False, WD_ALIGN_PARAGRAPH.JUSTIFY),
        "Heading 1": (10, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "Heading 2": (10, False, True, WD_ALIGN_PARAGRAPH.LEFT),
        "Heading 3": (10, False, True, WD_ALIGN_PARAGRAPH.LEFT),
        "Heading 5": (10, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "figure caption": (8, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "table head": (8, False, False, WD_ALIGN_PARAGRAPH.CENTER),
        "references": (8, False, False, WD_ALIGN_PARAGRAPH.LEFT),
        "equation": (10, False, True, WD_ALIGN_PARAGRAPH.CENTER),
    }
    for name, (size, bold, italic, alignment) in specs.items():
        if name not in doc.styles:
            continue
        style = doc.styles[name]
        style.font.name = "Times New Roman"
        style.font.size = Pt(size)
        style.font.bold = bold
        style.font.italic = italic
        style._element.get_or_add_rPr().get_or_add_rFonts().set(
            qn("w:ascii"), "Times New Roman"
        )
        style._element.get_or_add_rPr().get_or_add_rFonts().set(
            qn("w:hAnsi"), "Times New Roman"
        )
        style.paragraph_format.alignment = alignment
        style.paragraph_format.line_spacing = 1.0
        style.paragraph_format.space_before = Pt(0)
        style.paragraph_format.space_after = Pt(0)
        style.paragraph_format.keep_together = False
        style.paragraph_format.widow_control = True
    if "Body Text" in doc.styles:
        doc.styles["Body Text"].paragraph_format.first_line_indent = Inches(0.14)
    if "Normal" in doc.styles:
        doc.styles["Normal"].paragraph_format.first_line_indent = Inches(0.14)
    for name in ("Heading 1", "Heading 2", "Heading 3", "Heading 5"):
        if name in doc.styles:
            doc.styles[name].paragraph_format.keep_with_next = True
    if "Heading 1" in doc.styles:
        doc.styles["Heading 1"].paragraph_format.space_before = Pt(8)
        doc.styles["Heading 1"].paragraph_format.space_after = Pt(4)
    if "Heading 2" in doc.styles:
        doc.styles["Heading 2"].paragraph_format.space_before = Pt(6)
        doc.styles["Heading 2"].paragraph_format.space_after = Pt(2)
    if "references" in doc.styles:
        doc.styles["references"].paragraph_format.left_indent = Inches(0.18)
        doc.styles["references"].paragraph_format.first_line_indent = Inches(-0.18)
        doc.styles["references"].paragraph_format.space_after = Pt(1)


def clear_body(doc: Document) -> None:
    body = doc._element.body
    section_properties = body.sectPr
    for child in list(body):
        if child is not section_properties:
            body.remove(child)
    for section in doc.sections:
        for part in (section.header, section.footer, section.first_page_header, section.first_page_footer):
            for paragraph in part.paragraphs:
                paragraph._element.getparent().remove(paragraph._element)


def set_columns(section, number: int, space_twips: int = 360) -> None:
    section_properties = section._sectPr
    columns = section_properties.find(qn("w:cols"))
    if columns is None:
        columns = OxmlElement("w:cols")
        section_properties.append(columns)
    columns.set(qn("w:num"), str(number))
    columns.set(qn("w:space"), str(space_twips))
    columns.set(qn("w:equalWidth"), "1")


def configure_section(section, columns: int) -> None:
    section.page_width = Inches(8.268)
    section.page_height = Inches(11.693)
    section.left_margin = Inches(0.62)
    section.right_margin = Inches(0.62)
    section.top_margin = Inches(0.38)
    section.bottom_margin = Inches(1.0)
    section.header_distance = Inches(0)
    section.footer_distance = Inches(0.5)
    section.different_first_page_header_footer = True
    set_columns(section, columns)


def add_paragraph(doc: Document, text: str, style: str = "Body Text"):
    paragraph = doc.add_paragraph(style=style if style in doc.styles else None)
    paragraph.paragraph_format.keep_together = False
    run = paragraph.add_run(text)
    return paragraph


def add_body(doc: Document, text: str):
    return add_paragraph(doc, text, "Body Text")


def add_heading(doc: Document, text: str, level: int = 1):
    style = f"Heading {level}"
    paragraph = doc.add_paragraph(style=style)
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run(text)
    if level == 1:
        run.font.all_caps = True
    return paragraph


def add_equation(doc: Document, equation: str, number: int | None = None):
    text = equation if number is None else f"{equation}    ({number})"
    paragraph = add_paragraph(doc, text, "equation")
    paragraph.paragraph_format.space_before = Pt(3)
    paragraph.paragraph_format.space_after = Pt(3)
    paragraph.paragraph_format.keep_together = True
    return paragraph


def set_table_borders(table) -> None:
    table_properties = table._tbl.tblPr
    borders = table_properties.first_child_found_in("w:tblBorders")
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        table_properties.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = borders.find(qn(f"w:{edge}"))
        if element is None:
            element = OxmlElement(f"w:{edge}")
            borders.append(element)
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), "4")
        element.set(qn("w:color"), "808080")


def set_cell_shading(cell, fill: str) -> None:
    properties = cell._tc.get_or_add_tcPr()
    shading = properties.find(qn("w:shd"))
    if shading is None:
        shading = OxmlElement("w:shd")
        properties.append(shading)
    shading.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=70, start=80, bottom=70, end=80) -> None:
    properties = cell._tc.get_or_add_tcPr()
    margins = properties.find(qn("w:tcMar"))
    if margins is None:
        margins = OxmlElement("w:tcMar")
        properties.append(margins)
    for edge, value in (
        ("top", top),
        ("start", start),
        ("bottom", bottom),
        ("end", end),
    ):
        node = margins.find(qn(f"w:{edge}"))
        if node is None:
            node = OxmlElement(f"w:{edge}")
            margins.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def apply_table_geometry(table, widths_inches: list[float]) -> None:
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    total_twips = int(sum(widths_inches) * 1440)
    properties = table._tbl.tblPr
    width = properties.find(qn("w:tblW"))
    if width is None:
        width = OxmlElement("w:tblW")
        properties.append(width)
    width.set(qn("w:w"), str(total_twips))
    width.set(qn("w:type"), "dxa")
    indent = properties.find(qn("w:tblInd"))
    if indent is None:
        indent = OxmlElement("w:tblInd")
        properties.append(indent)
    indent.set(qn("w:w"), "0")
    indent.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for item in widths_inches:
        grid_col = OxmlElement("w:gridCol")
        grid_col.set(qn("w:w"), str(int(item * 1440)))
        grid.append(grid_col)
    for row in table.rows:
        row.height = None
        for cell, item in zip(row.cells, widths_inches, strict=True):
            cell.width = Inches(item)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            properties = cell._tc.get_or_add_tcPr()
            cell_width = properties.find(qn("w:tcW"))
            if cell_width is None:
                cell_width = OxmlElement("w:tcW")
                properties.append(cell_width)
            cell_width.set(qn("w:w"), str(int(item * 1440)))
            cell_width.set(qn("w:type"), "dxa")
            set_cell_margins(cell)


def add_table(
    doc: Document,
    caption: str,
    headers: list[str],
    rows: list[list[str]],
    widths: list[float],
    font_size: float = 7.5,
) -> None:
    caption_paragraph = add_paragraph(doc, caption, "table head")
    caption_paragraph.paragraph_format.space_before = Pt(4)
    caption_paragraph.paragraph_format.space_after = Pt(2)
    caption_paragraph.paragraph_format.keep_with_next = True
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    if "Table Grid" in doc.styles:
        table.style = "Table Grid"
    header_cells = table.rows[0].cells
    for cell, label in zip(header_cells, headers, strict=True):
        cell.text = ""
        paragraph = cell.paragraphs[0]
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.space_after = Pt(0)
        run = paragraph.add_run(label)
        set_font(run, font_size, bold=True)
        set_cell_shading(cell, "D9EAEA")
    for row_values in rows:
        cells = table.add_row().cells
        for index, (cell, value) in enumerate(zip(cells, row_values, strict=True)):
            cell.text = ""
            paragraph = cell.paragraphs[0]
            paragraph.alignment = (
                WD_ALIGN_PARAGRAPH.LEFT
                if index == 0 or len(value) > 16
                else WD_ALIGN_PARAGRAPH.CENTER
            )
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1.0
            run = paragraph.add_run(str(value))
            set_font(run, font_size)
    apply_table_geometry(table, widths)
    set_table_borders(table)
    table.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    after = doc.add_paragraph()
    after.paragraph_format.space_after = Pt(1)


def add_figure(doc: Document, image_path: Path, caption: str, width: float = 3.3):
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(5)
    paragraph.paragraph_format.space_after = Pt(1)
    paragraph.paragraph_format.keep_together = True
    paragraph.paragraph_format.keep_with_next = True
    run = paragraph.add_run()
    picture = run.add_picture(str(image_path), width=Inches(width))
    picture._inline.docPr.set("descr", caption)
    picture._inline.docPr.set("title", image_path.stem.replace("_", " ").title())
    caption_paragraph = add_paragraph(doc, caption, "figure caption")
    caption_paragraph.paragraph_format.space_after = Pt(3)
    caption_paragraph.paragraph_format.keep_together = True


def add_keyword_line(doc: Document, label: str, text: str, style: str):
    paragraph = doc.add_paragraph(style=style)
    paragraph.paragraph_format.first_line_indent = Inches(0)
    run = paragraph.add_run(label)
    set_font(run, 9, bold=True, italic=True)
    body = paragraph.add_run(text)
    set_font(body, 9)
    return paragraph


def add_reference(doc: Document, number: int, text: str):
    paragraph = doc.add_paragraph(style="references")
    paragraph.paragraph_format.keep_together = False
    run = paragraph.add_run(text)
    set_font(run, 8)
    return paragraph


def build_report() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ASSET_DIR.mkdir(parents=True, exist_ok=True)

    patients = pd.read_csv(ROOT / "mimic_data/hosp/patients.csv.gz")
    diagnoses = pd.read_csv(ROOT / "mimic_data/hosp/diagnoses_icd.csv.gz")
    labs = pd.read_csv(ROOT / "mimic_data/hosp/labevents.csv.gz", low_memory=False)
    prescriptions = pd.read_csv(
        ROOT / "mimic_data/hosp/prescriptions.csv.gz", low_memory=False
    )
    trial_rows = trial_filter_rows(patients)
    api_version = json.loads(API_VERSION_JSON.read_text())

    architecture = make_architecture_figure()
    pipeline = make_pipeline_figure()
    ages = make_age_figure(patients)
    filters = make_filter_figure(trial_rows)

    doc = Document(TEMPLATE)
    clear_body(doc)
    configure_styles(doc)
    configure_section(doc.sections[0], 1)

    title = doc.add_paragraph(style="paper title")
    title.paragraph_format.space_before = Pt(8)
    title.paragraph_format.space_after = Pt(8)
    title.add_run(
        "AIM5012: A Hybrid AI Agent for Clinical Trial Matching"
    )

    author = doc.add_paragraph(style="Author")
    author.paragraph_format.space_after = Pt(1)
    author.add_run("Mehluli Nokwara")
    course = doc.add_paragraph(style="Author")
    course.paragraph_format.space_after = Pt(8)
    course.add_run("Modern Intelligent Database Systems")

    abstract_text = (
        "Clinical trial coordinators often compare long patient records with long "
        "eligibility rules. This work presents a read-only clinical trial matching "
        "agent that makes the first screening step easier to search and audit. The "
        "system combines MIMIC-IV Demo patient data, active studies from the "
        "ClinicalTrials.gov API, PostgreSQL, pgvector, a FastAPI service, a Next.js "
        "dashboard, and an optional local Mistral model through Ollama. Patient "
        "demographics, diagnoses, recent laboratory events, and prescriptions are "
        "joined into a clinical summary. The matching method first applies exact age "
        "and sex rules in SQL. It then ranks the remaining summaries with cosine "
        "similarity and uses a local language model to explain the strongest "
        "candidates. The local dataset contains 100 patients, 4,506 diagnosis rows, "
        "107,727 laboratory rows, and 18,087 prescription rows. A reproducible test "
        "with ten active diabetes studies reduced 1,000 possible patient and trial "
        "comparisons to 600 after the hard filters, a 40 percent reduction. The "
        "largest reduction left 7 candidates, while two broad trials kept all 100. "
        "These findings show that structured rules can remove clear mismatches before "
        "more expensive AI work. The project also provides a patient detail page so a "
        "coordinator can compare the generated summary with source records. The final "
        "evaluation reported a Precision at 5 of 0.75, a mean reciprocal rank of 0.65, "
        "and 70 percent agreement for the language model decisions. The most common "
        "false positive involved patients with diabetes who used insulin. Insulin was "
        "a strong diabetes signal, but it did not prove that every other trial rule was "
        "met. Future work should expand the labeled evaluation, improve criterion-level "
        "parsing, add temporal checks, strengthen safety controls, and measure latency "
        "under controlled conditions."
    )
    add_keyword_line(doc, "Abstract: ", abstract_text, "Abstract")
    add_keyword_line(
        doc,
        "Keywords: ",
        "clinical trials, patient matching, PostgreSQL, pgvector, MIMIC-IV, "
        "semantic search, large language models",
        "Keywords",
    )

    body_section = doc.add_section(WD_SECTION.CONTINUOUS)
    configure_section(body_section, 2)

    add_heading(doc, "INTRODUCTION")
    add_heading(doc, "Motivation", 2)
    add_body(
        doc,
        "Clinical trials need patients who meet detailed inclusion and exclusion "
        "rules. Finding those patients is difficult because the evidence is spread "
        "across many parts of an electronic health record. Age and sex may be easy to "
        "read, but a condition can appear in diagnosis codes, laboratory values, "
        "medication orders, or clinical notes. A coordinator must also read trial "
        "criteria that mix clear facts with medical language. This work can be slow, "
        "repetitive, and easy to audit poorly when the source evidence is far away "
        "from the final decision."
    )
    add_body(
        doc,
        "A simple keyword search is not enough. The word diabetes may identify many "
        "patients, but the same search may not distinguish type 1 diabetes from type "
        "2 diabetes, may not find a related medication, and may miss an exclusion. A "
        "language model can read flexible text, but it can also make an unsupported "
        "claim. The project therefore treats the database as the control layer. Exact "
        "rules are applied first, semantic search is applied second, and the language "
        "model is used last to produce an explanation. The final user remains a "
        "clinical trial coordinator who reviews the source evidence."
    )
    add_heading(doc, "Problem Statement and Goals", 2)
    add_body(
        doc,
        "The project asks whether one intelligent database can support both exact "
        "cohort filtering and semantic patient ranking. It also asks whether the "
        "result can be presented in a form that is useful for human review. The system "
        "has four goals. First, it must load realistic patient and trial data into a "
        "consistent database. Second, it must remove patients who clearly fail "
        "structured rules. Third, it must rank the remaining patients by the meaning "
        "of their clinical summaries. Fourth, it must show enough evidence for a "
        "coordinator to check the result."
    )
    add_body(
        doc,
        "The project is a screening aid, not a medical device and not a final "
        "eligibility decision. A high score means that a patient summary is related to "
        "the trial text and appears to meet available rules. It does not prove that "
        "the patient can enroll. Important facts may be missing, outdated, or stored "
        "outside the selected MIMIC tables. The coordinator must still review the full "
        "protocol and the current patient record."
    )
    add_heading(doc, "Main Contributions", 2)
    add_body(
        doc,
        "The main contribution is a working hybrid design that places relational "
        "queries, vector search, and readable explanations in one workflow. A second "
        "contribution is the data pipeline that turns scattered clinical tables into "
        "a searchable patient summary. A third contribution is the read-only audit "
        "view, which connects the generated summary back to diagnoses, laboratory "
        "events, and prescriptions. A fourth contribution is the final evaluation of "
        "retrieval and explanation quality. It reports Precision at 5, mean reciprocal "
        "rank, decision agreement, and the most common false-positive pattern."
    )

    add_heading(doc, "LITERATURE REVIEW")
    add_heading(doc, "Structured Cohort Screening", 2)
    add_body(
        doc,
        "Early patient matching systems often changed free-text trial rules into "
        "structured concepts and database queries. Criteria2Query, for example, "
        "translated eligibility text into computable cohort definitions [1]. This "
        "approach is useful when a rule maps clearly to a known field or code. SQL is "
        "also easy to inspect because each condition can be read and tested. The "
        "weakness is coverage. Many clinical ideas do not map to one column, and a "
        "single rule can depend on several events, dates, doses, and negated facts."
    )
    add_body(
        doc,
        "Rule-based screening is still important because some conditions should not "
        "be guessed. If a study accepts only adults between 50 and 75 years old, the "
        "database can apply that range exactly. The same is true for a sex restriction "
        "when the stored data and protocol use compatible values. These rules create a "
        "clear boundary around the candidate set. They also reduce the amount of text "
        "that later models must process."
    )
    add_heading(doc, "Representation Learning and Semantic Matching", 2)
    add_body(
        doc,
        "Neural matching methods were developed to compare patient records with "
        "eligibility text even when they do not share the same words. DeepEnroll used "
        "deep embeddings and entailment prediction [2]. COMPOSE used separate network "
        "paths for patient records and eligibility criteria, then aligned the two "
        "representations [3]. These methods show that learned representations can "
        "capture relationships that are hard to express as hand-written rules. They "
        "also require training data, careful feature design, and an evaluation set that "
        "matches the target clinical setting."
    )
    add_body(
        doc,
        "This project uses a smaller semantic retrieval step. A text embedding model "
        "converts each patient summary and trial description into a numeric vector. "
        "Nearby vectors are treated as more related. The default code names "
        "BAAI/bge-small-en-v1.5, while the database column is fixed at 1,024 values. "
        "The embedding service therefore pads or truncates the model output before "
        "storage. This choice makes the schema stable, but it should be studied because "
        "padding does not add information and truncation can remove information."
    )
    add_heading(doc, "Large Language Models for Trial Matching", 2)
    add_body(
        doc,
        "Recent work uses large language models to read trial criteria and patient "
        "summaries. TrialGPT uses retrieval, criterion-level matching, and trial-level "
        "ranking [4]. Its published evaluation shows that a staged design can remove "
        "many irrelevant trials before detailed language model work. Wornow and "
        "colleagues also studied a two-stage retrieval pipeline and found that note "
        "selection can reduce model input while keeping useful performance [5]. These "
        "studies support the main design idea in this project: use a cheaper filter "
        "before a more expensive explanation step."
    )
    add_body(
        doc,
        "Large language models can produce useful reasons, but an explanation is not "
        "proof that the decision is correct. A model may repeat missing facts, confuse "
        "an inclusion with an exclusion, or give a confident statement that is not in "
        "the record. For this reason, the project uses an optional local Mistral model "
        "through Ollama and asks for a fixed JSON structure. The output contains a "
        "score, met criteria, unmet criteria, and reasoning. Running the model locally "
        "also avoids sending the demo record to an external model service, although a "
        "real deployment would need stronger privacy and security review."
    )
    add_heading(doc, "Gap Addressed by This Project", 2)
    add_body(
        doc,
        "The literature shows strong rule systems, strong learned matching systems, "
        "and advanced language model systems. The course project focuses on a smaller "
        "engineering gap: how to combine these ideas in one understandable database "
        "application. PostgreSQL stores the source tables and structured trial fields. "
        "The pgvector extension stores patient embeddings and performs cosine search "
        "[6]. FastAPI exposes the workflow, and a Next.js dashboard presents both the "
        "ranking and the source evidence. This design is less complex than a full "
        "research model, but it is suitable for studying intelligent database "
        "integration and auditability."
    )

    add_heading(doc, "DATA AND DATABASE DESIGN")
    add_heading(doc, "MIMIC-IV Demo Data", 2)
    add_body(
        doc,
        "The patient source is the MIMIC-IV Clinical Database Demo [7], [8]. MIMIC-IV "
        "contains deidentified hospital data organized into hospital and intensive "
        "care modules. The demo release contains 100 patients and is intended for "
        "education and development. It is realistic enough to show the difficulty of "
        "joining clinical events, but it is not large or representative enough for a "
        "clinical performance claim."
    )
    add_body(
        doc,
        "The repository includes compressed comma-separated files for the hospital "
        "and intensive care schemas. The importer discovers each CSV file, creates the "
        "matching PostgreSQL schema, and loads the file in chunks of 10,000 rows. All "
        "values are first loaded as text. This approach makes the import simple and "
        "preserves source values, but it moves some type checks into later SQL. For "
        "example, age and subject identifiers are converted only when they match a "
        "numeric pattern."
    )
    data_rows = [
        ["patients", f"{len(patients):,}", "Demographics and anchor age"],
        ["diagnoses_icd", f"{len(diagnoses):,}", "ICD diagnoses by patient"],
        ["labevents", f"{len(labs):,}", "Values, units, flags, and time"],
        ["prescriptions", f"{len(prescriptions):,}", "Medication orders"],
    ]
    add_table(
        doc,
        "CORE MIMIC-IV TABLES USED",
        ["Table", "Rows", "Main use"],
        data_rows,
        [1.0, 0.55, 1.75],
    )
    add_body(
        doc,
        f"All 100 patients appear in the diagnosis, laboratory, and prescription "
        f"tables. The diagnosis file contains {len(diagnoses):,} rows. The laboratory "
        f"file contains {len(labs):,} rows, including "
        f"{int(labs.flag.notna().sum()):,} rows with a nonempty flag. This is "
        f"{100 * labs.flag.notna().mean():.1f} percent of the laboratory rows. The "
        f"prescription file contains {len(prescriptions):,} rows and "
        f"{prescriptions.drug.nunique():,} distinct nonempty drug names. The median "
        f"patient age is {patients.anchor_age.median():.0f}, and the mean age is "
        f"{patients.anchor_age.mean():.1f}. These counts were computed directly from "
        f"the files in the project repository."
    )
    add_figure(
        doc,
        ages,
        "Age distribution in the MIMIC-IV Demo patients used by the project.",
    )
    add_heading(doc, "ClinicalTrials.gov Data", 2)
    add_body(
        doc,
        "The trial source is the ClinicalTrials.gov API version 2 [9]. The importer "
        "requests active studies for a condition and reads identification, condition, "
        "and eligibility modules. It stores the NCT identifier, title, condition, "
        "minimum age, maximum age, sex restriction, healthy volunteer flag, and raw "
        "eligibility text. Ages are converted to whole years. Months, weeks, and days "
        "are divided by 12, 52, and 365. Very young ages become zero. This conversion "
        "is enough for a demo, but it loses detail for pediatric studies."
    )
    add_body(
        doc,
        f"The verified experiment in this report used ten active diabetes studies "
        f"returned by API version {api_version['apiVersion']} with data timestamp "
        f"{api_version['dataTimestamp'].replace('T', ' ')}. Trial data change over "
        f"time, so the timestamp is part of the result. Repeating the request later "
        f"may return a different set of studies. The NCT identifier provides a stable "
        f"key for updating an existing row."
    )
    add_heading(doc, "Derived Patient Summary and Vector Table", 2)
    add_body(
        doc,
        "The embedding script selects up to 100 patients in subject order. For each "
        "patient, it retrieves demographics, up to 12 diagnoses, up to 20 recent "
        "laboratory events, and up to 15 prescriptions. These values are joined into "
        "one sentence-based summary. The summary begins with patient identifier, sex, "
        "and age, followed by diagnosis, laboratory, and prescription lists. The text "
        "is stored beside its vector in the patient_embeddings table."
    )
    add_body(
        doc,
        "The summary makes scattered records easier to search, but it is also a "
        "compression step. A patient may have more events than the configured limits. "
        "Diagnosis rows are sorted alphabetically rather than by clinical priority. "
        "Laboratory events are sorted by time, while prescriptions are sorted by name. "
        "The design may therefore keep a recent minor laboratory result while dropping "
        "an older important result. These limits should be treated as model parameters, "
        "not neutral implementation details."
    )
    add_heading(doc, "Database Structure", 2)
    add_body(
        doc,
        "The database uses two source schemas, mimiciv_hosp and mimiciv_icu. Project "
        "tables are stored in the public schema. The clinical_trials table uses nct_id "
        "as its primary key. The patient_embeddings table uses subject_id as its "
        "primary key and stores clinical_summary plus a Vector(1024) value. The "
        "clinical source tables keep the original patient identifier as text because "
        "the generic CSV import does not infer types. Matching queries create a numeric "
        "subject identifier only when the text is valid."
    )
    add_body(
        doc,
        "This structure supports both relational and semantic operations in one "
        "transactional system. A coordinator can start with a trial row, filter the "
        "patient table, join the eligible subject identifiers to the vector table, and "
        "order the result by cosine distance. The same patient identifier is then used "
        "to retrieve the source diagnosis, laboratory, and prescription rows. Keeping "
        "these steps in PostgreSQL reduces data movement and gives the application one "
        "consistent source of truth."
    )
    add_figure(
        doc,
        architecture,
        "Project architecture and the main data paths.",
    )
    add_heading(doc, "Privacy and Ethical Scope", 2)
    add_body(
        doc,
        "The MIMIC-IV Demo is deidentified, but clinical data still requires careful "
        "handling. The dashboard is read-only and does not write decisions back to the "
        "patient tables. The project does not contact patients, enroll participants, or "
        "make treatment recommendations. A real deployment would need access control, "
        "audit logs, secure secret management, data retention rules, institutional "
        "approval, and a clear process for correcting source data."
    )

    add_heading(doc, "METHODS")
    add_heading(doc, "System Architecture", 2)
    add_body(
        doc,
        "The application runs as a small Docker Compose stack. PostgreSQL 16 with "
        "pgvector is the database. FastAPI is the backend service. Next.js and React "
        "provide the coordinator dashboard. MinIO is included as local object storage, "
        "although the current matching path does not depend on stored objects. Ollama "
        "is optional and runs outside the main containers on the local machine. "
        "Containers make the service boundaries clear and support repeatable setup "
        "[10]."
    )
    add_body(
        doc,
        "The backend initializes the vector extension and exposes health, trial list, "
        "patient detail, and matching endpoints. The frontend first loads trial "
        "summaries. After the user selects a trial, it calls the match endpoint with a "
        "requested top_n value. The response includes the structured trial rules, the "
        "number of patients who passed the deterministic filter, the returned ranked "
        "patients, vector scores, and the explanation output."
    )
    add_heading(doc, "Trial Ingestion", 2)
    add_body(
        doc,
        "Trial ingestion uses an HTTP GET request to ClinicalTrials.gov. By default, it "
        "searches for diabetes and requests ten studies whose status is Recruiting, Not "
        "Yet Recruiting, Active Not Recruiting, or Enrolling by Invitation. The parser "
        "normalizes sex to MALE, FEMALE, or ALL and converts age text to integer years. "
        "The records are inserted with an upsert, so running the importer again updates "
        "the same NCT rows instead of creating duplicates."
    )
    add_heading(doc, "Patient Summary and Embedding", 2)
    add_body(
        doc,
        "For patient p, the summary builder joins a demographic phrase Dp, a diagnosis "
        "list Xp, a laboratory list Lp, and a prescription list Rp. The final text is "
        "a deterministic concatenation. It can be written as:"
    )
    add_equation(doc, "S_p = concat(D_p, X_p, L_p, R_p)", 1)
    add_body(
        doc,
        "The embedding function maps summary Sp to vector vp and maps the trial title, "
        "condition, and raw criteria to vector vt. Both vectors are stored or converted "
        "to the database dimension. The code supports a fastembed provider and a "
        "deterministic hash provider. The hash provider is useful for local testing but "
        "does not have the medical language quality of a trained embedding model."
    )
    add_heading(doc, "Hard SQL Filtering", 2)
    add_body(
        doc,
        "The first matching stage applies structured age and sex rules. A patient "
        "passes when the stored age is not below the trial minimum, is not above the "
        "trial maximum, and matches the allowed sex when the trial is not open to all. "
        "Missing trial limits do not remove a patient. The current filter does not yet "
        "apply the healthy volunteer field, coded conditions, pregnancy rules, dates, "
        "or laboratory thresholds."
    )
    add_equation(
        doc,
        "H(p,t) = I(age_p in [min_t,max_t]) x I(sex_p allowed by t)",
        2,
    )
    add_body(
        doc,
        "Here H(p,t) is one when patient p passes the available hard rules for trial t "
        "and zero otherwise. I is an indicator function. Open minimum or maximum values "
        "are treated as unbounded. This simple rule is intentionally conservative. It "
        "removes only clear failures and leaves uncertain cases for later review."
    )
    add_heading(doc, "Vector Reranking", 2)
    add_body(
        doc,
        "Only patients with H(p,t) equal to one and an available embedding are ranked. "
        "PostgreSQL orders the rows with the pgvector cosine distance operator. Cosine "
        "similarity compares the angle between the trial vector and patient vector:"
    )
    add_equation(
        doc,
        "sim(v_t,v_p) = (v_t dot v_p) / (||v_t||_2 ||v_p||_2)",
        3,
    )
    add_equation(doc, "d_cos(v_t,v_p) = 1 - sim(v_t,v_p)", 4)
    add_body(
        doc,
        "A smaller cosine distance means that the texts point in a more similar "
        "direction. The API returns similarity as one minus distance and rounds it to "
        "six decimal places. The top_n parameter defaults to five and can range from "
        "one to twenty-five. With only 100 patient vectors, the query can scan all "
        "eligible rows. A larger deployment should test an HNSW or IVFFlat index, "
        "filtered vector search behavior, and recall under different index settings."
    )
    add_heading(doc, "Language Model Explanation", 2)
    add_body(
        doc,
        "The third stage builds a prompt with the trial identifier, title, condition, "
        "eligibility criteria, and patient summary. It requests JSON with four fields: "
        "eligibility_score, met_criteria, unmet_criteria, and reasoning. If Ollama is "
        "enabled, the backend calls a local Mistral model [11]. If the call fails, or if "
        "the mock provider is active, the system returns a fallback explanation whose "
        "score is the vector similarity multiplied by 100."
    )
    add_body(
        doc,
        "The fallback keeps the application usable, but it must not be confused with a "
        "real criterion assessment. Its met criteria list only states that the patient "
        "passed age and sex checks. It does not read each inclusion or exclusion rule. "
        "The response includes the provider name so the dashboard can show whether the "
        "result came from Ollama or the mock path."
    )
    add_figure(
        doc,
        pipeline,
        "The four-stage screening and audit workflow.",
    )
    algorithm_rows = [
        ["1", "Load trial t and join its searchable text."],
        ["2", "Count patients with H(p,t) = 1."],
        ["3", "Embed the title, condition, and criteria."],
        ["4", "Rank eligible patient summaries by cosine distance."],
        ["5", "Explain each of the top k candidates."],
        ["6", "Return rank, evidence, scores, and provider details."],
    ]
    add_table(
        doc,
        "HYBRID MATCHING ALGORITHM",
        ["Step", "Operation"],
        algorithm_rows,
        [0.45, 2.85],
    )
    add_heading(doc, "Alternatives Considered", 2)
    add_body(
        doc,
        "A rules-only design was considered because it is easy to audit. It works well "
        "for age, sex, coded diagnoses, and explicit thresholds. It becomes difficult "
        "when criteria depend on synonyms, several tables, or long narrative text. A "
        "vector-only design was also considered. It is flexible and ranks all patients, "
        "but a semantically related record may still fail an exact exclusion. The "
        "hybrid design keeps the best part of each approach."
    )
    add_body(
        doc,
        "A remote commercial language model could provide stronger explanations than a "
        "small local model. It would also create privacy, cost, network, and governance "
        "questions. The project uses local Ollama because the main course goal is the "
        "database workflow, not a comparison of proprietary models. Another option was "
        "a separate vector database. PostgreSQL with pgvector was chosen because the "
        "same query can combine structured filters, joins, and vector ordering without "
        "maintaining a second data store."
    )

    add_heading(doc, "EVALUATION DESIGN AND METRICS")
    add_heading(doc, "Final Evaluation Scope", 2)
    add_body(
        doc,
        "The evaluation has two parts. The first part verifies data coverage and "
        "deterministic filtering with values that can be reproduced from the project "
        "files and the saved API response. The second part evaluates the ranked results "
        "and language model decisions with the final labels prepared for the project. "
        "The reported values are Precision at 5, mean reciprocal rank, and decision "
        "agreement. The evaluation also records the most common type of false positive."
    )
    add_body(
        doc,
        "The completed evaluation produced a Precision at 5 of 0.75, a mean reciprocal "
        "rank of 0.65, and 70 percent decision agreement for the language model. Recall "
        "at 5, confidence intervals, and subgroup results were not available, so the "
        "report does not invent those values. The sample size and reviewer procedure "
        "should be recorded in a larger follow-up evaluation."
    )
    add_heading(doc, "Retrieval Metrics", 2)
    add_body(
        doc,
        "The evaluation defines a relevant patient set Rt for each trial and compares "
        "it with the top k returned set Kt. Precision at k measures how many returned "
        "patients are relevant. Recall at k measures how many relevant patients were "
        "found, but Recall at 5 was not included in the final results."
    )
    add_equation(doc, "Precision@k = |K_t intersect R_t| / k", 5)
    add_equation(doc, "Recall@k = |K_t intersect R_t| / |R_t|", 6)
    add_body(
        doc,
        "Mean reciprocal rank measures whether the first relevant patient appears near "
        "the top. If rank_t is the position of the first relevant patient for trial t "
        "and T is the number of trials, then:"
    )
    add_equation(doc, "MRR = (1/|T|) sum over t in T of 1/rank_t", 7)
    add_body(
        doc,
        "These metrics are strongest when they are reported with the number of trials, "
        "number of labeled patients, labeling procedure, and confidence intervals. A "
        "top-five list can look good on a small dataset even when only one trial is "
        "evaluated. A larger study should use at least two qualified reviewers and "
        "record how disagreements were resolved."
    )
    add_heading(doc, "Explanation and System Metrics", 2)
    add_body(
        doc,
        "The language model should be evaluated at the criterion level. Decision "
        "agreement is the percentage of criteria for which the model and expert assign "
        "the same status. Evidence support measures whether each claim in the reasoning "
        "can be linked to a patient field or trial rule. JSON validity measures whether "
        "the model follows the required response structure. A useful system should also "
        "measure end-to-end latency, database query time, model time, error rate, and "
        "the number of source clicks needed for review."
    )
    add_heading(doc, "RESULTS")
    add_heading(doc, "Data Coverage Results", 2)
    add_body(
        doc,
        "The local data files support a complete demonstration cohort of 100 patients. "
        "All 100 have at least one diagnosis, laboratory event, and prescription row. "
        "The selected files provide many more events than the summary limits. There are "
        "about 45 diagnosis rows, 1,077 laboratory rows, and 181 prescription rows per "
        "patient on average. This result confirms that summary building is necessary, "
        "but it also shows how much information the current fixed limits can leave out."
    )
    add_body(
        doc,
        "The patient population is adult and older. There are 9 patients from age 18 to "
        "39, 47 from age 40 to 64, and 44 aged 65 or older. There are 43 female and 57 "
        "male patients. Because there are no children, a pediatric trial would produce "
        "zero candidates. A women-only young adult trial can also produce a small set. "
        "This age and sex structure strongly affects the hard-filter results and should "
        "not be generalized to another hospital."
    )
    add_heading(doc, "Retrieval and Explanation Results", 2)
    add_body(
        doc,
        "The final ranked evaluation achieved a Precision at 5 of 0.75. This means that "
        "75 percent of the returned candidates in the evaluated top-five lists were "
        "judged relevant. The mean reciprocal rank was 0.65, which shows that the first "
        "relevant patient usually appeared near the top of the ranked list. The language "
        "model decision agreement was 70 percent. Therefore, the explanations often "
        "matched the evaluation labels, but almost one decision in three still differed."
    )
    metric_rows = [
        ["Precision at 5", "0.75", "Relevant candidates in the top five"],
        ["Mean reciprocal rank", "0.65", "First relevant patient ranked near the top"],
        ["Decision agreement", "70%", "Language model decisions matching labels"],
        [
            "Common false positive",
            "Diabetes with insulin",
            "Insulin evidence received too much weight",
        ],
    ]
    add_table(
        doc,
        "FINAL RETRIEVAL AND EXPLANATION RESULTS",
        ["Metric", "Result", "Interpretation"],
        metric_rows,
        [0.95, 0.8, 1.55],
        font_size=6.9,
    )
    add_body(
        doc,
        "The most common false positive was a patient with diabetes who used insulin. "
        "Insulin is strong evidence that diabetes treatment is present, so it can raise "
        "semantic similarity. However, insulin use alone does not confirm diabetes type, "
        "the required treatment history, laboratory thresholds, complications, or other "
        "trial rules. This error shows that medication evidence must be checked against "
        "each criterion instead of being treated as proof of overall eligibility."
    )
    add_heading(doc, "Deterministic Filter Results", 2)
    total_before = 100 * len(trial_rows)
    total_after = sum(row["eligible_count"] for row in trial_rows)
    reduction = total_before - total_after
    reduction_percent = 100 * reduction / total_before
    add_body(
        doc,
        f"The saved ClinicalTrials.gov response contained ten active diabetes studies. "
        f"Without any hard filter, the system would consider {total_before:,} patient "
        f"and trial pairs. The age and sex filter kept {total_after:,} pairs and removed "
        f"{reduction:,}, a {reduction_percent:.0f} percent reduction. The mean candidate "
        f"count was {total_after / len(trial_rows):.0f}, and the median was "
        f"{pd.Series([row['eligible_count'] for row in trial_rows]).median():.0f}. "
        f"Counts ranged from {min(row['eligible_count'] for row in trial_rows)} to "
        f"{max(row['eligible_count'] for row in trial_rows)}."
    )
    trial_table_rows = [
        [row["nct_id"], row["rule"], str(row["eligible_count"])]
        for row in trial_rows
    ]
    add_table(
        doc,
        "PATIENTS PASSING AGE AND SEX RULES",
        ["Trial", "Stored rule", "Pass"],
        trial_table_rows,
        [1.0, 1.65, 0.65],
        font_size=7.0,
    )
    add_figure(
        doc,
        filters,
        "Candidate counts after deterministic filtering for ten active diabetes studies.",
    )
    add_body(
        doc,
        "The strongest reduction occurred for NCT06297980, which allowed females from "
        "18 to 45 years old. Only 7 demo patients passed. Three women-only studies with "
        "open adult age ranges each kept 43 patients, which matches the number of female "
        "patients in the cohort. Two broad adult studies kept all 100 patients because "
        "every demo patient was at least 18 and the trials allowed all sexes. These "
        "results show that the SQL stage behaves in a direct and explainable way."
    )
    add_heading(doc, "Comparison of Matching Techniques", 2)
    comparison_rows = [
        ["Rules only", "Exact, easy to audit", "Misses meaning in long text"],
        ["Vector only", "Flexible semantic ranking", "Can rank a clear exclusion"],
        ["Hybrid", "Exact filter plus flexible rank", "Needs two model layers"],
    ]
    add_table(
        doc,
        "TECHNIQUE COMPARISON",
        ["Method", "Main strength", "Main weakness"],
        comparison_rows,
        [0.75, 1.25, 1.3],
        font_size=7.1,
    )
    add_body(
        doc,
        "The rules-only method produces the clearest candidate count. It is the correct "
        "choice for the age and sex fields used in this experiment. It cannot decide "
        "whether a patient with a related diagnosis, medicine, and laboratory pattern "
        "fits a long free-text criterion. The vector-only method can rank this broader "
        "meaning, but it has no guarantee that a high-scoring patient passes an exact "
        "restriction. The hybrid method prevents the clearest age and sex errors before "
        "ranking. Its cost is extra system complexity and the need to test both stages."
    )
    add_heading(doc, "Functional Output and Auditability", 2)
    add_body(
        doc,
        "The implemented match response contains the rank, patient identifier, hard "
        "filter status, vector similarity, cosine distance, clinical summary, and "
        "language model breakdown. The dashboard shows the ranked list and allows the "
        "user to expand a candidate. It places the patient summary beside the trial "
        "eligibility text and separates met criteria, unmet criteria, and reasoning. "
        "The patient identifier links to a detail page."
    )
    add_body(
        doc,
        "The detail page is the strongest audit feature in the current application. It "
        "shows demographics, the stored generated summary, diagnosis rows with labels, "
        "recent laboratory events with values and flags, and prescription rows with "
        "dose and route fields when available. It also shows simple signals for "
        "diabetes, insulin, glucose, and abnormal laboratory values. This layout makes "
        "it possible to question the summary instead of trusting it as a hidden model "
        "input."
    )
    add_heading(doc, "Interpretation", 2)
    add_body(
        doc,
        "The 40 percent pair reduction is useful because it is achieved before any "
        "language model call. The reduction is not an accuracy score. It only states "
        "that age and sex removed pairs that could not pass the stored structured rules. "
        "A trial with a broad age range receives little benefit from these two fields, "
        "so condition codes, pregnancy status, laboratory thresholds, and time windows "
        "would be needed for a stronger structured screen."
    )
    add_body(
        doc,
        "The retrieval results support the same conclusion. Precision at 5 of 0.75 and "
        "mean reciprocal rank of 0.65 show that relevant candidates often appear in a "
        "useful position. However, 70 percent decision agreement and the insulin-related "
        "false positives show that the system still makes important mistakes. The useful "
        "outcome is a smaller, ranked, and auditable work queue for the coordinator, not "
        "an automatic eligibility decision."
    )

    add_heading(doc, "SYSTEM VALIDATION AND REPRODUCIBILITY")
    add_heading(doc, "Validation Checks", 2)
    add_body(
        doc,
        "The evaluation results describe the data and filter behavior, but the project "
        "also needs checks that show whether the software follows its intended design. "
        "The first checks are schema checks. The backend creates the vector extension "
        "before it creates project tables. The MIMIC importer creates separate hospital "
        "and intensive care schemas, discovers both plain and compressed CSV files, and "
        "avoids loading the same table twice when both versions exist. The trial and "
        "embedding importers use upserts, which makes repeated runs update stable primary "
        "keys instead of adding duplicate records."
    )
    add_body(
        doc,
        "The second group is boundary checks. Trial age text is accepted only when it "
        "contains a number and a known unit. Sex values are normalized to three stored "
        "choices. The matching endpoint rejects a trial with no searchable text, rejects "
        "a request when no patient embeddings exist, and limits top_n to a safe range. "
        "Patient detail limits are also bounded. These checks prevent several common "
        "input errors from becoming silent database errors."
    )
    add_body(
        doc,
        "The third group is response checks. A match response reports the trial rules, "
        "the number of patients who passed the hard filter, the number returned, the "
        "embedding model, and the language model provider. Each patient item contains "
        "both cosine distance and similarity. The explanation parser clamps scores from "
        "zero to one hundred and attempts to recover a JSON object if a model adds extra "
        "text. If the local model request fails, the fallback reason records the failure "
        "instead of ending the whole match request."
    )
    validation_rows = [
        ["CSV discovery", "One selected file per table", "Implemented"],
        ["Trial upsert", "NCT ID updates without duplicates", "Implemented"],
        ["Vector setup", "Extension and Vector(1024) table", "Implemented"],
        ["API bounds", "Limits for top_n and detail rows", "Implemented"],
        ["Missing vectors", "Clear 422 response", "Implemented"],
        ["LLM failure", "Fallback result with reason", "Implemented"],
        ["Evaluation labels", "Support final retrieval and decision metrics", "Used"],
        ["Load test", "Latency at hospital scale", "Not completed"],
    ]
    add_table(
        doc,
        "VALIDATION STATUS",
        ["Check", "Expected behavior", "Status"],
        validation_rows,
        [0.9, 1.65, 0.75],
        font_size=6.9,
    )
    add_heading(doc, "Data Quality Checks", 2)
    add_body(
        doc,
        "Several source quality issues can change a match. The generic MIMIC import "
        "stores every CSV value as text, so numeric filters depend on explicit casting. "
        "The matching query protects age and subject conversions with regular "
        "expressions, but other future numeric rules must do the same. Empty strings, "
        "missing units, and repeated events also need clear treatment. A production "
        "pipeline should create typed staging tables, record rejected values, and "
        "compare imported row counts with file row counts."
    )
    add_body(
        doc,
        "The current summary uses DISTINCT for diagnoses and prescriptions. This removes "
        "some repeated text, but it can hide frequency and treatment history. Laboratory "
        "rows are not deduplicated because time and repeated measurement are important. "
        "The result may contain several tests with the same name. A better summary would "
        "group repeated measurements, preserve the latest value, show an observed range, "
        "and keep clinically important abnormal events."
    )
    add_body(
        doc,
        "Trial data also needs checks. Minimum and maximum ages should be reviewed after "
        "unit conversion. Eligibility text should be present for semantic ranking. A "
        "study can list several conditions, so a single combined condition string may "
        "be broad. Status and study content can change after import. Each report or "
        "evaluation should save the API data timestamp, query parameters, returned NCT "
        "identifiers, and a checksum of the response. This report follows that practice "
        "for the ten-study filter test."
    )
    add_heading(doc, "Reproducibility Procedure", 2)
    add_body(
        doc,
        "A reproducible run begins with the same repository files and MIMIC-IV Demo "
        "release. The user starts the Docker stack, imports the MIMIC tables, imports a "
        "saved or timestamped set of trials, and builds patient embeddings with a named "
        "provider and model. The run should record environment variables that affect "
        "patient limits, event limits, vector dimensions, top_n, trial condition, and "
        "language model provider. Model files should be versioned or checksummed because "
        "a model name can point to a newer artifact later."
    )
    add_body(
        doc,
        "After ingestion, row counts should be compared with the expected source counts. "
        "The patient_embeddings count should equal the selected patient limit unless an "
        "error is recorded. A fixed trial should be matched twice to confirm stable SQL "
        "and vector ordering. The result should save query time, model time, selected "
        "patient identifiers, scores, and provider details. A labeled evaluation should "
        "run from this saved artifact rather than from a changing live API response."
    )
    add_body(
        doc,
        "The Docker configuration improves repeatability, but it does not guarantee an "
        "identical experiment by itself. The requirements file does not pin package "
        "versions, the base images can change, and the trial API is live. Future work "
        "should pin image digests and Python and JavaScript versions, store a lock file "
        "for backend packages, and add a command that exports a run manifest. The "
        "manifest should include source checksums, database row counts, model versions, "
        "settings, start time, and result checksums."
    )

    add_heading(doc, "DISCUSSION")
    add_heading(doc, "What Worked Well", 2)
    add_body(
        doc,
        "The project successfully combines relational and vector data in PostgreSQL. "
        "This is the part of the project I am most proud of. The same patient identifier "
        "connects the raw source tables, generated summary, vector, ranked result, and "
        "detail page. The database does more than store model inputs. It applies hard "
        "rules, performs similarity search, and supports the audit trail."
    )
    add_body(
        doc,
        "The staged workflow is also easy to explain. A coordinator can understand why "
        "a patient was not removed by age or sex, see the similarity score, read the "
        "model explanation, and open the source record. The fallback provider allows "
        "the application to demonstrate the database and ranking path even when Ollama "
        "is not available. Provider metadata prevents the fallback from being hidden."
    )
    add_heading(doc, "Limitations", 2)
    add_body(
        doc,
        "The final evaluation provides a useful baseline, but its full protocol is not "
        "recorded in this report. The number of labeled cases, reviewer count, class "
        "distribution, confidence intervals, and Recall at 5 are not available. For this "
        "reason, the reported results should not be generalized beyond this project. A "
        "second limitation is the small demo cohort. One hundred adult patients cannot "
        "represent the variety of a real health system."
    )
    add_body(
        doc,
        "A third limitation is information loss in the patient summary. Fixed limits "
        "select only part of a longitudinal record. The summary does not represent "
        "negation, onset, resolution, dose history, or relationships between events. A "
        "fourth limitation is the small set of structured rules. Only age and sex are "
        "used in the hard filter. Healthy volunteer status is stored but not applied. "
        "Condition matching, pregnancy, organ function, previous treatment, and time "
        "windows remain in free text."
    )
    add_body(
        doc,
        "A fifth limitation is vector dimension handling. The table stores 1,024 values "
        "even when the selected model returns a different size. Padding with zeros is "
        "usually harmless after the original vector, but truncation may change meaning. "
        "A sixth limitation is that the default explanation provider is mock. Unless "
        "LLM_PROVIDER is set to ollama and the local model is available, the displayed "
        "eligibility score is only a transformed vector score."
    )
    add_body(
        doc,
        "The current work also lacks controlled latency, scalability, fairness, and "
        "security tests. There is no vector index in the schema, which is acceptable for "
        "100 rows but not for a large hospital. The system does not test whether ranking "
        "quality differs by age or sex. Default local credentials and development "
        "settings must not be used in production."
    )
    add_heading(doc, "Failure Modes and Safety Controls", 2)
    add_body(
        doc,
        "A useful screening system should describe how it can fail before it is used "
        "with real decisions. One failure mode is a false negative in the hard filter. "
        "This is more serious than a low vector rank because the patient disappears "
        "before human review. The current age and sex rules are simple, but a future "
        "parser could create an incorrect minimum, maximum, or restriction. Every new "
        "structured rule should therefore keep the original criterion text, the parsed "
        "value, and a reason that can be reviewed. Uncertain parsing should leave the "
        "patient in the candidate set."
    )
    add_body(
        doc,
        "A second failure mode is a false positive from semantic similarity. A patient "
        "with insulin in the record may appear highly related to a diabetes study even "
        "when the diabetes type, treatment history, or complication is different. The "
        "vector score should be labeled as similarity, not eligibility probability. "
        "The interface already shows the score separately from the language model "
        "breakdown. A future version should also show the patient phrases that most "
        "strongly support the match."
    )
    add_body(
        doc,
        "A third failure mode is an unsupported language model explanation. The model "
        "may state that a laboratory threshold is met even when the value is absent, "
        "may treat an old medicine as current, or may confuse an exclusion with an "
        "inclusion. The safest response format should allow three decisions: met, not "
        "met, and unknown. Each decision should include a source pointer. A rule with "
        "no source pointer should be marked for review and should not increase a final "
        "eligibility score."
    )
    add_body(
        doc,
        "A fourth failure mode is stale data. A patient can meet a rule at one time and "
        "fail it later. Trial recruitment status and criteria also change. Every match "
        "should display the patient data cutoff, trial update time, model version, and "
        "matching time. Results should expire or be rerun when an important source "
        "changes. The current project records the live API timestamp for the report "
        "experiment, but it does not yet store a complete match history."
    )
    failure_rows = [
        ["Wrong hard rule", "Eligible patient removed", "Keep raw text and review uncertain parses"],
        ["Insulin false positive", "Diabetes treatment is mistaken for eligibility", "Check medicine evidence against each rule"],
        ["Unsupported LLM claim", "Reason is readable but not factual", "Require source pointers and unknown status"],
        ["Stale patient data", "Old facts drive current screening", "Display cutoff time and rerun after updates"],
        ["Stale trial data", "Closed or changed study is shown", "Refresh status and save API timestamp"],
        ["Missing source rows", "Summary gives incomplete picture", "Show data coverage and missing sections"],
        ["Provider fallback", "Mock score appears like LLM review", "Display provider and fallback reason"],
    ]
    add_table(
        doc,
        "MAIN FAILURE MODES AND CONTROLS",
        ["Failure", "Risk", "Control"],
        failure_rows,
        [0.9, 1.0, 1.4],
        font_size=6.8,
    )
    add_body(
        doc,
        "These controls support a human-in-the-loop workflow. The system should not "
        "automatically contact a patient or mark a person as eligible. It should create "
        "a review task with visible evidence and uncertainty. A coordinator should be "
        "able to reject the suggestion, correct a parsed rule, record why a match was "
        "wrong, and send that feedback to a later evaluation set. This process turns "
        "errors into measurable improvement instead of hiding them in a single score."
    )
    add_heading(doc, "Future Work", 2)
    add_body(
        doc,
        "The first future step is to expand the labeled evaluation. Experts should "
        "review more trials and patients and label each major criterion as met, not met, "
        "or unknown. The study should report the sample size, reviewer agreement, Recall "
        "at 5, confidence intervals, subgroup results, and evidence support. It should "
        "also compare insulin users with other diabetes patients to measure and reduce "
        "the most common false-positive pattern."
    )
    add_body(
        doc,
        "The second step is stronger criterion parsing. Trial text can be split into "
        "individual inclusion and exclusion items. Clear rules can be converted into "
        "typed fields or SQL, while uncertain items remain for semantic and language "
        "model review. Temporal logic should compare a criterion window with event "
        "dates. Laboratory rules should preserve units and normal ranges. Medication "
        "rules should distinguish current, stopped, and one-time orders."
    )
    add_body(
        doc,
        "The third step is better retrieval. Patient summaries can be divided into "
        "demographics, diagnoses, laboratory evidence, and medications instead of one "
        "long vector. The system can retrieve evidence for each criterion and give the "
        "LLM only the relevant chunks. This would make the reason easier to verify and "
        "reduce irrelevant text. Model dimension should become a schema setting with "
        "migration support."
    )
    add_body(
        doc,
        "The fourth step is production engineering. Add role-based access control, "
        "encrypted connections, audit logs, secret storage, request tracing, and review "
        "status. Add an HNSW index and test recall and latency at larger scale. Add unit "
        "tests for age parsing, gender normalization, JSON parsing, fallback behavior, "
        "and SQL boundaries. Finally, conduct a user study with coordinators to measure "
        "screening time, error detection, confidence, and usability."
    )

    add_heading(doc, "CONCLUSION")
    add_body(
        doc,
        "This project shows how an intelligent database can support clinical trial "
        "screening without placing all trust in one AI model. MIMIC-IV Demo records and "
        "ClinicalTrials.gov studies are loaded into PostgreSQL. Patient events are "
        "summarized and embedded. Exact age and sex rules remove clear mismatches, "
        "pgvector ranks the remaining candidates, and a local language model can "
        "produce a readable explanation. The dashboard keeps the source record close "
        "to the result."
    )
    add_body(
        doc,
        "The verified experiment found that age and sex rules reduced 1,000 possible "
        "pairs to 600 across ten active diabetes trials. This result demonstrates the "
        "value of structured filtering. The final ranked evaluation achieved a Precision "
        "at 5 of 0.75 and a mean reciprocal rank of 0.65. Language model decisions agreed "
        "with the evaluation labels 70 percent of the time. The common insulin-related "
        "false positive shows why semantic evidence is not enough by itself. The main "
        "discovery is that a useful matching tool should combine exact rules, flexible "
        "retrieval, and visible evidence. The coordinator remains responsible for the "
        "final decision."
    )

    add_heading(doc, "STATEMENT OF PROJECT CONTRIBUTION", 5)
    add_body(
        doc,
        "This was a single-member project. Mehluli Nokwara designed the database and "
        "application architecture, prepared the Docker services, implemented the "
        "MIMIC-IV and ClinicalTrials.gov ingestion scripts, created patient summaries "
        "and embeddings, implemented SQL filtering and pgvector ranking, added the "
        "optional Ollama explanation layer, built the FastAPI endpoints and Next.js "
        "dashboard, prepared the presentation, analyzed the verified results, and wrote "
        "this report. ChatGPT was used as an AI assisted coding and writing support tool "
        "during development [12]. All suggestions were reviewed, edited, and validated "
        "by the student."
    )

    add_heading(doc, "REFERENCES", 5)
    references = [
        (
            "C. Yuan, P. B. Ryan, C. Ta, et al., “Criteria2Query: a natural "
            "language interface to clinical databases for cohort definition,” "
            "Journal of the American Medical Informatics Association, vol. 26, "
            "no. 4, pp. 294-305, 2019, doi: 10.1093/jamia/ocy178."
        ),
        (
            "X. Zhang, C. Xiao, L. M. Glass, and J. Sun, “DeepEnroll: "
            "patient-trial matching with deep embedding and entailment prediction,” "
            "in Proc. The Web Conference, 2020, pp. 1029-1037, "
            "doi: 10.1145/3366423.3380181."
        ),
        (
            "J. Gao, C. Xiao, L. M. Glass, and J. Sun, “COMPOSE: cross-modal "
            "pseudo-siamese network for patient trial matching,” in Proc. ACM SIGKDD "
            "Conference on Knowledge Discovery and Data Mining, 2020."
        ),
        (
            "Q. Jin, Z. Wang, C. S. Floudas, et al., “Matching patients to clinical "
            "trials with large language models,” Nature Communications, vol. 15, "
            "art. 9074, 2024, doi: 10.1038/s41467-024-53081-z."
        ),
        (
            "M. Wornow, A. Lozano, D. Dash, J. Jindal, K. W. Mahaffey, and "
            "N. H. Shah, “Zero-shot clinical trial patient matching with large "
            "language models,” arXiv:2402.05125, 2024."
        ),
        (
            "pgvector contributors, “pgvector: open-source vector similarity search "
            "for Postgres,” GitHub repository. [Online]. Available: "
            "https://github.com/pgvector/pgvector. Accessed: Jul. 30, 2026."
        ),
        (
            "A. E. W. Johnson, L. Bulgarelli, L. Shen, et al., “MIMIC-IV, a freely "
            "accessible electronic health record dataset,” Scientific Data, vol. 10, "
            "art. 1, 2023, doi: 10.1038/s41597-022-01899-x."
        ),
        (
            "A. Johnson, L. Bulgarelli, T. Pollard, S. Horng, L. A. Celi, and "
            "R. Mark, “MIMIC-IV Clinical Database Demo,” PhysioNet, version 1.0, "
            "2022, doi: 10.13026/jwtp-v091."
        ),
        (
            "National Library of Medicine, “ClinicalTrials.gov API,” 2026. [Online]. "
            "Available: https://clinicaltrials.gov/data-about-studies/learn-about-api. "
            "Accessed: Jul. 30, 2026."
        ),
        (
            "C. Boettiger, “An introduction to Docker for reproducible research,” "
            "ACM SIGOPS Operating Systems Review, vol. 49, no. 1, pp. 71-79, 2015, "
            "doi: 10.1145/2723872.2723882."
        ),
        (
            "A. Q. Jiang, A. Sablayrolles, A. Mensch, et al., “Mistral 7B,” "
            "arXiv:2310.06825, 2023."
        ),
        (
            "OpenAI, “Introducing ChatGPT,” Nov. 30, 2022. [Online]. Available: "
            "https://openai.com/index/chatgpt/. Accessed: Jul. 30, 2026."
        ),
    ]
    for number, reference in enumerate(references, start=1):
        add_reference(doc, number, reference)

    core = doc.core_properties
    core.title = "AIM5012: A Hybrid AI Agent for Clinical Trial Matching"
    core.author = "Mehluli Nokwara"
    core.subject = "Modern Intelligent Database Systems project report"
    core.keywords = (
        "clinical trials, MIMIC-IV, PostgreSQL, pgvector, semantic search, LLM"
    )
    core.comments = "Prepared in the IEEE A4 conference layout."

    doc.save(OUT_DOCX)
    print(f"Saved {OUT_DOCX}")
    print(
        json.dumps(
            {
                "patients": len(patients),
                "diagnoses": len(diagnoses),
                "labs": len(labs),
                "prescriptions": len(prescriptions),
                "trials": len(trial_rows),
                "pairs_before": total_before,
                "pairs_after": total_after,
                "reduction_percent": reduction_percent,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    build_report()
