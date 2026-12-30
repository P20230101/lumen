#!/usr/bin/env python3
"""Publication-grade Word (.docx) typography styler for Chinese & English SCI manuscripts.

Applies complete academic formatting directly to Pandoc-generated .docx files:
  - Page setup: A4 (21.0 x 29.7 cm), margins 2.54 cm, centered footer page number.
  - Fonts: strict bilingual separation (SimSun/SimHei for CJK + Times New Roman for Latin/digits).
  - Hierarchy: Title (18pt bold centered), Author/Affil (11pt centered), Abstract/Keywords,
    Heading 1 (14pt), Heading 2 (12pt), Heading 3 (10.5pt) with keep_with_next.
  - Body paragraphs: 10.5pt (小四), justified, 2-char first-line indent (zh), 1.35x line spacing.
  - Figures, equations & captions: centered, zero indent, 9.5pt (五号) captions, width <= 15.2 cm.
  - Three-line tables: 1.5pt top/bottom, 0.75pt header rule, 9pt cell text, padding, cantSplit, tblHeader.
  - Bibliography: 9.5pt, 1.15x spacing, hanging indent, justified.
"""
from __future__ import annotations

import re
from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

_CAPTION_FIG_RE = re.compile(r"^(?:图\s*\d+|Fig\.?\s*\d+)\b")
_CAPTION_TBL_RE = re.compile(r"^(?:表\s*\d+|Table\s*\d+)\b")
_BIB_RE = re.compile(r"^\[\d+\]\s")
_KW_RE = re.compile(r"^(?:关键词|Keywords)\s*[：:]")

_EMU_PER_CM = 360000
_MAX_IMG_CM = 15.2


def _set_rfonts(rPr, east_asia: str, latin: str = "Times New Roman") -> None:
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    rFonts.set(qn("w:ascii"), latin)
    rFonts.set(qn("w:hAnsi"), latin)
    rFonts.set(qn("w:cs"), latin)
    rFonts.set(qn("w:eastAsia"), east_asia)


def _style_run(run, *, size_pt: float, east_asia: str = "SimSun", latin: str = "Times New Roman",
               bold: bool | None = None, color_rgb: RGBColor | None = None) -> None:
    if "\u00a0" in run.text:
        run.text = run.text.replace("\u00a0", " ")
    run.font.name = latin
    run.font.size = Pt(size_pt)
    if bold is not None:
        run.bold = bold
    if color_rgb is not None:
        run.font.color.rgb = color_rgb
    _set_rfonts(run._r.get_or_add_rPr(), east_asia, latin)


def _style_para_runs(p, *, size_pt: float, east_asia: str = "SimSun", latin: str = "Times New Roman",
                     bold: bool | None = None, color_rgb: RGBColor | None = None) -> None:
    for r in p.runs:
        _style_run(r, size_pt=size_pt, east_asia=east_asia, latin=latin, bold=bold, color_rgb=color_rgb)


def _set_first_line_chars(p, chars_hundredths: int) -> None:
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    for attr in ("w:firstLine", "w:hanging", "w:left", "w:leftChars", "w:hangingChars"):
        if qn(attr) in ind.attrib:
            del ind.attrib[qn(attr)]
    if chars_hundredths > 0:
        ind.set(qn("w:firstLineChars"), str(chars_hundredths))
    else:
        ind.set(qn("w:firstLineChars"), "0")
        ind.set(qn("w:firstLine"), "0")


def _set_hanging_indent(p, pt_val: float = 21.0) -> None:
    pPr = p._p.get_or_add_pPr()
    ind = pPr.find(qn("w:ind"))
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    for attr in ("w:firstLine", "w:firstLineChars", "w:leftChars", "w:hangingChars"):
        if qn(attr) in ind.attrib:
            del ind.attrib[qn(attr)]
    twips = str(int(round(pt_val * 20)))
    ind.set(qn("w:left"), twips)
    ind.set(qn("w:hanging"), twips)


def _clamp_paragraph_images(p, max_cm: float = _MAX_IMG_CM) -> bool:
    extents = p._element.xpath(".//wp:extent")
    if not extents:
        return False
    max_emu = int(max_cm * _EMU_PER_CM)
    for ext in extents:
        cx = int(ext.get("cx", "0"))
        cy = int(ext.get("cy", "0"))
        if cx > max_emu and cx > 0:
            scale = max_emu / cx
            new_cx, new_cy = max_emu, int(round(cy * scale))
            ext.set("cx", str(new_cx))
            ext.set("cy", str(new_cy))
            parent_drawing = ext.getparent()
            if parent_drawing is not None:
                for a_ext in parent_drawing.xpath(".//a:xfrm/a:ext"):
                    a_ext.set("cx", str(new_cx))
                    a_ext.set("cy", str(new_cy))
    return True


