#!/usr/bin/env python3
"""Canonical Fail-Closed Gate Rules & Validators (stdlib Python 3 only)."""

from __future__ import annotations

import datetime as dt, json, math, pathlib, re, urllib.parse
from decimal import Decimal
from typing import Any, Dict, List, Optional, Set, Tuple

from universal_gate_parsers import (
    check_ai_statement_consistency, has_placeholder, has_substantive_chars,
    is_placeholder_value, number_grounded, strip_html_comments, valid_reason,
)

STAGE_ORDER: Tuple[str, ...] = ("gate1", "gate2", "gate3a", "gate3b", "gate4")
GATE_KEYS: Dict[str, str] = {"gate1": "gate1", "gate2": "gate2", "gate3a": "gate3a", "gate3b": "gate3b", "gate4": "gate4_submission"}
QUANT_TRACKS = frozenset({"A1", "A2", "B_ML", "B_SYS", "C_WET", "C_RCT", "C_OBS", "D_QUANT", "D_REVIEW"})
NON_QUANT_TRACKS = frozenset({"D_QUAL", "E_THEORY"})
VALID_ETHICS = frozenset({"irb_approved", "iacuc_approved", "exempt_certified", "public_deidentified_licensed", "na"})
ETHICS_REQUIRED_TRACKS = frozenset({"C_RCT", "C_WET", "C_OBS", "D_QUAL"})
ETHICS_ID_REQUIRED_CLASSES = frozenset({"irb_approved", "iacuc_approved", "exempt_certified"})
TRACK_ETHICS_ALLOWED: Dict[str, frozenset[str]] = {
    "C_RCT": frozenset({"irb_approved"}),
    "C_WET": frozenset({"irb_approved", "iacuc_approved"}),
    "C_OBS": frozenset({"irb_approved", "exempt_certified", "public_deidentified_licensed"}),
    "D_QUAL": frozenset({"irb_approved", "exempt_certified"}),
    "D_QUANT": frozenset({"irb_approved", "exempt_certified", "public_deidentified_licensed", "na"}),
    "D_REVIEW": frozenset({"exempt_certified", "public_deidentified_licensed", "na"}),
}
VALID_AI_CATEGORIES = frozenset({"literature", "design", "coding", "analysis", "plotting", "drafting", "editing", "translation", "formatting"})
NON_EDITING_AI_CATEGORIES = frozenset({"coding", "analysis", "drafting", "plotting", "design", "literature", "translation"})

DOI_PLACEHOLDER_RE = re.compile(r"(?:\bTBD\b|\bXXXX\b|\bFAKE\b|\bEXAMPLE\b|^10\.1234/)", re.IGNORECASE)
LANG_TAG_RE = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}$")
DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
PMID_RE = re.compile(r"^[1-9]\d{0,9}$")
ISBN_RE = re.compile(r"^(?:97[89][-\s]?)?(?:\d[-\s]?){9}[\dXx]$")
STANDARD_RE = re.compile(r"^(?:ISO|IEC|ASTM|ASME|GB/T|GB|DIN|IEEE|RFC|EN)\s+(?=[A-Z0-9&.\-:\s]*\d)[A-Z0-9&.\-:\s]+[A-Z0-9]$")
HTTPS_URL_RE = re.compile(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?:/[^\s]*)?$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ARCHIVE_COMBINED_RE = re.compile(r"^Archive\s*:\s*(.+?)\s*/\s*Call\s*:\s*(.+)$", re.IGNORECASE)
PREPRINT_HINT_RE = re.compile(
    r"(arxiv|biorxiv|medrxiv|chemrxiv|psyarxiv|socarxiv|eartharxiv|techrxiv|ssrn|zenodo|researchsquare|preprints\.org|osf\.io|"
    r"10\.48550/|10\.1101/|10\.2139/ssrn|10\.5281/zenodo|10\.21203/|10\.31234/|10\.31219/|10\.31235/|10\.20944/|10\.36227/|10\.26434/|10\.31222/)",
    re.IGNORECASE,
)

