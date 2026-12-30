#!/usr/bin/env python3
"""Publication-grade LaTeX -> Synced Word (.docx) converter (zero-drift dual format).

Fixes all 4 classic Pandoc LaTeX->Word failures automatically:
  1. Preserves equation numbers `(1), (2)...`, resolves `\\eqref`/`\\ref`, strips leaked `&=`.
  2. Restores section numbers (`1`, `1.1`) and caption prefixes (`图 1` / `Fig. 1`, `表 1` / `Table 1`).
  3. Synchronizes sequential numeric `[1]` citations via `sci-numeric.csl` + explicit References heading.
  4. Applies publication-grade three-line borders (top/bottom 1.5pt, header 0.75pt, 0 vertical lines).
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
DEFAULT_CSL = ASSETS_DIR / "sci-numeric.csl"
DEFAULT_REF_DOCX = ASSETS_DIR / "sci_reference.docx"

_INPUT_RE = re.compile(r"\\(?:input|include)\{([^}]+)\}")
_LABEL_RE = re.compile(r"\\label\{([^}]+)\}")
_EQ_ENV_RE = re.compile(r"\\begin\{(equation|align)\}(.*?)\\end\{\1\}", re.DOTALL)
_FIG_ENV_RE = re.compile(r"\\begin\{figure\*?\}(.*?)\\end\{figure\*?\}", re.DOTALL)
_TBL_ENV_RE = re.compile(r"\\begin\{table\*?\}(.*?)\\end\{table\*?\}", re.DOTALL)
_SEC_RE = re.compile(r"\\(section|subsection|subsubsection)\{([^}]+)\}")


def _expand_inputs(tex_path: Path, seen: set[Path] | None = None) -> str:
    seen = seen or set()
    rp = tex_path.resolve()
    if rp in seen or not rp.is_file():
        return ""
    seen.add(rp)
    base = rp.parent
    text = rp.read_text(encoding="utf-8", errors="ignore")

    def _repl(m: re.Match[str]) -> str:
        rel = m.group(1).strip()
        cand = (base / rel) if rel.endswith(".tex") else (base / f"{rel}.tex")
        return _expand_inputs(cand, seen) if cand.is_file() else m.group(0)

    return _INPUT_RE.sub(_repl, text)


def _resolve_word_images(body: str, search_dirs: list[Path], tmp_img_dir: Path) -> str:
    """Replace PDF \\includegraphics targets with PNG (sibling or 300 DPI fitz render) for Windows Word."""
    inc_re = re.compile(r"(\\includegraphics(?:\[[^\]]*\])?\{)([^}]+)(\})")

    def _repl(m: re.Match[str]) -> str:
        raw = m.group(2).strip()
        p_raw = Path(raw)
        if p_raw.suffix.lower() in {".png", ".jpg", ".jpeg"}:
            return m.group(0)
        # 1. Prefer sibling .png in any search dir
        stem_rel = p_raw.with_suffix(".png")
        for sd in search_dirs:
            for cand in (sd / stem_rel, sd / f"{p_raw.stem}.png"):
                if cand.is_file():
                    return f"{m.group(1)}{cand.as_posix()}{m.group(3)}"
        # 2. Fallback: render .pdf to 300 DPI PNG via PyMuPDF (fitz)
        for sd in search_dirs:
            pdf_cand = (sd / p_raw) if p_raw.suffix.lower() == ".pdf" else (sd / f"{raw}.pdf")
            if pdf_cand.is_file():
                try:
                    import fitz
                    doc = fitz.open(str(pdf_cand))
                    out_png = tmp_img_dir / f"{pdf_cand.stem}.png"
                    doc[0].get_pixmap(dpi=300).save(str(out_png))
                    doc.close()
                    return f"{m.group(1)}{out_png.as_posix()}{m.group(3)}"
                except Exception:
                    break
        return m.group(0)

    return inc_re.sub(_repl, body)


def _preprocess_latex(tex: str, lang: str = "zh") -> str:
    lines = [ln for ln in tex.splitlines() if not ln.lstrip().startswith("%")]
    body = "\n".join(lines)
    labels: dict[str, str] = {}

    # 1. Number sections (switch to 附录 A / Appendix A after \appendix)
    c1 = c2 = c3 = 0
    in_appendix = False
    app_idx = 0
    sec_or_app_re = re.compile(r"(\\appendix\b)|\\(section|subsection|subsubsection)\{([^}]+)\}")

    def _num_sec(m: re.Match[str]) -> str:
        nonlocal c1, c2, c3, in_appendix, app_idx
        if m.group(1):
            in_appendix = True
            return ""
        kind, title = m.group(2), m.group(3)
        if in_appendix:
            if kind == "section":
                app_idx += 1
                c2 = c3 = 0
                letter = chr(ord("A") + app_idx - 1)
                prefix = f"附录 {letter} " if lang == "zh" else f"Appendix {letter} "
            elif kind == "subsection":
                c2 += 1
                letter = chr(ord("A") + max(app_idx - 1, 0))
                prefix = f"{letter}.{c2} "
            else:
                c3 += 1
                letter = chr(ord("A") + max(app_idx - 1, 0))
                prefix = f"{letter}.{c2}.{c3} "
            return f"\\{kind}{{{prefix}{title}}}"
        if kind == "section":
            c1 += 1
            c2 = c3 = 0
            prefix = f"{c1} "
        elif kind == "subsection":
            c2 += 1
            c3 = 0
            prefix = f"{c1}.{c2} "
        else:
            c3 += 1
            prefix = f"{c1}.{c2}.{c3} "
        if re.match(r"^\d+(\.\d+)*\s", title.strip()):
            return m.group(0)
        return f"\\{kind}{{{prefix}{title}}}"

    body = sec_or_app_re.sub(_num_sec, body)

    # 2. Number equations, capture labels, and clean `align` `&=` into pandoc-safe `equation`
    eq_idx = 0

    def _fix_eq(m: re.Match[str]) -> str:
        nonlocal eq_idx
        env, inner = m.group(1), m.group(2)
        if env == "align":
            raw_rows = re.split(r"\\\\", inner)
            out_blocks: list[str] = []
            for row in raw_rows:
                clean_row = row.strip()
                if not clean_row:
                    continue
                lbls = _LABEL_RE.findall(clean_row)
                clean_row = _LABEL_RE.sub("", clean_row)
                has_nonumber = "\\nonumber" in clean_row or "\\notag" in clean_row
                clean_row = clean_row.replace("\\nonumber", "").replace("\\notag", "")
                clean_row = clean_row.replace("&=", "=").replace("=&", "=").replace("&", " ").strip()
                if not clean_row:
                    continue
                if has_nonumber:
                    out_blocks.append(f"\\[\n{clean_row}\n\\]")
                else:
                    eq_idx += 1
                    for lb in lbls:
                        labels[lb] = str(eq_idx)
                    out_blocks.append(f"\\[\n{clean_row} \\qquad ({eq_idx})\n\\]")
            return "\n".join(out_blocks)
        eq_idx += 1
        for lb in _LABEL_RE.findall(inner):
            labels[lb] = str(eq_idx)
        clean_inner = _LABEL_RE.sub("", inner).replace("&=", "=").strip()
        return f"\\[\n{clean_inner} \\qquad ({eq_idx})\n\\]"

    body = _EQ_ENV_RE.sub(_fix_eq, body)

    # 3. Prefix figure & table captions and record labels
    fig_pfx = "图 " if lang == "zh" else "Fig. "
    tbl_pfx = "表 " if lang == "zh" else "Table "
    fig_idx = tbl_idx = 0

    def _fix_fig(m: re.Match[str]) -> str:
        nonlocal fig_idx
        fig_idx += 1
        chunk = m.group(0)
        for lb in _LABEL_RE.findall(chunk):
            labels[lb] = str(fig_idx)
        chunk = re.sub(
            r"\\caption\{",
            lambda cm: f"\\caption{{{fig_pfx}{fig_idx} ",
            chunk,
            count=1,
        )
        return chunk

    def _fix_tbl(m: re.Match[str]) -> str:
        nonlocal tbl_idx
        tbl_idx += 1
        chunk = m.group(0)
        for lb in _LABEL_RE.findall(chunk):
            labels[lb] = str(tbl_idx)
        chunk = re.sub(
            r"\\caption\{",
            lambda cm: f"\\caption{{{tbl_pfx}{tbl_idx} ",
            chunk,
            count=1,
        )
        return chunk

    body = _FIG_ENV_RE.sub(_fix_fig, body)
    body = _TBL_ENV_RE.sub(_fix_tbl, body)

    # 4. Resolve \eqref and \ref from captured labels (replace LaTeX ~ with normal space to avoid Word ° nbsp mark)
    body = re.sub(r"~(?=\\(?:eq)?ref\{)", " ", body)
    body = re.sub(r"\\eqref\{([^}]+)\}", lambda m: f"({labels.get(m.group(1), m.group(1))})", body)
    body = re.sub(r"\\ref\{([^}]+)\}", lambda m: labels.get(m.group(1), m.group(1)), body)

    # 5. Ensure explicit References heading before \bibliography
    ref_heading = "参考文献" if lang == "zh" else "References"
    if "\\bibliography{" in body and ref_heading not in body:
        body = re.sub(r"(\\bibliography\{[^}]+\})", f"\\\\section*{{{ref_heading}}}\n\\1", body, count=1)
    return body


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


def _postprocess_docx(docx_path: Path, lang: str = "zh") -> int:
    from docx_pub_style import apply_publication_style

    doc = Document(str(docx_path))

    # 1. Fix Chinese AbstractTitle & relocate Bibliography paragraphs right under 参考文献 heading
    ref_heading_text = "参考文献" if lang == "zh" else "References"
    ref_heading_el = None
    bib_els = []
    for p in doc.paragraphs:
        st_name = p.style.name if p.style else ""
        if lang == "zh" and p.text.strip().lower() == "abstract":
            p.text = "摘要"
        if p.text.strip() == ref_heading_text:
            ref_heading_el = p._element
        if st_name == "Bibliography" or re.match(r"^\[\d+\]\s", p.text.strip()):
            bib_els.append(p._element)
    if ref_heading_el is not None and bib_els:
        anchor = ref_heading_el
        for el in bib_els:
            anchor.addnext(el)
            anchor = el

    # 2. Apply full publication-grade typography, layout, figure clamping & three-line tables
    tbl_count = apply_publication_style(doc, lang=lang)
    doc.save(str(docx_path))
    return tbl_count


def convert_tex_to_docx(
    tex_path: Path,
    out_docx: Path,
    *,
    bib_path: Path | None = None,
    lang: str = "zh",
    csl_path: Path = DEFAULT_CSL,
    ref_docx: Path = DEFAULT_REF_DOCX,
) -> dict[str, Any]:
    if not ref_docx.is_file():
        gen_py = ASSETS_DIR / "generate_sci_reference_docx.py"
        if gen_py.is_file():
            from importlib.util import spec_from_file_location, module_from_spec
            spec = spec_from_file_location("gen_ref", gen_py)
            mod = module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.build_reference_docx(ref_docx)

    expanded = _expand_inputs(tex_path)
    processed = _preprocess_latex(expanded, lang=lang)
    search_paths = [tex_path.parent, tex_path.parent.parent, tex_path.parent.parent / "figures"]

    with tempfile.TemporaryDirectory(prefix="tex2docx_") as td:
        tmp_img_dir = Path(td) / "imgs"
        tmp_img_dir.mkdir()
        processed = _resolve_word_images(processed, search_paths, tmp_img_dir)
        res_dirs = [str(p) for p in search_paths] + [str(tmp_img_dir)]
        flat_tex = Path(td) / "flattened.tex"
        flat_tex.write_text(processed, encoding="utf-8")
        cmd = [
            "pandoc", str(flat_tex), "--from=latex", "--to=docx",
            f"--resource-path={os.pathsep.join(res_dirs)}",
            "-o", str(out_docx),
        ]
        if ref_docx.is_file():
            cmd.append(f"--reference-doc={ref_docx}")
        if bib_path and bib_path.is_file():
            cmd.extend(["--citeproc", f"--bibliography={bib_path}"])
            if csl_path.is_file():
                cmd.append(f"--csl={csl_path}")
        out_docx.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore", check=False)
        if r.returncode != 0:
            raise RuntimeError(f"pandoc failed ({r.returncode}): {r.stderr[:400]}")

    tbl_count = _postprocess_docx(out_docx, lang=lang)
    return {"ok": True, "docx": str(out_docx), "tables_styled": tbl_count, "lang": lang}


def _run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="t2d_test_") as td:
        tmp = Path(td)
        bib = tmp / "refs.bib"
        bib.write_text("@article{Kuwabara1998,\n  title={Biaxial testing},\n  author={Kuwabara, T.},\n  journal={Acta Mater.},\n  year={1998},\n  doi={10.1016/s1359-6454(98)00001-0}\n}\n", encoding="utf-8")
        tex = tmp / "main.tex"
        tex.write_text(
            "\\documentclass{article}\n\\begin{document}\n"
            "\\section{引言}\n如式 \\eqref{eq:voce} 与文献 \\cite{Kuwabara1998} 所示。\n"
            "\\begin{align}\n\\sigma_y &= \\sigma_{y0} + Q(1-e^{-bp}) \\label{eq:voce}\n\\end{align}\n"
            "\\begin{table}\\caption{参数表}\\begin{tabular}{lc}\\toprule 参数 & 值 \\\\ \\midrule E & 1650 \\\\ \\bottomrule\\end{tabular}\\end{table}\n"
            "\\bibliography{refs}\n\\end{document}\n",
            encoding="utf-8",
        )
        out = tmp / "out.docx"
        res = convert_tex_to_docx(tex, out, bib_path=bib, lang="zh")
        assert res["ok"] and res["tables_styled"] == 1
        doc = Document(str(out))
        full_xml = "\n".join(p._element.xml for p in doc.paragraphs)
        assert "&amp;=" not in full_xml, "Leaked &= in Word OMML"
        assert "(1)" in full_xml, "Missing equation number (1)"
        assert "[1]" in full_xml, "Missing numeric [1] citation"
    print("[PASS] tex_to_synced_docx.py self-test (equation numbering + zero &= + numeric [1] + 3-line table)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="LaTeX -> Synced publication-grade Word (.docx)")
    p.add_argument("--tex", default="")
    p.add_argument("--out", default="")
    p.add_argument("--bib", default="")
    p.add_argument("--lang", choices=("zh", "en"), default="zh")
    p.add_argument("--self-test", action="store_true")
    args = p.parse_args(argv)
    if args.self_test:
        return _run_self_test()
    if not args.tex or not args.out:
        p.error("--tex and --out are required unless --self-test is passed")
    res = convert_tex_to_docx(Path(args.tex), Path(args.out), bib_path=Path(args.bib) if args.bib else None, lang=args.lang)
    print(res)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