def _is_display_equation(p) -> bool:
    xml = p._element.xml
    return ("<m:oMathPara" in xml) or ("<m:oMath" in xml and not p.text.strip())


def _set_cell_border(cell, **edges: dict[str, str]) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcBorders = tcPr.find(qn("w:tcBorders"))
    if tcBorders is None:
        tcBorders = OxmlElement("w:tcBorders")
        tcPr.append(tcBorders)
    for edge, spec in edges.items():
        el = tcBorders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            tcBorders.append(el)
        for k, v in spec.items():
            el.set(qn(f"w:{k}"), v)


def _set_cell_margins(cell, top: int = 55, bottom: int = 55, left: int = 80, right: int = 80) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.find(qn("w:tcMar"))
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        el = tcMar.find(qn(f"w:{side}"))
        if el is None:
            el = OxmlElement(f"w:{side}")
            tcMar.append(el)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")


def _style_tables(doc: Document, east_asia: str) -> int:
    none_b = {"val": "none", "sz": "0", "space": "0", "color": "auto"}
    thick_b = {"val": "single", "sz": "12", "space": "0", "color": "000000"}
    thin_b = {"val": "single", "sz": "6", "space": "0", "color": "000000"}
    black = RGBColor(0x00, 0x00, 0x00)

    for tbl in doc.tables:
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tblPr = tbl._tbl.tblPr
        if tblPr is not None:
            tblW = tblPr.find(qn("w:tblW"))
            if tblW is None:
                tblW = OxmlElement("w:tblW")
                tblPr.append(tblW)
            tblW.set(qn("w:w"), "5000")
            tblW.set(qn("w:type"), "pct")
        nrows = len(tbl.rows)
        for r_idx, row in enumerate(tbl.rows):
            is_top, is_bot = (r_idx == 0), (r_idx == nrows - 1)
            trPr = row._tr.get_or_add_trPr()
            if trPr.find(qn("w:cantSplit")) is None:
                trPr.append(OxmlElement("w:cantSplit"))
            if is_top and trPr.find(qn("w:tblHeader")) is None:
                trPr.append(OxmlElement("w:tblHeader"))
            for cell in row.cells:
                cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
                _set_cell_margins(cell, top=55, bottom=55, left=75, right=75)
                _set_cell_border(
                    cell,
                    top=thick_b if is_top else none_b,
                    bottom=thick_b if is_bot else (thin_b if is_top else none_b),
                    left=none_b,
                    right=none_b,
                )
                for p in cell.paragraphs:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    p.paragraph_format.space_before = Pt(1)
                    p.paragraph_format.space_after = Pt(1)
                    p.paragraph_format.line_spacing = 1.15
                    _set_first_line_chars(p, 0)
                    for run in p.runs:
                        if "\u200b" in run.text:
                            run.text = run.text.replace("\u200b", "")
                        _style_run(run, size_pt=9.0, east_asia=east_asia, bold=True if is_top else None, color_rgb=black)
    return len(doc.tables)