# Canonical 12-item submission checklist: (item_id, default_status, default_reason)
CANONICAL_SUBMISSION_ITEMS: Tuple[Tuple[str, str, str], ...] = (
    ("manuscript_final", "required", "Compiled target-language manuscript with zero broken refs"),
    ("figures_tables", "conditional", "High-res figures and editable tables; mark na with reason if pure text"),
    ("supplementary_materials", "conditional", "Extended proofs, appendix tables, or multimedia; mark na with reason if unused"),
    ("citations_verified", "required", "All citations verified with valid credentials and quote_checked=true"),
    ("ai_disclosure", "required", "Truthful itemized AI disclosure matching AI_USE_LOG.md"),
    ("credit_statement", "required", "CRediT contributor roles assigned per author"),
    ("competing_interests", "required", "Declaration of competing interests completed"),
    ("data_code_availability", "required", "Open repository DOI or controlled-access statement + synthetic sample"),
    ("ethics_statement", "conditional", "Ethics/IRB/IACUC approval, exemption, or documented N/A statement"),
    ("cover_letter", "required", "Three-paragraph cover letter with exact journal and editor name"),
    ("highlights_graphical_abstract", "conditional", "Required only if requested by target journal"),
    ("anonymization", "conditional", "Required for double-blind journals; mark na for single-blind/open review"),
)
CANONICAL_ITEM_IDS = frozenset(item[0] for item in CANONICAL_SUBMISSION_ITEMS)
CORE_NON_WAIVABLE_ITEMS = frozenset({
    "manuscript_final", "citations_verified", "ai_disclosure", "credit_statement",
    "competing_interests", "data_code_availability", "cover_letter",
})

_APP_KEYS = ("ledger_numeric", "blind_test", "multi_seed", "ethics_and_prereg", "proof_or_archival_chain")


def _mk_track(name: str, guide: str, eth: str, eth_rs: str, specs: Tuple[Tuple[str, str], ...]) -> Dict[str, Any]:
    return {"name": name, "guideline": guide, "default_ethics": eth, "default_ethics_reason": eth_rs, "applicability": dict(zip(_APP_KEYS, specs))}


