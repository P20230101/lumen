#!/usr/bin/env python3
"""Deterministic Claim-Evidence & Cross-Section Consistency Gate (K-Dense distilled).

Checks:
  1. Cross-section numeric consistency (Abstract / Results / Conclusions) for key metrics.
  2. Grounding of reported values against a frozen `ledger.json` (within relative tolerance),
     aggregating multi-model candidate values per leaf key and expanding LaTeX `\\input`/`\\include`.
Supports `.md`, `.tex`, and `.docx` (pure-Python zipfile XML extraction, zero external deps).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from typing import Any

_NUM_UNIT_RE = re.compile(
    r"(?P<val>(?:(?<![A-Za-z0-9_.\-])[+\-\u2212])?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)\s*(?P<unit>\\?%|(?:MPa|GPa|kPa|mm|μm|um|N|kN)\b)"
)
_LEDGER_NUM_RE = r"([+\-\u2212]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)"
_SEC_SPLIT_RE = re.compile(r"(?im)^(?:#{1,3}\s+|\\(?:sub)?section\*?\{)(?P<title>[^}\r\n]+)\}?")
_TEX_ABSTRACT_RE = re.compile(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", re.DOTALL | re.IGNORECASE)
_TEX_INPUT_RE = re.compile(r"(?<!\\)\\(?:input|include)\{([^}]+)\}")
_TEX_COMMENT_RE = re.compile(r"((?<!\\)(?:\\\\)*)%.*$", re.MULTILINE)
_ZERO_MODEL_DEF_CTX_RE = re.compile(
    r"(?:模型|退化|关联|非关联|各向同性|假设|令|取|设为|约束|M[1-6]\b|J2\b|Hill|Drucker|"
    r"model|associat|isotrop|reduc|assume|when\b|where\b|set\b)",
    re.IGNORECASE,
)
_SUMMARY_SEC_RE = re.compile(r"(?:abstract|摘要|conclusion|结论)", re.IGNORECASE)
_STRESS_MODULUS_TERMS = frozenset({"屈服", "yield", "模量", "modulus"})


def _read_tex_recursive(path: Path, *, root_dir: Path | None = None, seen: set[Path] | None = None) -> str:
    resolved = path.resolve()
    visited = seen if seen is not None else set()
    if resolved in visited or not resolved.is_file():
        return ""
    visited.add(resolved)
    base_dir = root_dir or resolved.parent
    raw = resolved.read_text(encoding="utf-8", errors="ignore")
    cleaned = _TEX_COMMENT_RE.sub(r"\1", raw)

    def _expand(match: re.Match[str]) -> str:
        ref = match.group(1).strip()
        if not ref:
            return ""
        root_res = base_dir.resolve()
        for cand in (resolved.parent / ref, resolved.parent / f"{ref}.tex", base_dir / ref, base_dir / f"{ref}.tex"):
            try:
                cand_res = cand.resolve()
            except OSError:
                continue
            if (cand_res == root_res or root_res in cand_res.parents) and cand_res.is_file():
                return "\n" + _read_tex_recursive(cand_res, root_dir=root_res, seen=visited) + "\n"
        return match.group(0)

    return _TEX_INPUT_RE.sub(_expand, cleaned)


def _read_manuscript_text(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".docx":
        with zipfile.ZipFile(path, "r") as zf:
            info = zf.getinfo("word/document.xml")
            if info.file_size > 10 * 1024 * 1024:
                raise ValueError("DOCX word/document.xml exceeds 10 MiB safety limit")
            xml_bytes = zf.read(info)
        root = ET.fromstring(xml_bytes)
        paras = []
        for p in root.iter():
            if p.tag.endswith("}p"):
                style_val = ""
                for ps in p.iter():
                    if ps.tag.endswith("}pStyle"):
                        style_val = next((v for k, v in ps.attrib.items() if k.endswith("}val") or k == "val"), "")
                        break
                txt = "".join(t.text for t in p.iter() if t.tag.endswith("}t") and t.text).strip()
                if txt:
                    paras.append(f"# {txt}" if ("heading" in style_val.lower() or "标题" in style_val) else txt)
        return "\n".join(paras)
    if suffix == ".tex":
        return _read_tex_recursive(path)
    return path.read_text(encoding="utf-8", errors="ignore")


def _flatten_ledger_numbers(data: Any, prefix: str = "") -> dict[str, float]:
    out: dict[str, float] = {}
    if isinstance(data, dict):
        for k, v in data.items():
            key = f"{prefix}.{k}" if prefix else str(k)
            out.update(_flatten_ledger_numbers(v, key))
    elif isinstance(data, (int, float)) and not isinstance(data, bool):
        out[prefix] = float(data)
    return out


def _group_ledger_by_leaf(ledger_nums: dict[str, float]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for full_key, val in ledger_nums.items():
        leaf = full_key.split(".")[-1]
        if len(leaf) < 4:
            continue
        entry = grouped.setdefault(leaf, {"values": set(), "keys": []})
        entry["values"].add(val)
        entry["keys"].append(full_key)
    return grouped


def _split_sections(text: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    rest = text
    abs_m = _TEX_ABSTRACT_RE.search(text)
    if abs_m:
        sections["Abstract"] = abs_m.group(1)
        rest = text[:abs_m.start()] + "\n" + text[abs_m.end():]
    matches = list(_SEC_SPLIT_RE.finditer(rest))
    if not matches:
        return sections if sections else {"FullText": rest}
    for idx, m in enumerate(matches):
        title = m.group("title").strip()[:48]
        start = m.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(rest)
        sections[title] = rest[start:end]
    return sections


def _matches_any_candidate(reported: float, candidates: set[float], tol_pct: float) -> bool:
    for tv in candidates:
        if (abs(reported) < 1e-12) if abs(tv) < 1e-12 else (abs(reported - tv) / abs(tv) <= tol_pct):
            return True
    return False


def _parse_float(raw: str) -> float:
    return float(raw.replace("\u2212", "-"))


def _is_explicit_zero_model_def(text: str, match: re.Match[str]) -> bool:
    if _parse_float(match.group(1)) != 0.0:
        return False
    if not re.search(r"=\s*[+\-\u2212]?0(?:\.0+)?(?:[eE][+-]?\d+)?$", match.group(0)):
        return False
    ctx = text[max(0, match.start() - 48) : min(len(text), match.end() + 48)]
    return bool(_ZERO_MODEL_DEF_CTX_RE.search(ctx))


def _extract_clause_vals(clause: str, is_stress_term: bool) -> list[tuple[float, str]]:
    out: list[tuple[float, str]] = []
    for nm in _NUM_UNIT_RE.finditer(clause):
        u = "%" if nm.group("unit") == r"\%" else nm.group("unit")
        if not (is_stress_term and u not in {"MPa", "GPa", "kPa"}):
            out.append((round(_parse_float(nm.group("val")), 6), u))
    return out


def _extract_term_vals(body: str, term: str, is_stress_term: bool) -> list[tuple[float, str]]:
    vals: list[tuple[float, str]] = []
    t_re = re.compile(re.escape(term), re.IGNORECASE)
    for sent in re.split(r"[\n。;；]+", body):
        matches = list(t_re.finditer(sent))
        for i, m in enumerate(matches):
            after = sent[m.end() : matches[i + 1].start() if i + 1 < len(matches) else len(sent)]
            found: list[tuple[float, str]] = []
            for clause in re.split(r"[,，]", after):
                if (found := _extract_clause_vals(clause, is_stress_term)):
                    break
            if not found:
                prev_end = matches[i - 1].end() if i > 0 else 0
                found = _extract_clause_vals(re.split(r"[,，]", sent[prev_end : m.start()])[-1], is_stress_term)
            vals.extend(found)
    return vals


def audit_consistency(
    manuscript_path: Path,
    ledger_path: Path | None = None,
    *,
    keywords: list[str] | None = None,
    tol_pct: float = 0.05,
) -> dict[str, Any]:
    text = _read_manuscript_text(manuscript_path)
    sections = _split_sections(text)
    drifts: list[dict[str, Any]] = []
    ledger_mismatches: list[dict[str, Any]] = []

    # 1. Cross-section consistency for tracked metric keywords (same-metric grounding, no unrelated masking)
    watch_terms = keywords or ["NRMSE", "GCI", "误差", "屈服", "模量", "error", "yield"]
    term_sec_vals: dict[str, dict[str, list[tuple[float, str]]]] = {}
    for term in watch_terms:
        is_stress_term = term.lower() in _STRESS_MODULUS_TERMS
        sv = {s: v for s, b in sections.items() if (v := _extract_term_vals(b, term, is_stress_term))}
        term_sec_vals[term] = sv

    for term in watch_terms:
        sec_vals = term_sec_vals[term]
        if len(sec_vals) < 2:
            continue
        summary_secs = [s for s in sec_vals if _SUMMARY_SEC_RE.search(s)]
        body_secs = [s for s in sec_vals if s not in summary_secs]
        drift_detected = False
        if summary_secs:
            body_by_unit: dict[str, set[float]] = {}
            for b in body_secs:
                for val, unit in sec_vals[b]:
                    body_by_unit.setdefault(unit, set()).add(val)
            if term.lower() in {"误差", "error"}:
                for b, bvals in term_sec_vals.get("NRMSE", {}).items():
                    if not _SUMMARY_SEC_RE.search(b):
                        for val, unit in bvals:
                            body_by_unit.setdefault(unit, set()).add(val)
            for s in summary_secs:
                if body_secs:
                    for val, unit in sec_vals[s]:
                        cands = body_by_unit.get(unit, set())
                        if not any(abs(val - c) <= max(0.01, 0.005 * abs(c)) for c in cands):
                            drift_detected = True
                            break
            if len(summary_secs) >= 2 and not set.intersection(*(set(sec_vals[s]) for s in summary_secs)):
                drift_detected = True
        else:
            first_pairs = [(vals[0][0], vals[0][1]) for vals in sec_vals.values() if vals]
            first_units = {u for _, u in first_pairs}
            if len(first_units) > 1:
                drift_detected = True
            elif first_pairs:
                base_v = first_pairs[0][0]
                if any(abs(v - base_v) > max(0.01, 0.005 * abs(base_v)) for v, _ in first_pairs[1:]):
                    drift_detected = True
        if drift_detected:
            firsts = [(s, vals[0][0], vals[0][1]) for s, vals in sec_vals.items() if vals]
            units = {u for _, _, u in firsts}
            drifts.append({
                "term": term,
                "sections": [{"section": s, "value": v, "unit": u} for s, v, u in firsts],
                "reason": "单位混用" if len(units) > 1 else "跨章节数值不一致",
            })

    # 2. Optional ledger grounding check aggregated by leaf key across multi-model candidates
    ledger_nums: dict[str, float] = {}
    if ledger_path and ledger_path.is_file():
        raw = json.loads(ledger_path.read_text(encoding="utf-8"))
        ledger_nums = _flatten_ledger_numbers(raw)
        by_leaf = _group_ledger_by_leaf(ledger_nums)
        for leaf, info in by_leaf.items():
            pat = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(leaf)}\s*[:=≈为]\s*{_LEDGER_NUM_RE}", re.IGNORECASE)
            candidates: set[float] = info["values"]
            for m in pat.finditer(text):
                rep = _parse_float(m.group(1))
                if _matches_any_candidate(rep, candidates, tol_pct):
                    continue
                if _is_explicit_zero_model_def(text, m):
                    continue
                ledger_mismatches.append({
                    "leaf": leaf,
                    "keys": info["keys"][:4],
                    "reported": rep,
                    "ledger_truth_candidates": sorted(candidates)[:6],
                })

    passed = (len(drifts) == 0) and (len(ledger_mismatches) == 0)
    return {
        "gate": "manuscript_consistency",
        "passed": passed,
        "sections_scanned": list(sections.keys()),
        "cross_section_drifts": drifts,
        "ledger_mismatches": ledger_mismatches,
        "ledger_keys_loaded": len(ledger_nums),
    }


def _run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="kd_consistency_") as td:
        tmp = Path(td)
        ledger = tmp / "ledger.json"
        ledger.write_text(json.dumps({
            "final": {"sigma_y0_MPa": 42.5, "blind_nrmse_pct": 3.8},
            "models": {"M1": {"beta_p": 0.0, "alpha_p": 0.0}, "M4": {"beta_p": 0.03082, "alpha_p": 0.125}},
            "single_only": {"gamma_k": 0.42},
        }), encoding="utf-8")

        good_md = tmp / "good.md"
        good_md.write_text(
            "# Abstract\nNRMSE 误差为 3.8%。\n"
            "# Results\nsigma_y0_MPa = 42.5，M1 中 beta_p = 0，M4 中 beta_p = 0.03082，"
            "关联退化模型令 gamma_k = 0，NRMSE 误差为 3.8%。\n", encoding="utf-8",
        )
        assert audit_consistency(good_md, ledger)["passed"] is True

        bad_md = tmp / "bad.md"
        bad_md.write_text("# Abstract\nNRMSE 误差为 4.6%。\n# Results\nsigma_y0_MPa = 48.0，beta_p = 0.09，NRMSE 误差为 3.8%。\n", encoding="utf-8")
        r_bad = audit_consistency(bad_md, ledger)
        assert r_bad["passed"] is False and len(r_bad["cross_section_drifts"]) >= 1 and len(r_bad["ledger_mismatches"]) >= 2

        sec_dir = tmp / "latex" / "sections"
        sec_dir.mkdir(parents=True)
        (sec_dir / "sec1.tex").write_text("\\section{Introduction}\nNRMSE error 3.8\\%.\n% commented beta_p = 9.99\n\\input{sections/cycle.tex}\n", encoding="utf-8")
        (sec_dir / "cycle.tex").write_text("\\section{Results}\nM4 gives $beta_p = 0.03082$ and $sigma_y0_MPa = 42.5$, NRMSE error 3.8\\%.\n\\input{sections/sec1.tex}\n", encoding="utf-8")
        main_tex = tmp / "latex" / "main.tex"
        main_tex.write_text("\\input{sections/sec1}\n", encoding="utf-8")
        r_tex_ok = audit_consistency(main_tex, ledger)
        assert r_tex_ok["passed"] is True and len(r_tex_ok["sections_scanned"]) == 2

        (sec_dir / "cycle.tex").write_text("\\section{Results}\nWrong $beta_p = 0.19$ and NRMSE error 5.2\\%.\n", encoding="utf-8")
        r_tex_bad = audit_consistency(main_tex, ledger)
        assert r_tex_bad["passed"] is False and len(r_tex_bad["ledger_mismatches"]) == 1 and len(r_tex_bad["cross_section_drifts"]) >= 1

        abs_tex = tmp / "latex" / "abs_drift.tex"
        abs_tex.write_text("\\begin{abstract}\nNRMSE error is 3.8\\%.\\\\% beta_p = 9.99 ignored\n\\end{abstract}\n\\section{Results}\nNRMSE error is 4.9\\%.\n", encoding="utf-8")
        r_abs_bad = audit_consistency(abs_tex, ledger)
        assert r_abs_bad["passed"] is False and "Abstract" in r_abs_bad["sections_scanned"] and len(r_abs_bad["cross_section_drifts"]) >= 1 and len(r_abs_bad["ledger_mismatches"]) == 0

        # 6. Negative: erroneous = 0 inside LaTeX math ($...$) must NOT be exempted by bare $ or \
        zero_tex = tmp / "latex" / "zero_math.tex"
        zero_tex.write_text("\\section{Results}\nThe fitted parameter is $\\mathrm{gamma_k} = 0$ and $gamma_k = 0$.\n", encoding="utf-8")
        r_zero_bad = audit_consistency(zero_tex, ledger)
        assert r_zero_bad["passed"] is False and len(r_zero_bad["ledger_mismatches"]) >= 1, r_zero_bad

        # 7. Negative: secondary summary metric tamper, non-summary drift, cross-section masking, signed/sci-notation
        sec_tamper = tmp / "latex" / "sec_tamper.tex"
        sec_tamper.write_text("\\begin{abstract}\nBaseline error 12.1\\%, proposed error 9.99\\%.\n\\end{abstract}\n\\section{Results}\nBaseline error 12.1\\%, proposed error 3.8\\%.\n", encoding="utf-8")
        assert audit_consistency(sec_tamper)["passed"] is False
        body_drift = tmp / "latex" / "body_drift.tex"
        body_drift.write_text("\\section{Results}\nM4 NRMSE error is 3.8\\% vs baseline 12.1\\%.\n\\section{Discussion}\nM4 NRMSE error is 5.9\\% vs baseline 12.1\\%.\n", encoding="utf-8")
        assert audit_consistency(body_drift)["passed"] is False
        mask_md = tmp / "mask.md"
        mask_md.write_text("# Abstract\nNRMSE 9.99%\n# Results\nNRMSE 3.8%\nPorosity 9.99%\n", encoding="utf-8")
        assert audit_consistency(mask_md)["passed"] is False
        sci_ok = tmp / "sci_ok.md"
        sci_ok.write_text("# Results\ngamma_k = 4.2e-1\n", encoding="utf-8")
        assert audit_consistency(sci_ok, ledger)["passed"] is True
        for bad_line in ("gamma_k = -0.42", "gamma_k = 0.42e2"):
            p_bad = tmp / "sci_bad.md"
            p_bad.write_text(f"# Results\n{bad_line}\n", encoding="utf-8")
            assert audit_consistency(p_bad, ledger)["passed"] is False, bad_line
    print("[PASS] check_manuscript_consistency.py self-test (all positive/negative cases incl. signed/sci & masking)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Cross-section & ledger numeric consistency checker")
    p.add_argument("--manuscript", default="", help="Path to .md / .tex / .docx manuscript")
    p.add_argument("--ledger", default="", help="Optional frozen ledger.json path")
    p.add_argument("--self-test", action="store_true", help="Run built-in positive/negative self-tests")
    args = p.parse_args(argv)
    if args.self_test:
        return _run_self_test()
    if not args.manuscript:
        p.error("--manuscript is required unless --self-test is passed")
    res = audit_consistency(Path(args.manuscript), Path(args.ledger) if args.ledger else None)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
