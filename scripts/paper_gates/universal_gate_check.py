#!/usr/bin/env python3
"""Universal 0-to-Publish Fail-Closed Gate Checker (stdlib Python 3 only)."""
from __future__ import annotations
import argparse, json, pathlib, re, sys, tempfile
from decimal import Decimal
from typing import Any, Callable, Dict, List, Optional, Set, Tuple
_SCRIPT_DIR = str(pathlib.Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path: sys.path.insert(0, _SCRIPT_DIR)

from universal_gate_parsers import (  # noqa: E402
    decimal_close, find_substantive_section_indices, has_placeholder,
    is_placeholder_value, number_grounded, parse_checklist_table,
    strip_html_comments, strip_tex_comments, to_decimal, valid_reason,
)
from universal_gate_rules import (  # noqa: E402
    CANONICAL_ITEM_IDS, CORE_NON_WAIVABLE_ITEMS, ETHICS_ID_REQUIRED_CLASSES,
    ETHICS_REQUIRED_TRACKS, GATE_KEYS, QUANT_TRACKS, STAGE_ORDER, TRACK_SCHEMA,
    is_finite_number, is_strict_bool, read_json_dict,
    validate_ai_disclosure_and_verdict, validate_ai_log_text,
    validate_applicability_and_ethics, validate_citation,
)

_POLICY_PENDING_RE = re.compile(r"(?i)target\s+journal\s+ai\s+policy\s+checked(?:\s*\([^)]*\))?\*{0,2}\s*[:：]\s*`?pending`?\b")
_STATUS_LINE_RE = re.compile(r"(?im)^[ \t]*[-*]?[ \t]*\*{0,2}status\*{0,2}[ \t]*[:：][ \t]*`?([^\s`]+)`?[ \t]*\r?$")
_ETHICS_CLASS_LINE_RE = re.compile(r"(?im)^[ \t]*[-*]?[ \t]*\*{0,2}classification\*{0,2}[ \t]*[:：][ \t]*([^\r\n]*)")
_APPROVAL_ID_LINE_RE = re.compile(r"(?im)^[ \t]*[-*]?[ \t]*\*{0,2}approval[ \t]*/[ \t]*registration[ \t]+id\*{0,2}[ \t]*[:：][ \t]*([^\r\n]*)")
_PENDING_WORD_RE = re.compile(r"(?i)\b(?:tbd|pending|n/a|none|null)\b")
_APPROVAL_DENIAL_RE = re.compile(
    r"(?:(?<![A-Za-z])(?:not|no[\s\-_]+(?:approval|authori[sz]ation|irb|iacuc|id|permit|clearance|registration|waiver|exemption)|unapproved|unauthori[sz]ed|unregistered|uncertified|unverified|unsigned|incomplete|pending|awaiting|under[\s\-_]+review|in[\s\-_]+review|submitted[\s\-_]+only|to[\s\-_]+be[\s\-_]+[a-z]+|rejected|denied|refused|revoked|withdrawn|cancel(?:led|ed)|void(?:ed)?|suspended|terminated|lapsed|expired|invalid|draft|tba|placeholder|dummy|fake)(?![A-Za-z])|未批|未通过|待批|待审|审批中|未注册|拒绝|无效|撤回|取消|暂停|终止|过期)",
    re.IGNORECASE,
)


def _check_gate1_docs(paper_dir: pathlib.Path, state: Dict[str, Any], errors: List[str]) -> None:
    texts: Dict[str, str] = {}
    for doc in ("DAY0_INTAKE.md", "RESOURCE_PLAN.md", "PROPOSAL.md"):
        p = paper_dir / doc
        if not p.is_file():
            errors.append(f"Missing required Gate 1 document: {doc}"); continue
        vis = strip_html_comments(p.read_text(encoding="utf-8-sig", errors="replace"))
        texts[doc] = vis
        if len(vis.strip()) < 50:
            errors.append(f"Gate 1 document {doc} is empty or too short (<50 chars after stripping comments)")
        if has_placeholder(vis):
            errors.append(f"Gate 1 document {doc} contains unresolved placeholder (TBD/待填)")
    if "RESOURCE_PLAN.md" in texts:
        res, eth_cls = texts["RESOURCE_PLAN.md"], state.get("ethics_classification")
        statuses = _STATUS_LINE_RE.findall(res)
        if len(statuses) != 1 or statuses[0].lower() != "verified":
            errors.append("RESOURCE_PLAN.md must declare a single 'status: verified' (not draft) before Gate 1")
        cls_lines = _ETHICS_CLASS_LINE_RE.findall(res)
        if len(cls_lines) != 1:
            errors.append(f"RESOURCE_PLAN.md must declare a single 'Classification:' line (found {len(cls_lines)})")
        elif isinstance(eth_cls, str):
            parsed = re.sub(r"\s*(?:\([^)]*\)|（[^）]*）)\s*$", "", cls_lines[0]).strip().strip("`").strip().lower()
            if parsed != eth_cls.lower():
                errors.append(f"RESOURCE_PLAN.md ethics Classification '{parsed}' mismatches workflow_state '{eth_cls}'")
        if isinstance(eth_cls, str) and eth_cls in ETHICS_ID_REQUIRED_CLASSES:
            id_lines = _APPROVAL_ID_LINE_RE.findall(res)
            if len(id_lines) != 1:
                errors.append(f"RESOURCE_PLAN.md requires single 'Approval / Registration ID:' for ethics_classification='{eth_cls}'")
            else:
                aid = id_lines[0].strip().strip("`").strip()
                if is_placeholder_value(aid) or _PENDING_WORD_RE.search(aid) or _APPROVAL_DENIAL_RE.search(aid) or not re.search(r"\d", aid) or len(re.findall(r"[A-Za-z0-9]", aid)) < 3:
                    errors.append(f"RESOURCE_PLAN.md Approval / Registration ID '{aid}' is invalid/placeholder (>=3 alphanumeric chars incl. a digit, no denial phrases)")
    if "PROPOSAL.md" in texts:
        prop = texts["PROPOSAL.md"]
        if _POLICY_PENDING_RE.search(prop):
            errors.append("PROPOSAL.md still has Target Journal AI Policy Checked: pending")
        gap_idxs = find_substantive_section_indices(prop, r"(?:\bgap\b|缺口)", 15)
        kill_idxs = find_substantive_section_indices(prop, r"(?:kill\s*criteria|放弃线|止损线)", 15)
        if not kill_idxs: errors.append("PROPOSAL.md must contain non-empty Kill Criteria / 放弃线 section")
        if not gap_idxs: errors.append("PROPOSAL.md must contain non-empty literature Gap / 缺口 comparison")
        elif not any(g != k for g in gap_idxs for k in kill_idxs):
            errors.append("PROPOSAL.md must separate literature Gap and Kill Criteria into two distinct headings")


def _check_citations(paper_dir: pathlib.Path, errors: List[str]) -> None:
    data = read_json_dict(paper_dir / "citations_registry.json", errors)
    if data is None: return
    cites = data.get("citations")
    if not isinstance(cites, list) or len(cites) < 1:
        errors.append("citations_registry.json must contain a 'citations' list with >=1 verified citation"); return
    seen_ids: Set[str] = set()
    for idx, c in enumerate(cites):
        validate_citation(c, idx, errors, seen_ids)


def _check_evidence_gate2(paper_dir: pathlib.Path, track: str, errors: List[str]) -> Dict[str, Any]:
    ledger = read_json_dict(paper_dir / "ledger.json", errors)
    if ledger is None: return {}
    if ledger.get("track") != track:
        errors.append(f"ledger.json track '{ledger.get('track')}' mismatches workflow_state track '{track}'")
    applicable = ledger.get("applicable")
    if not is_strict_bool(applicable):
        errors.append("ledger.json 'applicable' must be strict boolean"); return {}
    if track in QUANT_TRACKS:
        if applicable is not True:
            errors.append(f"Quantitative track '{track}' requires ledger.json applicable=true"); return {}
        raw_m = ledger.get("metrics")
        if not isinstance(raw_m, dict) or not raw_m:
            errors.append("Quantitative ledger.json must contain non-empty 'metrics' object at gate2+"); return {}
        clean: Dict[str, Any] = {}
        for k, entry in raw_m.items():
            val = entry.get("value") if isinstance(entry, dict) else entry
            if is_finite_number(val): clean[k] = val
            else: errors.append(f"ledger.json metric '{k}' must be a finite numeric value (got {val!r})")
        return clean
    if applicable is not False: errors.append(f"Non-quantitative track '{track}' requires ledger.json applicable=false")
    if not valid_reason(ledger.get("na_reason")): errors.append("Non-quantitative ledger.json requires justified 'na_reason' (>=8 chars)")
    audit = paper_dir / "evidence" / "audit_trail.md"
    if not audit.is_file():
        errors.append(f"Non-quantitative track '{track}' requires evidence/audit_trail.md at gate2+"); return {}
    vis = strip_html_comments(audit.read_text(encoding="utf-8-sig", errors="replace"))
    if len(vis.strip()) <= 80: errors.append("evidence/audit_trail.md must exceed 80 chars at gate2+")
    if has_placeholder(vis): errors.append("evidence/audit_trail.md still contains placeholder (TBD/待填)")
    if not find_substantive_section_indices(vis, r"(?:audit\s+record|审计记录)", 30):
        errors.append("evidence/audit_trail.md must contain '## Audit Record' (or '## 审计记录') with >=30 substantive chars")
    return {}


def _check_manuscript_files(paper_dir: pathlib.Path, stem: str, label: str, errors: List[str]) -> List[Tuple[str, str]]:
    ms_dir = paper_dir / "manuscript"
    found = [p for p in (ms_dir / f"{stem}.md", ms_dir / f"{stem}.tex") if p.is_file()]
    if not found:
        errors.append(f"Missing required {label}: manuscript/{stem}.md or manuscript/{stem}.tex"); return []
    checked: List[Tuple[str, str]] = []
    for p in found:
        vis, rel = strip_html_comments(p.read_text(encoding="utf-8-sig", errors="replace")), f"manuscript/{p.name}"
        if p.suffix.lower() == ".tex":
            vis = strip_tex_comments(vis)
        if len(vis.strip()) <= 100: errors.append(f"{label} file {rel} must exceed 100 chars (after stripping comments)")
        if has_placeholder(vis): errors.append(f"{label} file {rel} still contains placeholder (TBD/待填)")
        checked.append((rel, vis))
    return checked


def _check_numeric_grounding(ms_text: str, metrics: Dict[str, Any], errors: List[str], filename: str) -> None:
    bound_keys: Set[str] = set()
    for pat in (r"\{\{ledger:([A-Za-z0-9_.\-]+)\}\}", r"\\ledgerval\{([A-Za-z0-9_.\-]+)\}"):
        for m in re.finditer(pat, ms_text):
            k = m.group(1)
            if k not in metrics: errors.append(f"{filename} references unknown ledger key '{k}'")
            else: bound_keys.add(k)
    for pat in (r"\{\{claim:([A-Za-z0-9_.\-]+)=([^}]+)\}\}", r"\[\[ledger:([A-Za-z0-9_.\-]+)=([^\]]+)\]\]"):
        for m in re.finditer(pat, ms_text):
            key, raw_val = m.group(1), m.group(2).strip()
            if key not in metrics:
                errors.append(f"Claim marker in {filename} references unknown ledger key '{key}'"); continue
            lv, claimed = to_decimal(metrics[key]), to_decimal(raw_val)
            ok = lv is not None and claimed is not None and decimal_close(claimed, lv, Decimal("1e-4"))
            if ok: bound_keys.add(key)
            else: errors.append(f"Numeric claim mismatch for '{key}' in {filename}: ledger={metrics[key]} vs manuscript={raw_val}")
    plain_text = re.sub(r"\{\{(?:ledger|claim):[^}]+\}\}|\\ledgerval\{[^}]+\}|\[\[ledger:[^\]]+\]\]", " ", ms_text)
    for key, val in metrics.items():
        if key not in bound_keys and not number_grounded(val, plain_text):
            errors.append(f"Ledger metric '{key}' (value={val}) not grounded with exact numeric boundaries in {filename}")


def _check_gate4_submission(paper_dir: pathlib.Path, track: str, ai_log: Optional[Dict[str, Any]], errors: List[str]) -> None:
    chk_path = paper_dir / "SUBMISSION_CHECKLIST.md"
    if not chk_path.is_file():
        errors.append("Missing required Gate 4 document: SUBMISSION_CHECKLIST.md"); return
    raw_txt = chk_path.read_text(encoding="utf-8-sig", errors="replace")
    validate_ai_disclosure_and_verdict(raw_txt, ai_log, errors)
    seen = parse_checklist_table(strip_html_comments(raw_txt), errors)
    if seen is None: return
    missing_ids = sorted(CANONICAL_ITEM_IDS - set(seen))
    if missing_ids: errors.append(f"Gate 4 blocked: missing canonical checklist item(s): {missing_ids}")
    for iid, (st, dn, rs) in seen.items():
        if st not in {"required", "conditional", "na"}: errors.append(f"Checklist item '{iid}' has invalid status '{st}'")
        if dn not in {"true", "false"}: errors.append(f"Checklist item '{iid}' has invalid done flag '{dn}'")
        if iid in CORE_NON_WAIVABLE_ITEMS and st != "required":
            errors.append(f"Core non-waivable checklist item '{iid}' must have status='required' (got '{st}')")
        if iid == "ethics_statement" and track in ETHICS_REQUIRED_TRACKS and st != "required":
            errors.append(f"Track '{track}' requires 'ethics_statement' status='required' (got '{st}')")
        if st in {"required", "conditional"} and dn != "true":
            errors.append(f"Gate 4 blocked: {st} checklist item '{iid}' is not done (mark done=true or na with reason)")
        if st == "na" and not valid_reason(rs):
            errors.append(f"Gate 4 blocked: checklist item '{iid}' marked N/A without valid reason (>=8 chars)")


def check_paper(paper_dir: pathlib.Path, stage: str = "gate4") -> Tuple[bool, List[str]]:
    errors: List[str] = []
    if stage not in STAGE_ORDER: return False, [f"Invalid stage '{stage}'"]
    s_idx = STAGE_ORDER.index(stage)
    state = read_json_dict(paper_dir / "workflow_state.json", errors)
    if state is None: return False, errors
    track = validate_applicability_and_ethics(state, errors)
    pol = state.get("journal_ai_policy_checked")
    if not (is_strict_bool(pol) and pol is True):
        errors.append("workflow_state.json 'journal_ai_policy_checked' must be strict boolean true before Gate 1")
    gates = state.get("gates")
    if not isinstance(gates, dict):
        errors.append("workflow_state.json 'gates' must be an object")
    else:
        for prev in STAGE_ORDER[:s_idx]:
            gobj = gates.get(GATE_KEYS[prev])
            if not isinstance(gobj, dict) or gobj.get("status") != "passed":
                errors.append(f"Prerequisite gate '{GATE_KEYS[prev]}' is not passed (required before '{stage}')")
    _check_gate1_docs(paper_dir, state, errors)
    ai_p = paper_dir / "AI_USE_LOG.md"
    ai_log = validate_ai_log_text(ai_p.read_text(encoding="utf-8-sig", errors="replace"), errors) if ai_p.is_file() else (errors.append("Missing required document: AI_USE_LOG.md") or None)
    _check_citations(paper_dir, errors)
    metrics = _check_evidence_gate2(paper_dir, track, errors) if (s_idx >= 1 and track is not None) else {}
    if s_idx >= 2: _check_manuscript_files(paper_dir, "draft_native", "native manuscript", errors)
    if s_idx >= 3:
        main_files = _check_manuscript_files(paper_dir, "main", "target-language manuscript", errors)
        if track in QUANT_TRACKS and metrics:
            for fname, vis_txt in main_files: _check_numeric_grounding(vis_txt, metrics, errors, fname)
    if s_idx >= 4 and track is not None: _check_gate4_submission(paper_dir, track, ai_log, errors)
    return len(errors) == 0, errors


def _patch_json(path: pathlib.Path, fn: Callable[[Dict[str, Any]], Any]) -> None:
    obj = json.loads(path.read_text(encoding="utf-8-sig")); fn(obj)
    path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")


def _replace_block(path: pathlib.Path, tag: str, payload: Dict[str, Any]) -> None:
    txt = path.read_text(encoding="utf-8-sig")
    repl = f"<!-- {tag}\n{json.dumps(payload, ensure_ascii=False)}\n-->"
    path.write_text(re.sub(rf"<!--\s*{tag}.*?-->", lambda _m: repl, txt, flags=re.DOTALL), encoding="utf-8")


def _make_fixture(root: pathlib.Path, track: str, init_mod: Any) -> pathlib.Path:
    p = init_mod.scaffold_project(root / track, track, f"Sample {track}", lang="zh", target_lang="en")
    eth_cls = TRACK_SCHEMA[track]["default_ethics"]
    aid = "- **Approval / Registration ID**: `IRB-2026-001`\n" if eth_cls in ETHICS_ID_REQUIRED_CLASSES else ""
    (p / "DAY0_INTAKE.md").write_text("# Day 0\nBackground: engineering lab with 20 samples, 6 months budget, target Q1 journal, risk controlled.\n", encoding="utf-8")
    (p / "RESOURCE_PLAN.md").write_text(f"# Resource Plan\n- **Status**: `verified`\n- **Classification**: `{eth_cls}`\n{aid}Primary dataset licensed via institutional repo; fallback verified; compliance logged.\n", encoding="utf-8")
    (p / "PROPOSAL.md").write_text("# Proposal\n## Literature Gap\nExisting baselines diverge above threshold; our formulation closes this 14% gap.\n## Kill Criteria\n1. Abort if pilot drift exceeds 2% across 3 repeated setups.\n", encoding="utf-8")
    _patch_json(p / "workflow_state.json", lambda s: (s.__setitem__("journal_ai_policy_checked", True), [s["gates"][g].__setitem__("status", "passed") for g in ("gate1", "gate2", "gate3a", "gate3b")]))
    if track in QUANT_TRACKS:
        _patch_json(p / "ledger.json", lambda d: d.__setitem__("metrics", {"primary_metric": {"value": 92.4, "unit": "%"}}))
        ms = "This comprehensive target manuscript evaluates the proposed method across all benchmarks and achieves 92.40 ± 0.15% accuracy {{claim:primary_metric=92.4}} with {{ledger:primary_metric}} verified against raw logs.\n"
    else:
        (p / "evidence" / "audit_trail.md").write_text("# Audit Trail\n## Audit Record\nComplete proof dependency DAG and independent dual-coder / primary-source archival collation verified across all lemmas and primary folios with zero unresolved gaps.\n", encoding="utf-8")
        ms = "Theorem 1 and all interpretive claims follow rigorously from Lemma 1, verified primary archival folios, and documented dual-coding triangulation across every source corpus.\n"
    (p / "manuscript" / "draft_native.md").write_text("中文母语初稿逻辑完整：本研究通过严格对照与复核建立核心结论，所有步骤、边界条件与局限均已逐项核对确认无误，满足母语拍板要求。\n" * 2, encoding="utf-8")
    (p / "manuscript" / "main.md").write_text(ms, encoding="utf-8")
    cites = [
        {"id": "r1", "credential_type": "isbn", "credential_value": "978-0-521-88068-8", "pages": "pp. 41-55", "verified_by": "worldcat", "quote_checked": True, "is_preprint": False},
        {"id": "r2", "credential_type": "archive_id", "credential_value": "Archive: Bodleian Library / Call: MS-LAT-1420", "verified_by": "catalog", "quote_checked": True, "is_preprint": False},
    ] if track not in QUANT_TRACKS else [
        {"id": "r1", "credential_type": "doi", "credential_value": "10.1038/s41586-020-2649-2", "verified_by": "crossref", "quote_checked": True, "is_preprint": False},
        {"id": "r2", "credential_type": "standard_id", "credential_value": "ASME V&V 10", "year": 2019, "verified_by": "asme_cat", "quote_checked": True, "is_preprint": False},
        {"id": "r3", "credential_type": "official_url", "credential_value": "https://example.org/policy/v1", "accessed_date": "2026-12-01", "verified_by": "manual_http", "quote_checked": True, "is_preprint": False},
        {"id": "r4", "credential_type": "doi", "credential_value": "10.48550/arXiv.2401.12345", "verified_by": "arxiv", "quote_checked": True, "is_preprint": True, "role": "journal_permitted_preprint", "journal_policy_url": "https://nature.com/policies/preprints"},
        {"id": "r5", "credential_type": "pmid", "credential_value": "38123456", "verified_by": "pubmed", "quote_checked": True, "is_preprint": False},
    ]
    (p / "citations_registry.json").write_text(json.dumps({"schema_version": "2.1", "citations": cites}), encoding="utf-8")
    _replace_block(p / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding", "analysis"], "tools": ["Claude-3.7"]})
    _replace_block(p / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding", "analysis"], "statement": "Claude assisted with coding and analysis; no AI was used to generate or fabricate experimental data."})
    _replace_block(p / "SUBMISSION_CHECKLIST.md", "REDTEAM_VERDICT_JSON", {"reviewer_context_isolated": True, "fatal_p0": 0, "unwaived_major_p1": 0, "minor_nit": 1})
    (p / "SUBMISSION_CHECKLIST.md").write_text(re.sub(r"\|\s*(required|conditional)\s*\|\s*false\s*\|", r"| \1 | true |", (p / "SUBMISSION_CHECKLIST.md").read_text(encoding="utf-8-sig")), encoding="utf-8")
    return p


def run_self_test() -> int:
    import universal_paper_init as init_mod
    checks, fixtures = 0, 0
    def expect(cond: bool, msg: str) -> None:
        nonlocal checks; checks += 1
        if not cond: raise RuntimeError(f"Self-test failure: {msg}")
    def fail_has(p: pathlib.Path, stage: str, needles: Tuple[str, ...], tag: str) -> None:
        nonlocal fixtures; fixtures += 1
        ok, errs = check_paper(p, stage)
        expect(not ok and all(any(n in e for e in errs) for n in needles), f"{tag}: missing {needles} in {errs}")

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        p_g1 = _make_fixture(root / "pos_g1", "A1", init_mod)
        (p_g1 / "SUBMISSION_CHECKLIST.md").unlink(); (p_g1 / "manuscript" / "main.md").unlink()
        (p_g1 / "ledger.json").write_text('{"track": "A1", "applicable": true, "metrics": {}}', encoding="utf-8")
        fixtures += 1; expect(check_paper(p_g1, "gate1")[0], "stage-isolated gate1 failed")
        for tr in ("A1", "E_THEORY", "D_QUAL", "C_RCT", "D_REVIEW"):
            fixtures += 1; p_ok = _make_fixture(root / f"pos_{tr}", tr, init_mod)
            expect(check_paper(p_ok, "gate3b")[0] and check_paper(p_ok, "gate4")[0], f"{tr} failed: {check_paper(p_ok, 'gate4')}")
        # Positive: dedicated per-format math assertions, big int 10**309, escaped \%, compound/ZH AI
        for val, snippet, lbl in (
            (5e-7, "Value 5 × 10⁻⁷.", "unicode-sup"), (5e-7, "Value 5 \\cdot 10 ^{-7}.", "spaced-cdot"),
            (1e-7, "Floor 10 ^{-7}.", "spaced-pow"), (-5, "Shift $- 5$.", "spaced-minus"),
            (-5, "Shift $− 5$.", "spaced-uminus"), (0.003, "Result p = .003.", "apa-dot"),
            (92.4, strip_tex_comments("Acc 92.40\\% % 88.8\n"), "tex-pct"), (10**309, "Scale 10^{309}.", "bigint-309"),
        ):
            expect(number_grounded(val, snippet), f"math positive failed: {lbl}")
        expect(not number_grounded(88.8, strip_tex_comments("Acc 92.40\\% % 88.8\n")), "tex comment leaked")
        expect(not number_grounded(5, "5 \\cdot 10 ^{-7}") and not number_grounded(10, "5 \\cdot 10 ^{-7}"), "spaced cdot split")
        expect(not number_grounded(0, "Floor 1e-400 and 5 × 10⁻⁴⁰⁰."), "1e-400 underflowed to 0")
        p_m = _make_fixture(root / "pos_math", "A1", init_mod)
        _patch_json(p_m / "ledger.json", lambda d: d.__setitem__("metrics", {"m1": 5e-7, "m5": 92.4, "m6": 42.1, "z0": 0.0, "big": 10**309}))
        (p_m / "manuscript" / "main.md").write_text("Benchmarks yield 5 \\cdot 10 ^{-7}, 0^{-1} safe, \\ledgerval{m5}, {{ledger:m6}}, {{claim:z0=0}}, and 10^{309} verified across independent trials.\n", encoding="utf-8-sig")
        for st_ok in ("We used AI for coding but did not use AI to generate data.", "本研究使用 AI 辅助编码且未使用 AI 生成数据。"):
            _replace_block(p_m / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding"], "tools": ["Claude-3.7"]})
            _replace_block(p_m / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding"], "statement": st_ok})
            fixtures += 1; expect(check_paper(p_m, "gate4")[0], f"pos compound AI failed: {st_ok} -> {check_paper(p_m, 'gate4')}")
        # Neg P0-3 + New P0 (.tex comment bypass): HTML & TeX comment bypasses + merged Gap/Kill heading
        p_c = _make_fixture(root / "neg_comment", "A1", init_mod)
        (p_c / "DAY0_INTAKE.md").write_text("# Day 0\n<!-- " + ("x" * 120) + "\n", encoding="utf-8")
        (p_c / "RESOURCE_PLAN.md").write_text("# Res\n<!-- status: verified -->\nLong enough non-placeholder text describing institutional resources and fallbacks cleanly.\n", encoding="utf-8")
        (p_c / "PROPOSAL.md").write_text("# Prop\n## Literature Gap and Kill Criteria\nCombined single heading trying to satisfy both literature gap and abort rules with sufficient text.\n", encoding="utf-8")
        (p_c / "manuscript" / "main.md").write_text("Long prose manuscript without actual metric values present in visible text anywhere at all <!-- 92.4 --> plus extra sentences to exceed length.\n", encoding="utf-8")
        (p_c / "manuscript" / "main.tex").write_text("% \\ledgerval{primary_metric}\n% 92.4\nTarget LaTeX prose exceeds one hundred characters cleanly with 12.5\\% note but omits the primary metric.\n", encoding="utf-8")
        (p_c / "SUBMISSION_CHECKLIST.md").write_text((p_c / "SUBMISSION_CHECKLIST.md").read_text(encoding="utf-8-sig").replace("| cover_letter | required | true |", "<!-- | cover_letter | required | true | -->").replace("| credit_statement | required | true |", "|| credit_statement | required | true |"), encoding="utf-8")
        fail_has(p_c, "gate4", ("DAY0_INTAKE.md", "status: verified", "Classification:", "two distinct headings", "main.md", "main.tex", "missing canonical", "Malformed checklist row"), "P0-3-comments-pipe")
        # Neg P0-1/P0-2/P1-1/P1-4: 1e-400 vs 0, 0^-1 no-ground, dual .md+.tex per-file check
        p_n = _make_fixture(root / "neg_num", "A1", init_mod)
        _patch_json(p_n / "ledger.json", lambda d: d.__setitem__("metrics", {"1": 92.4, "n": 1, "a": 5, "b": 10, "tiny": 1e-13, "z": 0.0}))
        (p_n / "manuscript" / "main.md").write_text("Contains {{ledger:1}}, 5 \\cdot 10 ^{-7}, $- 5$, 0^-1, {{claim:tiny=0}}, {{claim:z=1e-400}}, plus sufficient prose text for length validation.\n", encoding="utf-8")
        fail_has(p_n, "gate3b", ("metric 'n'", "metric 'a'", "metric 'b'", "mismatch for 'tiny'", "mismatch for 'z'"), "P0-1/2-num-keyleak")
        expect(not number_grounded(0.0, "0^-1 and 0^{-2}"), "0^-1 / 0^{-2} must not crash or ground 0")
        p_d = _make_fixture(root / "neg_dual", "A1", init_mod)
        (p_d / "manuscript" / "draft_native.tex").write_text("short", encoding="utf-8")
        (p_d / "manuscript" / "main.tex").write_text("Target LaTeX file exceeds one hundred characters easily but omits every single quantitative ledger metric from its rendered body.\n", encoding="utf-8")
        fail_has(p_d, "gate3b", ("manuscript/draft_native.tex", "manuscript/main.tex"), "P1-4-dual-ms")
        # Neg P0-4/Nits 2,4 & P0-5: audit_trail stripped TBD + 90 '@', D_QUAL/D_REVIEW, RESOURCE_PLAN missing Classification / newline Approval ID
        p_aud = _make_fixture(root / "neg_aud", "E_THEORY", init_mod)
        raw_aud = init_mod.scaffold_project(root / "tmp_aud", "E_THEORY", "T", "zh", "en") / "evidence" / "audit_trail.md"
        (p_aud / "evidence" / "audit_trail.md").write_text(raw_aud.read_text(encoding="utf-8-sig").replace("TBD", ""), encoding="utf-8")
        fail_has(p_aud, "gate2", ("Audit Record",), "P0-4-audit-tbd")
        (p_aud / "evidence" / "audit_trail.md").write_text("# Audit\n## Audit Record\n" + ("@" * 90) + "\n", encoding="utf-8")
        fail_has(p_aud, "gate2", ("Audit Record",), "P0-4-audit-at")
        for tr_b, fn_b, ndl, tag_b in (
            ("D_QUAL", lambda s: s["applicability"]["proof_or_archival_chain"].__setitem__("status", "conditional"), ("proof_or_archival_chain",), "Nit2-D_QUAL"),
            ("D_REVIEW", lambda s: s.__setitem__("ethics_classification", "irb_approved"), ("D_REVIEW",), "Nit4-D_REVIEW"),
        ):
            pb = _make_fixture(root / f"neg_{tr_b}", tr_b, init_mod); _patch_json(pb / "workflow_state.json", fn_b); fail_has(pb, "gate1", ndl, tag_b)
        p_eth = _make_fixture(root / "neg_eth", "C_RCT", init_mod)
        (p_eth / "RESOURCE_PLAN.md").write_text("# Res\n- **Status**: `verified`\n- **Approval / Registration ID**: \nPrimary clinical resource plan verified with institutional fallback.\n", encoding="utf-8")
        fail_has(p_eth, "gate1", ("Classification:", "Approval / Registration ID"), "P0-5-ethics")
        # Neg P0-6/7/8/P1-3: passive no-AI, compound blanket no-AI, year-dot used=false, adjective trailing only, punctuation tools
        p_ai = _make_fixture(root / "neg_ai", "A1", init_mod)
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding"], "tools": ["---"]})
        _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding"], "statement": "We used ChatGPT for English language editing only. AI was not used in this study."})
        fail_has(p_ai, "gate4", ("placeholder/invalid value", "language/editing only", "blanket no-AI"), "P0-6/8-ai")
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding"], "tools": ["ChatGPT-4o"]})
        _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding"], "statement": "We used ChatGPT for coding, and no AI was used in this study at all."})
        fail_has(p_ai, "gate4", ("blanket no-AI",), "P0-6-compound-blanket")
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": False, "categories": [], "tools": []})
        for stmt_f, tag_f in (("No AI was used for editing in 2025. We used ChatGPT for coding.", "P0-7-year-dot"), ("We used ChatGPT for coding and we used no AI to generate data.", "P0-5-and-split-false"), ("AI has not been used for analysis and we used ChatGPT for coding.", "P0-1-neg-then-pos"), ("We did not use AI for analysis and we then used ChatGPT for coding.", "R3-and-then"), ("We use AI for coding.", "R3-present-use"), ("AI is being used for coding.", "R2-is-being-used"), ("AI was subsequently used for coding.", "R4-subsequently")):
            _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": [], "statement": stmt_f}); fail_has(p_ai, "gate4", ("used=false but statement claims AI usage",), tag_f)
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding"], "tools": ["ChatGPT-4o"]})
        for stmt_ok, tag_ok in (("We used ChatGPT for coding and we used no AI to generate data.", "P1-3-and-split-true"), ("We used ChatGPT for coding and did not use AI for analysis.", "P1-and-did-not-true"), ("We used ChatGPT for coding and did not use AI for translation.", "R2-P1-translation"), ("We used ChatGPT for coding and did not use AI for grammar checking.", "R3-P1-grammar")):
            _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding"], "statement": stmt_ok}); expect(check_paper(p_ai, "gate4")[0], tag_ok)
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["coding", "editing"], "tools": ["ChatGPT-4o"]})
        _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding", "editing"], "statement": "We used ChatGPT for English language editing and coding only."})
        expect(check_paper(p_ai, "gate4")[0], "P1-2-combo-only-true")
        for stmt_p, tag_p in (("AI has not been used.", "Nit1-has-not-been"), ("No artificial intelligence was used.", "Nit1-no-ai-was")):
            _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["coding", "editing"], "statement": stmt_p}); fail_has(p_ai, "gate4", ("blanket no-AI",), tag_p)
        _replace_block(p_ai / "AI_USE_LOG.md", "AI_USE_LOG_JSON", {"used": True, "categories": ["editing", "drafting"], "tools": ["ChatGPT-4o"]})
        for stmt_c, tag_c in (("We used ChatGPT for editing. AI was not used for editing.", "P0-4-self-contradict"), ("We used ChatGPT for editing. We did not use AI to draft the manuscript.", "P0-3-verb-draft"), ("We used ChatGPT for editing. We didn't employ AI to draft the manuscript.", "R3-didnt-employ")):
            _replace_block(p_ai / "SUBMISSION_CHECKLIST.md", "AI_DISCLOSURE_JSON", {"disclosed_categories": ["editing", "drafting"], "statement": stmt_c}); fail_has(p_ai, "gate4", ("CONTRADICTORY AI DISCLOSURE",), tag_c)
        p_dec = _make_fixture(root / "neg_dec", "C_RCT", init_mod)
        for bad_aid in ("NOT-YET-AUTHORIZED-2025", "IRB-2025-CANCELLED"):
            (p_dec / "RESOURCE_PLAN.md").write_text(f"# Plan\n- **Status**: `verified`\n- **Classification**: `irb_approved`\n- **Approval / Registration ID**: `{bad_aid}`\nDetails verified.\n", encoding="utf-8")
            fail_has(p_dec, "gate1", ("Approval / Registration ID",), f"P0-6-{bad_aid}")
        (p_dec / "ledger.json").write_text('{"track":"C_RCT","applicable":true,"metrics":{"tiny":1e-400,"huge":1e309}}', encoding="utf-8")
        (p_dec / "manuscript" / "main.md").write_text("Long manuscript reporting 0 and 1e-9999999 without true tiny or huge metrics verified across benchmark runs.\n", encoding="utf-8")
        expect(not number_grounded(0, "1e-9999999") and not number_grounded(0, "１e-9999999") and not number_grounded(Decimal("1.4e-1000026"), "1e-1000026") and number_grounded(Decimal("1e309"), "1e309") and not number_grounded(1, "－1") and number_grounded(-1, "－1") and not number_grounded(12, "12\u202f000") and number_grounded(12000, "12\u202f000"), "P0-4/5/R2-decimal")
        fail_has(p_dec, "gate3b", ("'tiny'", "'huge'"), "P0-1/P1-1-json-decimal")
        # Neg P0-9/P1-2/Codex Nit-1 & Nit-2: URL-encoded preprints (per-prefix), punctuation cite, zero PMID, top+nested dup JSON
        p_cit = _make_fixture(root / "neg_cit", "A1", init_mod)
        bad_c = [
            {"id": "-", "credential_type": "pmid", "credential_value": "00000", "verified_by": "...", "quote_checked": True},
            {"id": "pre_rs", "credential_type": "doi", "credential_value": "10.21203/rs.3.rs-12345/v1", "verified_by": "crossref", "quote_checked": True, "is_preprint": False},
            {"id": "pre_psy", "credential_type": "doi", "credential_value": "10.31234/osf.io/abcde", "verified_by": "osf", "quote_checked": True, "is_preprint": False},
            {"id": "pre_enc1", "credential_type": "official_url", "credential_value": "https://doi.org/10.110%31/2024.01.01", "accessed_date": "2026-12-01", "verified_by": "web", "quote_checked": True, "is_preprint": False},
            {"id": "pre_enc2", "credential_type": "official_url", "credential_value": "https://doi.org/10.110%2531/2024.01.02", "accessed_date": "2026-12-01", "verified_by": "web", "quote_checked": True, "is_preprint": False},
        ]
        (p_cit / "citations_registry.json").write_text(json.dumps({"citations": bad_c}), encoding="utf-8")
        fail_has(p_cit, "gate1", ("alphanumeric/CJK string 'id'", "invalid PMID", "verified_by", "'pre_rs' preprint", "'pre_psy' preprint", "'pre_enc1' preprint", "'pre_enc2' preprint"), "P0-9/Nit2-cites")
        p_dup = _make_fixture(root / "neg_dup", "A1", init_mod)
        (p_dup / "ledger.json").write_text('{"track": "A1", "track": "A1", "applicable": true, "metrics": {"m": 1}}', encoding="utf-8")
        fail_has(p_dup, "gate2", ("Duplicate JSON key",), "Nit1-top-dup")
        (p_dup / "ledger.json").write_text('{"track": "A1", "applicable": true, "metrics": {"m": 1, "m": 2}}', encoding="utf-8")
        fail_has(p_dup, "gate2", ("Duplicate JSON key",), "Nit1-nested-dup")
    print(f"SELF-TEST PASS: universal_gate_check.py verified {fixtures} fixtures ({checks} checks).")
    return 0


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Universal 0-to-Publish Fail-Closed Gate Checker")
    parser.add_argument("--self-test", action="store_true", help="Run built-in positive & negative self-tests")
    p_chk = parser.add_subparsers(dest="cmd").add_parser("check", help="Validate a paper workspace up to the specified gate")
    p_chk.add_argument("--dir", required=True, dest="paper_dir")
    p_chk.add_argument("--stage", default="gate4", choices=STAGE_ORDER)
    args = parser.parse_args(argv)
    if args.self_test: return run_self_test()
    if args.cmd == "check":
        ok, errs = check_paper(pathlib.Path(args.paper_dir), args.stage)
        print(f"PASS [{args.stage}]: All deterministic gate checks passed for {args.paper_dir}" if ok else f"FAIL [{args.stage}]: {len(errs)} violation(s) found:\n" + "\n".join(f"  - {e}" for e in errs))
        return 0 if ok else 1
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