TRACK_SCHEMA: Dict[str, Dict[str, Any]] = {
    "A1": _mk_track("Engineering & Physical Experimental Science", "GUM / ISO / ASTM / ASME V&V",
        "na", "Inert physical/engineering testing without human or animal subjects",
        (("required", ""), ("required", ""), ("na", "Physical setup uses independent repeats rather than ML seeds"),
         ("na", "Inert physical/engineering testing without human or animal subjects"), ("na", "Empirical physical experimental design"))),
    "A2": _mk_track("Chemical Synthesis, Materials Preparation & Structural Characterization", "ACS / RSC Characterization & Lab Safety Standards",
        "na", "Chemical synthesis without human/animal subjects; lab safety tracked separately",
        (("required", ""), ("conditional", "Orthogonal structural/purity confirmation unless predictive modeling"),
         ("na", "Wet-chemistry uses independent batch repeats rather than random seeds"),
         ("na", "Chemical synthesis without human/animal subjects; lab safety tracked separately"), ("na", "Experimental synthesis design"))),
    "B_ML": _mk_track("Computer Science — Machine Learning & Stochastic Training", "NeurIPS/ICML Checklist / Datasheets / Model Cards",
        "public_deidentified_licensed", "",
        (("required", ""), ("required", ""), ("required", ""),
         ("conditional", "Assess human-subject, personal data, or dual-use risks before Gate 1"), ("na", "Empirical ML benchmark design"))),
    "B_SYS": _mk_track("Computer Science — Deterministic Algorithms, Systems & Software Engineering", "ACM Artifact Badging / Systems Benchmarking Guidelines",
        "na", "Deterministic systems/algorithms benchmark without human subjects or personal data",
        (("required", ""), ("conditional", "Evaluated via reproducible workload benchmarks and/or complexity proofs"),
         ("na", "Deterministic system without stochastic neural network training"),
         ("conditional", "Required only if human-subject user studies or sensitive telemetry used"),
         ("conditional", "Formal correctness/complexity proof included for theoretical claims"))),
    "C_WET": _mk_track("Life Sciences — Wet-Lab & Animal Studies", "ARRIVE 2.0 / MIAME / MINSEQE", "iacuc_approved", "",
        (("required", ""), ("conditional", "Mechanistic wet-lab/animal design evaluated via biological replicates"),
         ("na", "Biological replicates used instead of computational training seeds"), ("required", ""), ("na", "Empirical biological experimental design"))),
    "C_RCT": _mk_track("Clinical — Prospective Randomized Controlled Trial (RCT)", "CONSORT 2010/2025", "irb_approved", "",
        (("required", ""), ("na", "Prospective RCT uses pre-registered primary endpoint and ITT instead of ML split"),
         ("na", "Clinical trial uses participant randomization rather than computational seeds"), ("required", ""), ("na", "Prospective clinical trial design"))),
    "C_OBS": _mk_track("Clinical & Epidemiology — Retrospective Cohort / Public Database", "STROBE / TRIPOD+AI", "public_deidentified_licensed", "",
        (("required", ""), ("conditional", "External cohort validation required for prognostic/prediction models"),
         ("na", "Observational statistical analysis rather than stochastic training"), ("required", ""), ("na", "Retrospective observational study design"))),
    "D_QUANT": _mk_track("Social Science — Quantitative Econometrics, Causal Inference & Survey", "APA JARS-Quant / CONSORT-SPI", "exempt_certified", "",
        (("required", ""), ("conditional", "Causal identification validated via placebo/robustness checks"),
         ("na", "Deterministic econometric estimation; bootstrap seeds logged if resampling used"), ("required", ""), ("na", "Quantitative empirical social science"))),
    "D_QUAL": _mk_track("Social Science — Qualitative Interviews, Fieldwork & Case Study", "COREQ / SRQR / APA JARS-Qual", "irb_approved", "",
        (("na", "Qualitative interpretive research; grounded via coding audit trail and triangulation"),
         ("na", "Qualitative design uses theoretical saturation and negative-case analysis"), ("na", "Non-stochastic qualitative inquiry"),
         ("required", ""), ("required", ""))),
    "D_REVIEW": _mk_track("Systematic Review & Meta-Analysis / SWiM Synthesis", "PRISMA 2020 / GRADE / SWiM", "exempt_certified", "",
        (("required", ""), ("na", "Evidence synthesis uses PRISMA screening, RoB, and GRADE instead of held-out split"),
         ("na", "Deterministic meta-analytic or SWiM synthesis"), ("required", ""), ("na", "Structured secondary literature synthesis"))),
    "E_THEORY": _mk_track("Pure Theory, Mathematics, Logic, Philosophy & Humanities", "Proof Dependency Audit / Primary Source Textual Apparatus",
        "na", "Pure theoretical/archival research without human or animal subjects",
        (("na", "Non-empirical theoretical/humanities research; grounded by proof DAG or primary sources"),
         ("na", "Verified via counterexamples, proof audit, or primary textual corroboration"), ("na", "Non-stochastic deductive or interpretive research"),
         ("na", "Pure theoretical/archival research without human or animal subjects"), ("required", ""))),
}


def is_strict_bool(val: Any) -> bool: return type(val) is bool
def is_strict_int(val: Any) -> bool: return type(val) is int
def is_finite_number(val: Any) -> bool:
    if isinstance(val, bool): return False
    if isinstance(val, int): return True
    if isinstance(val, Decimal): return val.is_finite()
    return isinstance(val, float) and math.isfinite(val)
def _reject_const(token: str) -> None: raise ValueError(f"Non-finite JSON constant not allowed: {token}")


def _no_dup_object_pairs(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"Duplicate JSON key not allowed: {k!r}")
        out[k] = v
    return out


def _valid_isbn_checksum(digits: str) -> bool:
    if len(digits) == 10 and digits[:9].isdigit() and (digits[9].isdigit() or digits[9].upper() == "X"):
        return sum((10 - i) * (10 if ch.upper() == "X" else int(ch)) for i, ch in enumerate(digits)) % 11 == 0
    if len(digits) == 13 and digits.isdigit():
        return sum((1 if i % 2 == 0 else 3) * int(ch) for i, ch in enumerate(digits)) % 10 == 0
    return False


def read_json_dict(path: pathlib.Path, errors: List[str]) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        errors.append(f"Missing required JSON file: {path.name}"); return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"), parse_float=Decimal, parse_constant=_reject_const, object_pairs_hook=_no_dup_object_pairs)
    except Exception as exc:
        errors.append(f"Invalid JSON in {path.name}: {exc}"); return None
    if not isinstance(data, dict):
        errors.append(f"JSON root in {path.name} must be an object, got {type(data).__name__}"); return None
    return data