def apply_publication_style(doc: Document, lang: str = "zh") -> int:
    body_ea = "SimSun" if lang == "zh" else "Times New Roman"
    head_ea = "SimHei" if lang == "zh" else "Times New Roman"
    dark = RGBColor(0x11, 0x11, 0x11)
    muted = RGBColor(0x22, 0x22, 0x22)

    # 1. Page setup: A4, 2.54 cm margins, centered footer page number font
    for sec in doc.sections:
        sec.page_width = Cm(21.0)
        sec.page_height = Cm(29.7)
        sec.top_margin = Cm(2.54)
        sec.bottom_margin = Cm(2.54)
        sec.left_margin = Cm(2.54)
        sec.right_margin = Cm(2.54)
        for fp in sec.footer.paragraphs:
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            _style_para_runs(fp, size_pt=9.0, east_asia=body_ea, color_rgb=muted)

    # 2. Base Normal & Body Text style defaults
    for st_name in ("Normal", "Body Text", "First Paragraph", "Compact"):
        if st_name in doc.styles:
            st = doc.styles[st_name]
            st.font.name = "Times New Roman"
            st.font.size = Pt(10.5)
            st.font.color.rgb = dark
            _set_rfonts(st.element.get_or_add_rPr(), body_ea, "Times New Roman")

    # 3. Paragraph-by-paragraph academic styling
    in_abstract = False
    in_refs = False
    seen_first_h1 = False
    for idx, p in enumerate(doc.paragraphs):
        st_name = p.style.name if p.style else ""
        txt = p.text.strip()
        pf = p.paragraph_format

        if st_name == "Title" or (idx == 0 and txt):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(0)
            pf.space_after = Pt(10)
            pf.line_spacing = 1.25
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=18.0, east_asia=head_ea, bold=True, color_rgb=dark)
            continue

        if not seen_first_h1 and idx <= 2 and txt and txt not in ("摘要", "Abstract") and not _KW_RE.match(txt):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(0)
            pf.space_after = Pt(12)
            pf.line_spacing = 1.2
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=10.5, east_asia=body_ea, color_rgb=muted)
            continue

        if txt in ("摘要", "Abstract"):
            in_abstract = True
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if lang == "zh" else WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before = Pt(6)
            pf.space_after = Pt(4)
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=12.0, east_asia=head_ea, bold=True, color_rgb=dark)
            continue

        if _KW_RE.match(txt):
            in_abstract = False
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf.space_before = Pt(3)
            pf.space_after = Pt(10)
            pf.line_spacing = 1.25
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=10.0, east_asia=body_ea, color_rgb=dark)
            if p.runs:
                p.runs[0].bold = True
            continue

        if st_name.startswith("Heading 1") or txt in ("参考文献", "References"):
            seen_first_h1 = True
            in_abstract = False
            in_refs = txt in ("参考文献", "References")
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before = Pt(14)
            pf.space_after = Pt(6)
            pf.line_spacing = 1.25
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=14.0, east_asia=head_ea, bold=True, color_rgb=dark)
            continue

        if st_name.startswith("Heading 2"):
            seen_first_h1 = True
            in_abstract = False
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before = Pt(10)
            pf.space_after = Pt(4)
            pf.line_spacing = 1.25
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=12.0, east_asia=head_ea, bold=True, color_rgb=dark)
            continue

        if st_name.startswith("Heading 3"):
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            pf.space_before = Pt(8)
            pf.space_after = Pt(3)
            pf.line_spacing = 1.25
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=10.5, east_asia=head_ea, bold=True, color_rgb=dark)
            continue

        if _clamp_paragraph_images(p):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(8)
            pf.space_after = Pt(2)
            pf.line_spacing = 1.0
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            continue

        if _CAPTION_FIG_RE.match(txt):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(2)
            pf.space_after = Pt(8)
            pf.line_spacing = 1.2
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=9.5, east_asia=body_ea, color_rgb=dark)
            continue

        if _CAPTION_TBL_RE.match(txt):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(8)
            pf.space_after = Pt(3)
            pf.line_spacing = 1.2
            pf.keep_with_next = True
            _set_first_line_chars(p, 0)
            _style_para_runs(p, size_pt=9.5, east_asia=body_ea, bold=True, color_rgb=dark)
            continue

        if _is_display_equation(p):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf.space_before = Pt(6)
            pf.space_after = Pt(6)
            pf.line_spacing = 1.15
            _set_first_line_chars(p, 0)
            continue

        if in_refs or st_name == "Bibliography" or _BIB_RE.match(txt):
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf.space_before = Pt(0)
            pf.space_after = Pt(2)
            pf.line_spacing = 1.18
            _set_hanging_indent(p, 21.0)
            _style_para_runs(p, size_pt=9.5, east_asia=body_ea, color_rgb=dark)
            continue

        # Standard body / abstract / list paragraph
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        pf.space_before = Pt(0)
        pf.space_after = Pt(3)
        pf.line_spacing = 1.32 if not in_abstract else 1.25
        is_list = p._p.xpath("./w:pPr/w:numPr")
        _set_first_line_chars(p, 0 if (is_list or lang != "zh") else 200)
        _style_para_runs(p, size_pt=10.0 if in_abstract else 10.5, east_asia=body_ea, color_rgb=dark)

    return _style_tables(doc, body_ea)
