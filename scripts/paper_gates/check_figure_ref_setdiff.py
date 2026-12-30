#!/usr/bin/env python3
"""Deterministic Bidirectional Figure-Reference Set-Difference Gate.

Compares figure stems referenced in a manuscript (`.tex` with recursive `\\input`/`\\include`,
or `.md`) against final figures present in `--fig-dir` (excluding drafts/variants/assets),
reporting both broken references (in text, missing on disk) and orphan figures (on disk, unused).
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import tempfile
from typing import Any

FIG_EXTS = frozenset({".png", ".pdf", ".svg", ".jpg", ".jpeg", ".eps"})
EXCLUDED_DIR_NAMES = frozenset({
    "_variants", "assets", "drafts", "draft", "sketch", "sketches", "tmp", "temp", "archive", "_archive", "raw", "00_raw_assets",
})
DRAFT_NAME_RE = re.compile(r"(?:^|[_\-\s])(sketch|draft|demo|tmp|temp|debug|screenshot|contact_sheet)(?:[_\-\s.]|$)", re.I)
_TEX_INPUT_RE = re.compile(r"(?<!\\)\\(?:input|include)\{([^}]+)\}")
_TEX_COMMENT_RE = re.compile(r"((?<!\\)(?:\\\\)*)%.*$", re.MULTILINE)
_TEX_GRAPHICSPATH_RE = re.compile(r"\\graphicspath\s*\{((?:\s*\{[^}]*\}\s*)+)\}")
_TEX_IMG_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
_MD_IMG_RE = re.compile(
    r"!\[[^\]]*\]\(\s*(?:<([^>]+)>|([^)\r\n]+?))(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)"
    r"|<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']",
    re.I,
)


def _read_tex_recursive(path: Path, *, root_dir: Path | None = None, seen: set[Path] | None = None) -> str:
    resolved = path.resolve()
    visited = seen if seen is not None else set()
    if resolved in visited or not resolved.is_file():
        return ""
    visited.add(resolved)
    base_dir = root_dir or resolved.parent
    cleaned = _TEX_COMMENT_RE.sub(r"\1", resolved.read_text(encoding="utf-8", errors="ignore"))

    def _expand(match: re.Match[str]) -> str:
        ref = match.group(1).strip()
        for cand in (resolved.parent / ref, resolved.parent / f"{ref}.tex", base_dir / ref, base_dir / f"{ref}.tex"):
            if cand.is_file():
                return "\n" + _read_tex_recursive(cand, root_dir=base_dir, seen=visited) + "\n"
        return match.group(0)

    return _TEX_INPUT_RE.sub(_expand, cleaned)


def _extract_graphicspaths(tex_text: str, ms_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for m in _TEX_GRAPHICSPATH_RE.finditer(tex_text):
        for raw_gp in re.findall(r"\{([^}]+)\}", m.group(1)):
            gp = raw_gp.strip()
            if gp:
                paths.append(ms_dir / gp)
    return paths


def extract_manuscript_fig_refs(manuscript_path: Path) -> list[str]:
    suffix = manuscript_path.suffix.lower()
    if suffix == ".tex":
        text = _read_tex_recursive(manuscript_path)
        raw_refs = [m.group(1).strip() for m in _TEX_IMG_RE.finditer(text)]
    else:
        text = manuscript_path.read_text(encoding="utf-8", errors="ignore")
        raw_refs = [(m.group(1) or m.group(2) or m.group(3) or "").strip() for m in _MD_IMG_RE.finditer(text)]
    return [r for r in raw_refs if r and not r.startswith(("http://", "https://", "data:"))]


def scan_final_figures(fig_dir: Path, *, recursive: bool = False) -> dict[str, list[str]]:
    stems: dict[str, list[str]] = {}
    if not fig_dir.is_dir():
        return stems
    iterator = fig_dir.rglob("*") if recursive else fig_dir.iterdir()
    for item in sorted(iterator):
        if not item.is_file() or item.suffix.lower() not in FIG_EXTS:
            continue
        rel_parts = set(item.relative_to(fig_dir).parts[:-1])
        if rel_parts & EXCLUDED_DIR_NAMES:
            continue
        if DRAFT_NAME_RE.search(item.name):
            continue
        stems.setdefault(item.stem, []).append(item.relative_to(fig_dir).as_posix())
    return stems


def audit_figure_ref_setdiff(
    manuscript_path: Path,
    fig_dir: Path,
    *,
    recursive: bool = False,
    allow_orphans: bool = False,
) -> dict[str, Any]:
    ms_dir = manuscript_path.resolve().parent
    graphicspaths: list[Path] = []
    if manuscript_path.suffix.lower() == ".tex":
        tex_text = _read_tex_recursive(manuscript_path)
        graphicspaths = _extract_graphicspaths(tex_text, ms_dir)
        raw_refs = [
            r for r in (m.group(1).strip() for m in _TEX_IMG_RE.finditer(tex_text))
            if r and not r.startswith(("http://", "https://", "data:"))
        ]
    else:
        raw_refs = extract_manuscript_fig_refs(manuscript_path)

    disk_map = scan_final_figures(fig_dir, recursive=recursive)
    disk_rel_set = {rel for rels in disk_map.values() for rel in rels}
    try:
        project_root: Path | None = Path(os.path.commonpath([str(ms_dir), str(fig_dir.resolve())]))
    except ValueError:
        project_root = None
    search_bases = [ms_dir, fig_dir, *graphicspaths]
    if project_root is not None and project_root not in search_bases:
        search_bases.append(project_root)

    def _exists_at_bases(rel_norm: str, with_ext: bool) -> bool:
        p = Path(rel_norm)
        if p.is_absolute():
            return p.is_file() if with_ext else any(p.with_name(p.name + ext).is_file() for ext in FIG_EXTS)
        for base in search_bases:
            cand = base / rel_norm
            if with_ext:
                if cand.is_file():
                    return True
            elif cand.is_file() or any(cand.with_name(cand.name + ext).is_file() for ext in FIG_EXTS):
                return True
        return False

    ref_stems: set[str] = set()
    missing_exact: list[str] = []

    for ref in raw_refs:
        norm = ref.strip("\"'<>").replace("\\", "/")
        p_ref = Path(norm)
        has_fig_ext = p_ref.suffix.lower() in FIG_EXTS
        has_dir = "/" in norm
        stem = p_ref.stem if has_fig_ext else p_ref.name
        ref_stems.add(stem)
        if has_dir:
            found = _exists_at_bases(norm, has_fig_ext) or (has_fig_ext and norm in disk_rel_set)
            if not found:
                missing_exact.append(norm)
        elif has_fig_ext:
            in_disk_map = (norm in disk_rel_set) or any(Path(rel).name == p_ref.name for rel in disk_map.get(stem, []))
            found = _exists_at_bases(norm, True) or in_disk_map
            if not found:
                missing_exact.append(norm)

    disk_stems = set(disk_map.keys())
    broken_refs = sorted(ref_stems - disk_stems)
    orphan_figures = sorted(disk_stems - ref_stems)
    passed = (len(broken_refs) == 0) and (len(missing_exact) == 0) and (allow_orphans or len(orphan_figures) == 0)

    return {
        "gate": "figure_ref_setdiff",
        "passed": passed,
        "manuscript": str(manuscript_path),
        "fig_dir": str(fig_dir),
        "referenced_count": len(ref_stems),
        "disk_final_count": len(disk_stems),
        "broken_refs": broken_refs,
        "missing_exact_files": sorted(set(missing_exact)),
        "orphan_figures": orphan_figures,
    }


def _run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="fig_setdiff_") as td:
        root = Path(td)
        figs = root / "figures"
        (figs / "_variants").mkdir(parents=True)
        (figs / "fig01_main.pdf").write_bytes(b"%PDF")
        (figs / "fig01_main.png").write_bytes(b"PNG")
        (figs / "fig02_res.pdf").write_bytes(b"%PDF")
        (figs / "draft_sketch_01.png").write_bytes(b"PNG")
        (figs / "_variants" / "fig01_alt.png").write_bytes(b"PNG")

        tex_sec = root / "latex" / "sections"
        tex_sec.mkdir(parents=True)
        (tex_sec / "sec1.tex").write_text(
            "\\includegraphics{../figures/fig01_main.pdf}\n% \\includegraphics{../figures/fig_commented.pdf}\n",
            encoding="utf-8",
        )
        (tex_sec / "sec2.tex").write_text("\\includegraphics[width=\\linewidth]{../figures/fig02_res}\n", encoding="utf-8")
        main_tex = root / "latex" / "main.tex"
        main_tex.write_text("\\input{sections/sec1}\n\\input{sections/sec2.tex}\n", encoding="utf-8")

        r_ok = audit_figure_ref_setdiff(main_tex, figs)
        assert r_ok["passed"] is True, r_ok
        assert r_ok["referenced_count"] == 2 and r_ok["disk_final_count"] == 2, r_ok

        # Markdown clean check
        md = root / "paper.md"
        md.write_text("![A](figures/fig01_main.png)\n![B](figures/fig02_res.pdf)\n", encoding="utf-8")
        assert audit_figure_ref_setdiff(md, figs)["passed"] is True

        # Broken reference + orphan figure negative test
        (figs / "fig03_orphan.pdf").write_bytes(b"%PDF")
        (tex_sec / "sec2.tex").write_text(
            "\\includegraphics{../figures/fig02_res.pdf}\n\\includegraphics{../figures/fig99_missing.pdf}\n",
            encoding="utf-8",
        )
        r_bad = audit_figure_ref_setdiff(main_tex, figs)
        assert r_bad["passed"] is False, r_bad
        assert r_bad["broken_refs"] == ["fig99_missing"], r_bad
        assert r_bad["orphan_figures"] == ["fig03_orphan"], r_bad

        # \graphicspath + dotted stem (fig_v1.2) + \\% comment + MD <...> & space/CJK path with "title"
        (figs / "sub").mkdir()
        (figs / "sub" / "fig_v1.2.pdf").write_bytes(b"%PDF")
        (figs / "图 01.png").write_bytes(b"PNG")
        (figs / "fig03_orphan.pdf").unlink()
        gp_tex = root / "latex" / "gp_main.tex"
        gp_tex.write_text(
            "\\graphicspath{{../figures/}{../figures/sub/}}\n"
            "\\includegraphics{fig01_main.pdf}\\\\% \\includegraphics{fig_commented_lb.pdf}\n"
            "\\includegraphics{fig02_res}\n\\includegraphics{fig_v1.2}\n\\includegraphics{图 01.png}\n",
            encoding="utf-8",
        )
        r_gp = audit_figure_ref_setdiff(gp_tex, figs, recursive=True)
        assert r_gp["passed"] is True, r_gp
        md_space = root / "paper_space.md"
        md_space.write_text(
            "![A](figures/fig01_main.png \"Main\")\n![B](<figures/图 01.png> \"中文图\")\n"
            "![C](figures/sub/fig_v1.2.pdf)\n![D](figures/fig02_res.pdf)\n",
            encoding="utf-8",
        )
        r_md_space = audit_figure_ref_setdiff(md_space, figs, recursive=True)
        assert r_md_space["passed"] is True, r_md_space

        # Negative: explicit missing directory path must NOT pass even when basename exists in fig_dir
        md_bad_dir = root / "paper_bad_dir.md"
        md_bad_dir.write_text(
            "![A](missing/fig01_main.png)\n![B](figures/fig02_res.pdf)\n"
            "![C](figures/sub/fig_v1.2.pdf)\n![D](<figures/图 01.png>)\n",
            encoding="utf-8",
        )
        r_bad_dir = audit_figure_ref_setdiff(md_bad_dir, figs, recursive=True)
        assert r_bad_dir["passed"] is False and "missing/fig01_main.png" in r_bad_dir["missing_exact_files"], r_bad_dir
    print("[PASS] check_figure_ref_setdiff.py self-test (TeX \\input + \\graphicspath + dotted stem + MD spaces/CJK + broken/orphan)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Bidirectional manuscript-vs-disk figure reference set-difference gate")
    p.add_argument("--manuscript", default="", help="Path to .tex or .md manuscript")
    p.add_argument("--fig-dir", default="", help="Path to final figures directory")
    p.add_argument("--recursive", action="store_true", help="Recursively scan fig-dir (still excludes drafts/variants)")
    p.add_argument("--allow-orphans", action="store_true", help="Do not fail on unreferenced disk figures")
    p.add_argument("--self-test", action="store_true", help="Run built-in positive/negative self-tests")
    args = p.parse_args(argv)
    if args.self_test:
        return _run_self_test()
    if not args.manuscript or not args.fig_dir:
        p.error("--manuscript and --fig-dir are required unless --self-test is passed")
    res = audit_figure_ref_setdiff(Path(args.manuscript), Path(args.fig_dir), recursive=args.recursive, allow_orphans=args.allow_orphans)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