def extract_single_json_block(text: str, tag: str, filename: str, errors: List[str]) -> Optional[Dict[str, Any]]:
    openers = re.findall(rf"<!--\s*{re.escape(tag)}\b", text)
    matches = re.findall(rf"<!--\s*{re.escape(tag)}\b(.*?)-->", text, re.DOTALL)
    if len(openers) != len(matches):
        errors.append(f"Malformed/unclosed <!-- {tag} ... --> block in {filename}"); return None
    if len(matches) != 1:
        kind = "Missing required" if not matches else f"Ambiguous duplicate ({len(matches)})"
        errors.append(f"{kind} <!-- {tag} ... --> JSON block in {filename}; exactly 1 allowed"); return None
    try:
        obj = json.loads(matches[0].strip(), parse_float=Decimal, parse_constant=_reject_const, object_pairs_hook=_no_dup_object_pairs)
    except Exception as exc:
        errors.append(f"Invalid JSON inside <!-- {tag} --> in {filename}: {exc}"); return None
    if not isinstance(obj, dict):
        errors.append(f"<!-- {tag} --> in {filename} must contain a JSON object"); return None
    return obj


def validate_applicability_and_ethics(state: Dict[str, Any], errors: List[str]) -> Optional[str]:
    track = state.get("track")
    if not isinstance(track, str) or track not in TRACK_SCHEMA:
        errors.append(f"Unknown or invalid track '{track}' in workflow_state.json"); return None
    eth, allowed = state.get("ethics_classification"), TRACK_ETHICS_ALLOWED.get(track, VALID_ETHICS)
    if not isinstance(eth, str) or eth not in allowed:
        errors.append(f"Track '{track}' ethics_classification '{eth}' invalid; allowed: {sorted(allowed)}")
    elif eth == "na" and not valid_reason(state.get("ethics_reason")):
        errors.append("ethics_classification='na' requires non-empty ethics_reason (>=8 chars, no placeholders)")
    app = state.get("applicability")
    if not isinstance(app, dict):
        errors.append("Missing or invalid 'applicability' object in workflow_state.json"); return track
    for key, (canon_st, _) in TRACK_SCHEMA[track]["applicability"].items():
        cfg = app.get(key)
        if not isinstance(cfg, dict):
            errors.append(f"Missing required applicability key '{key}' for track '{track}'"); continue
        st = cfg.get("status")
        if not isinstance(st, str) or st not in {"required", "conditional", "na"}:
            errors.append(f"Invalid applicability status '{st}' for '{key}'"); continue
        if canon_st == "required" and st != "required":
            errors.append(f"Track '{track}' forbids weakening canonical required '{key}' to '{st}'")
        if st == "na" and not valid_reason(cfg.get("na_reason")):
            errors.append(f"Applicability '{key}' marked N/A without valid justification (>=8 chars)")
    return track


def validate_citation(c: Any, idx: int, errors: List[str], seen_ids: Optional[Set[str]] = None) -> None:
    if not isinstance(c, dict):
        errors.append(f"Citation #{idx} must be a JSON object, got {type(c).__name__}"); return
    raw_id = c.get("id")
    if not has_substantive_chars(raw_id, 2) or is_placeholder_value(raw_id):
        errors.append(f"Citation #{idx} requires non-empty alphanumeric/CJK string 'id' (>=2 chars, no placeholders)"); cid = f"#{idx}"
    else:
        cid = raw_id.strip()
        if seen_ids is not None:
            if cid in seen_ids:
                errors.append(f"Duplicate citation id '{cid}' in citations_registry.json")
            seen_ids.add(cid)
    vby = c.get("verified_by")
    if not isinstance(vby, str) or len(vby.strip()) < 3 or not has_substantive_chars(vby, 2) or is_placeholder_value(vby):
        errors.append(f"Citation '{cid}' requires verified_by string (>=3 chars, >=2 alnum/CJK, no placeholders)")
    if not (is_strict_bool(c.get("quote_checked")) and c.get("quote_checked") is True):
        errors.append(f"Citation '{cid}' fails claim-source fidelity (quote_checked must be boolean true)")
    raw_t, raw_v = c.get("credential_type"), c.get("credential_value")
    if not isinstance(raw_t, str) or not isinstance(raw_v, str):
        errors.append(f"Citation '{cid}' credential_type and credential_value must be strings"); return
    ctype, cval = raw_t.strip().lower(), raw_v.strip()
    if ctype == "doi" and (not DOI_RE.match(cval) or DOI_PLACEHOLDER_RE.search(cval)):
        errors.append(f"Citation '{cid}' invalid or placeholder DOI '{cval}'")
    elif ctype == "pmid" and not PMID_RE.match(cval):
        errors.append(f"Citation '{cid}' invalid PMID '{cval}'")
    elif ctype == "isbn":
        if not (ISBN_RE.match(cval) and _valid_isbn_checksum(re.sub(r"[-\s]", "", cval))):
            errors.append(f"Citation '{cid}' invalid ISBN or checksum '{cval}'")
        pg = c.get("pages")
        if not isinstance(pg, str) or not has_substantive_chars(pg, 1) or is_placeholder_value(pg):
            errors.append(f"Citation '{cid}' ISBN credential requires non-empty 'pages' string")
    elif ctype == "standard_id":
        if not STANDARD_RE.match(cval) or has_placeholder(cval) or DOI_PLACEHOLDER_RE.search(cval):
            errors.append(f"Citation '{cid}' invalid standard_id '{cval}'")
        yr = c.get("year")
        ok_yr = (is_strict_int(yr) and 1900 <= yr <= 2100) or (isinstance(yr, str) and bool(re.fullmatch(r"\d{4}", yr.strip())) and 1900 <= int(yr.strip()) <= 2100)
        if not ok_yr:
            errors.append(f"Citation '{cid}' standard_id requires valid 4-digit 'year'")
    elif ctype == "archive_id":
        repo, call = c.get("repository"), c.get("call_number")
        if not (isinstance(repo, str) and isinstance(call, str)):
            m = ARCHIVE_COMBINED_RE.match(cval)
            repo, call = (m.group(1).strip(), m.group(2).strip()) if m else (None, None)
        ok_r = isinstance(repo, str) and len(repo.strip()) >= 3 and has_substantive_chars(repo, 2) and not is_placeholder_value(repo)
        ok_c = isinstance(call, str) and len(call.strip()) >= 4 and bool(re.search(r"[0-9/\-.:_]", call)) and has_substantive_chars(call, 2) and not is_placeholder_value(call)
        if not (ok_r and ok_c and len(cval) >= 4 and not has_placeholder(cval)):
            errors.append(f"Citation '{cid}' archive_id requires valid repository (>=3 chars) and call_number (>=4 chars with digit/separator)")
    elif ctype == "official_url":
        if not HTTPS_URL_RE.match(cval):
            errors.append(f"Citation '{cid}' official_url must be a valid https:// URL with domain")
        acc, ok_dt = c.get("accessed_date"), False
        if isinstance(acc, str) and ISO_DATE_RE.fullmatch(acc.strip()):
            try: dt.date.fromisoformat(acc.strip()); ok_dt = True
            except ValueError: ok_dt = False
        if not ok_dt:
            errors.append(f"Citation '{cid}' official_url requires valid YYYY-MM-DD 'accessed_date'")
    elif ctype not in {"doi", "pmid"}:
        errors.append(f"Citation '{cid}' unsupported credential_type '{ctype}'")
    raw_pre = c.get("is_preprint", False)
    if not is_strict_bool(raw_pre):
        errors.append(f"Citation '{cid}' is_preprint must be boolean"); eff_pre = True
    else:
        decoded = urllib.parse.unquote(urllib.parse.unquote(cval))
        eff_pre = raw_pre or bool(PREPRINT_HINT_RE.search(cval)) or bool(PREPRINT_HINT_RE.search(decoded))
    if eff_pre:
        role = c.get("role")
        if not isinstance(role, str) or role.strip().lower() not in {"background_only", "journal_permitted_preprint"}:
            errors.append(f"Citation '{cid}' preprint requires role in {{'background_only', 'journal_permitted_preprint'}}")
        elif role.strip().lower() == "journal_permitted_preprint":
            pol = c.get("journal_policy_url")
            if not isinstance(pol, str) or not HTTPS_URL_RE.match(pol.strip()):
                errors.append(f"Citation '{cid}' journal_permitted_preprint requires valid https:// journal_policy_url")


def validate_ai_log_text(text: str, errors: List[str]) -> Optional[Dict[str, Any]]:
    obj = extract_single_json_block(text, "AI_USE_LOG_JSON", "AI_USE_LOG.md", errors)
    if obj is None: return None
    used, cats, tools = obj.get("used"), obj.get("categories"), obj.get("tools")
    if not is_strict_bool(used):
        errors.append("AI_USE_LOG_JSON 'used' must be strict boolean"); return None
    if not isinstance(cats, list) or not all(isinstance(c, str) and c in VALID_AI_CATEGORIES for c in cats):
        errors.append(f"AI_USE_LOG_JSON 'categories' must be list of valid categories: {sorted(VALID_AI_CATEGORIES)}"); return None
    if not isinstance(tools, list) or not all(isinstance(t, str) and t.strip() for t in tools):
        errors.append("AI_USE_LOG_JSON 'tools' must be list of non-empty strings"); return None
    if used is True:
        if not cats or not tools:
            errors.append("AI_USE_LOG_JSON has used=true but empty 'categories' or 'tools'")
        bad_tools = [t for t in tools if is_placeholder_value(t) or not has_substantive_chars(t, 2)]
        if bad_tools:
            errors.append(f"AI_USE_LOG_JSON 'tools' contains placeholder/invalid value(s): {bad_tools}")
    if used is False and (cats or tools):
        errors.append("AI_USE_LOG_JSON has used=false but non-empty 'categories' or 'tools'")
    return {"used": used, "categories": cats, "tools": tools}


def validate_ai_disclosure_and_verdict(chk_text: str, ai_log: Optional[Dict[str, Any]], errors: List[str]) -> None:
    disc = extract_single_json_block(chk_text, "AI_DISCLOSURE_JSON", "SUBMISSION_CHECKLIST.md", errors)
    if disc is not None:
        dcats, stmt = disc.get("disclosed_categories"), disc.get("statement")
        if not isinstance(dcats, list) or not all(isinstance(c, str) and c in VALID_AI_CATEGORIES for c in dcats):
            errors.append("AI_DISCLOSURE_JSON 'disclosed_categories' must be list of valid AI categories")
        elif not isinstance(stmt, str) or len(stmt.strip()) < 10 or not has_substantive_chars(stmt, 6) or has_placeholder(stmt):
            errors.append("AI_DISCLOSURE_JSON 'statement' must be non-empty string (>=10 chars, no placeholders)")
        elif ai_log is not None:
            log_set, disc_set = set(ai_log["categories"]), set(dcats)
            if log_set - disc_set:
                errors.append(f"FALSE AI DISCLOSURE: AI_USE_LOG_JSON categories omitted from disclosure: {sorted(log_set - disc_set)}")
            if disc_set - log_set:
                errors.append(f"INCONSISTENT AI DISCLOSURE: disclosed categories not in AI_USE_LOG_JSON: {sorted(disc_set - log_set)}")
            check_ai_statement_consistency(stmt, ai_log, NON_EDITING_AI_CATEGORIES, errors)
    verdict = extract_single_json_block(chk_text, "REDTEAM_VERDICT_JSON", "SUBMISSION_CHECKLIST.md", errors)
    if verdict is not None:
        iso, p0, p1 = verdict.get("reviewer_context_isolated"), verdict.get("fatal_p0"), verdict.get("unwaived_major_p1")
        if not (is_strict_bool(iso) and iso is True):
            errors.append("Gate 4 requires REDTEAM_VERDICT_JSON reviewer_context_isolated=true (strict bool)")
        if not is_strict_int(p0) or p0 != 0:
            errors.append(f"Gate 4 blocked: REDTEAM_VERDICT_JSON fatal_p0={p0!r} (must be integer 0)")
        if not is_strict_int(p1) or p1 != 0:
            errors.append(f"Gate 4 blocked: REDTEAM_VERDICT_JSON unwaived_major_p1={p1!r} (must be integer 0)")
        if "minor_nit" in verdict and (not is_strict_int(verdict["minor_nit"]) or verdict["minor_nit"] < 0):
            errors.append(f"Gate 4 blocked: REDTEAM_VERDICT_JSON minor_nit={verdict['minor_nit']!r} must be non-negative int")
