#!/usr/bin/env python3
"""Parsing, Comment-Stripping, Math-Grounding & AI-Disclosure Helpers (stdlib only)."""

from __future__ import annotations

import math, re, unicodedata
from decimal import Decimal, InvalidOperation, MAX_EMAX, MIN_EMIN, localcontext
from typing import Any, Dict, List, Optional, Set, Tuple

PLACEHOLDER_RE = re.compile(r"(\bTBD\b|\[待填写\]|待填)", re.IGNORECASE)
PLACEHOLDER_WORDS = frozenset({"tbd", "none", "n/a", "na", "null", "待填", "[待填写]", "pending"})
_ALNUM_CJK_RE = re.compile(r"[A-Za-z0-9\u4e00-\u9fff]")
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->|<!--.*", re.DOTALL)
_TEX_COMMENT_RE = re.compile(r"(?<!\\)((?:\\\\)*)%[^\r\n]*")

_SUP_MAP = str.maketrans("⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "+-0123456789")
_SUP_RUN_RE = re.compile(r"(\^\{?)?([⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+)")
_SPACED_UMINUS_RE = re.compile(r"\u2212\s+(?=\d|\.\d)")
_SPACED_SIGN_RE = re.compile(r"([$({\[,=<>:;~≈≤≥^])\s*([+\-\u2212])\s+(?=\d|\.\d)")

_GRP_RE = re.compile(r"[,\u00a0\u2009\u202f\u2007]")
_NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_.\-+\u2212,^])(?<!\^\{)(?<!\d[\u2009\u202f\u2007])([+\-\u2212]?)"
    r"((?:\d{1,3}(?:[,\u00a0\u2009\u202f\u2007]\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
    r"(?:([eE][+\-\u2212]?\d+)"
    r"|(?:\s*(?:[×xX*·]|\\times|\\cdot)\s*10[ \t]*\^[ \t]*(\{[+\-\u2212]?\d+\}|[+\-\u2212]?\d+))"
    r"|(?:[ \t]*\^[ \t]*(\{[+\-\u2212]?\d+\}|[+\-\u2212]?\d+)))?"
    r"(?![A-Za-z0-9_^]|[ \t]*\^|\.\d|,\d|[\u2009\u202f\u2007]\d)"
)

_EDIT_MOD = r"(?:(?!and\b|or\b|coding\b|code\b|analysis\b|data\b|drafting\b|plotting\b|design\b|literature\b|translation\b)[A-Za-z-]+\s+){0,3}"
_EDIT_TRAIL = r"(?:\s+(?!and\b|or\b|coding\b|code\b|analysis\b|data\b|drafting\b|plotting\b|design\b|literature\b|translation\b)[A-Za-z-]+){0,2}"
_EDIT_TERM = r"(?:language(?:\s+(?:editing|polishing|correction|improvement))?|grammar(?:\s+(?:checking|editing))?|editing|proofreading|polishing|copyediting)"
_EDIT_SCOPE = rf"{_EDIT_MOD}{_EDIT_TERM}(?:\s+(?:and|or|&)\s+{_EDIT_MOD}{_EDIT_TERM})?"
RESTRICTIVE_AI_RE = re.compile(
    rf"(?:(?:只[用作于为]|仅[用作于为]|仅限(?:于)?|只限于).{{0,10}}(?:语言|文字|语法)?(?:润色|校对|语言)|"
    rf"\b(?:only|solely|exclusively|merely)\s+(?:used\s+)?(?:for\s+|in\s+)?{_EDIT_SCOPE}\b|"
    rf"\b(?:for|in)\s+{_EDIT_SCOPE}{_EDIT_TRAIL}\s+(?:only|solely|exclusively)\b|language[- ]only)",
    re.IGNORECASE,
)
_APOS = r"['\u2019]"
_AI_NOUN = r"(?:generative\s+)?(?:artificial\s+intelligence|large\s+language\s+models?|ai|llms?|chatgpt|claude|gemini|copilot)"
_AUX_PASSIVE = r"(?:(?:was|were|is|are)(?:\s+being)?|(?:has|have|had)\s+been|(?:will|can|may)\s+be)"
_USE_BASE = r"(?:use|employ|utili[sz]e|apply|adopt|leverage|rely\s+on|consult)"
_USE_PAST = r"(?:used|employed|utili[sz]ed|applied|adopted|leveraged|relied\s+on|consulted)"
_USE_ANY = r"(?:uses?|using|used|employ(?:s|ed|ing)?|utili[sz](?:es?|ed|ing)|appl(?:y|ies|ied|ying)|adopt(?:s|ed|ing)?|leverage[ds]?|leveraging|rel(?:y|ies|ied|ying)\s+on|consult(?:s|ed|ing)?)"
NO_AI_CLAIM_RE = re.compile(
    rf"(\bno\s+{_AI_NOUN}\b|"
    rf"\b(?:{_USE_ANY}\s+no|(?:did|do|does|will|would|shall|should|can|could|may|might)\s+(?:not|never)\s+{_USE_BASE}|"
    rf"(?:didn|don|doesn|won|wouldn|can|couldn){_APOS}t\s+{_USE_BASE}|cannot\s+{_USE_BASE}|"
    rf"(?:have|has|had)\s+(?:not|never)\s+{_USE_PAST}|(?:haven|hasn|hadn){_APOS}t\s+{_USE_PAST}|"
    rf"never\s+{_USE_ANY}|without\s+(?:{_USE_ANY}\s+)?)\s*(?:any\s+)?{_AI_NOUN}\b|"
    rf"\b{_AI_NOUN}\s+(?:(?:was|were|is|are)\s+(?:not|never)(?:\s+being)?|(?:has|have|had)\s+(?:not|never)\s+been|"
    rf"(?:wasn|weren|isn|aren){_APOS}t(?:\s+being)?|(?:hasn|haven|hadn){_APOS}t\s+been|"
    rf"(?:will|can|may)\s+(?:not|never)\s+be|(?:won|can){_APOS}t\s+be|cannot\s+be)\s+(?:[a-z]+\s+)?{_USE_PAST}\b|"
    rf"\bno\s+{_AI_NOUN}\s+{_AUX_PASSIVE}\s+(?:[a-z]+\s+)?{_USE_PAST}\b|"
    r"(?:未|没有|不)[使借采]用.{0,8}(?:ai|大模型|人工智能|chatgpt|claude|gemini)|零\s*ai)",
    re.IGNORECASE,
)
AFFIRMATIVE_AI_USE_RE = re.compile(
    r"(\b(?:chatgpt|gpt-?4\w*|gpt-?5\w*|claude|gemini|copilot|deepseek|llm|llms|large\s+language\s+models?|generative\s+ai|artificial\s+intelligence)\b|"
    rf"\b(?:{_USE_ANY}|assisted\s+by|generated\s+(?:by|with)|drafted\s+(?:by|with)|edited\s+(?:by|with))\s+(?:an?\s+|the\s+|some\s+)?{_AI_NOUN}\b|"
    rf"\b{_AI_NOUN}\s+(?:tools?|assisted|{_AUX_PASSIVE}\s+(?:(?!not\b|never\b)[a-z]+\s+){{0,2}}{_USE_PAST}|helped|helps|generated|generates|drafted|drafts|edited|edits|wrote|writes|coded)\b|"
    r"(?:使用|借助|采用|辅助).{0,6}(?:ai|大模型|人工智能))",
    re.IGNORECASE,
)
_CAT_DENIAL_RE: Dict[str, re.Pattern[str]] = {
    "coding": re.compile(r"\b(?:coding|code|coded|programming|scripts?)\b|编码|代码|脚本", re.IGNORECASE),
    "analysis": re.compile(r"\b(?:analysis|analyse|analysed|analysing|analyze|analyzed|analyzing|statistical)\b|分析|统计", re.IGNORECASE),
    "drafting": re.compile(r"\b(?:draft|drafted|drafting|write|wrote|written|writing|manuscript\s+writing)\b|撰写|起草", re.IGNORECASE),
    "plotting": re.compile(r"\b(?:plot|plotted|plotting|figures?|charts?|diagrams?)\b|作图|绘图|图表", re.IGNORECASE),
    "literature": re.compile(r"\b(?:literature|screening|retrieval)\b|文献|检索", re.IGNORECASE),
    "design": re.compile(r"\b(?:experimental\s+design|study\s+design|design(?:ed|ing)?)\b|实验设计|方案设计", re.IGNORECASE),
    "translation": re.compile(r"\b(?:translation|translate|translated|translating)\b|翻译|转译", re.IGNORECASE),
    "editing": re.compile(r"\b(?:edit|edited|editing|proofread(?:ing)?|polish(?:ed|ing)?|copyedit(?:ing)?|grammar(?:\s+(?:check(?:ing)?|edit(?:ing)?))?|spell(?:ing)?(?:\s+check(?:ing)?)?|language(?:\s+(?:edit(?:ing)?|polish(?:ing)?|correction|improvement))?)\b|润色|校对|语法", re.IGNORECASE),
    "formatting": re.compile(r"\b(?:format|formatted|formatting|typeset(?:ting)?)\b|排版", re.IGNORECASE),
}
_SCOPED_NO_AI_RE = re.compile(
    r"(?:\b(?:to\s+(?:generate|fabricate|falsify|alter|modify|create|write|draft|analyze|analyse|code|plot|produce|manipulate)|"
    r"for\s+(?:coding|code|analysis|statistical|data|figure|figures|image|images|result|results|drafting|writing|editing|review|experiment|experiments|generating|fabricating)|"
    r"in\s+(?:data\s+collection|data\s+analysis|experimental|statistical|figure|image|coding|drafting|writing))\b|"
    r"(?:生成|篡改|伪造|编造|修改|捏造|分析|统计|数据|图像|图片|图表|实验|编码|代码|撰写|起草|润色))",
    re.IGNORECASE,
)
_AI_CLAUSE_SPLIT_RE = re.compile(
    r"(?<=\d)\.\s+(?=[A-Z\u4e00-\u9fff])|(?<!\d)\.(?!\d)|[!?;。！？；\n]+"
    r"|\s*,\s*(?:and|but|however|while|whereas|yet)\s+"
    r"|\s*,\s+(?=(?:no|we|ai|chatgpt|claude|gemini|however|nevertheless)\b)"
    r"|\s+(?:but|however|whereas)\s+"
    rf"|\s+and\s+(?=(?:(?:we|the\s+authors|i)\b|"
    rf"(?:[a-z]+\s+){{0,2}}(?:(?:did|do|does|will|would|can|could|may|might)\s+not|(?:didn|don|doesn|haven|hasn|hadn|won|can){_APOS}t|cannot|never\s+|no\s+{_AI_NOUN}|{_USE_ANY}\s+(?:an?\s+|the\s+|some\s+)?{_AI_NOUN})|"
    rf"{_AI_NOUN}\s+(?:[a-z]+\s+){{0,2}}(?:was|were|is|are|has|have|had|(?:wasn|weren|isn|aren|hasn|haven|hadn|won|can){_APOS}t|cannot|will|can|may|assisted|helped|helps|generated|drafted|edited|wrote))\b)"
    r"|[，]\s*(?:且|但|但是|不过|而|同时)?"
    r"|(?<=[\u4e00-\u9fff])(?:且|但|但是|不过)(?=(?:未|不|没|没有|使用|采用|借助))",
    re.IGNORECASE,
)
_MD_SEP_ROW_RE = re.compile(r"\|(?:\s*:?-{3,}:?\s*\|)+")
_PAREN_HINT_RE = re.compile(r"^\s*[（(].*[)）]\s*$")
_BULLET_STUB_RE = re.compile(r"^\s*[-*]\s*\*\*[^*]+\*\*\s*[:：]\s*[-—–_·.\s]*(?:[（(][^()（）]*[)）])?\s*$")
_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s*(?:\*\*[^*]+\*\*\s*[:：]\s*)?")


def strip_html_comments(text: str) -> str:
    """Strip all closed <!-- ... --> comments and any unclosed trailing <!--.* comment."""
    return _HTML_COMMENT_RE.sub("", text)


def strip_tex_comments(text: str) -> str:
    """Strip unescaped LaTeX %... line comments while preserving escaped \\% tokens."""
    return _TEX_COMMENT_RE.sub(r"\1", text)


def has_placeholder(text: str) -> bool:
    return bool(PLACEHOLDER_RE.search(text))


def has_substantive_chars(text: Any, min_chars: int = 2) -> bool:
    return isinstance(text, str) and len(_ALNUM_CJK_RE.findall(text)) >= min_chars


def is_placeholder_value(text: Any) -> bool:
    if not isinstance(text, str):
        return True
    s = text.strip()
    return not s or s.lower() in PLACEHOLDER_WORDS or has_placeholder(s)


def valid_reason(text: Any, min_len: int = 8) -> bool:
    return isinstance(text, str) and len(text.strip()) >= min_len and has_substantive_chars(text, 4) and not is_placeholder_value(text)


def _repl_sup(match: re.Match[str]) -> str:
    return f"{match.group(1) or '^'}{match.group(2).translate(_SUP_MAP)}"


def normalize_math_text(text: str) -> str:
    """Normalize Unicode superscripts, fullwidth signs, and spaced unary signs before tokenizing."""
    out = _SUP_RUN_RE.sub(_repl_sup, text).replace("\uff0d", "\u2212").replace("\ufe63", "\u2212").replace("\uff0b", "+").replace("\uff0e", ".")
    out = _SPACED_UMINUS_RE.sub("\u2212", out)
    return _SPACED_SIGN_RE.sub(r"\1\2", out)


def _has_nonzero_digit(text: str) -> bool:
    return any(unicodedata.category(ch) == "Nd" and unicodedata.digit(ch, 0) != 0 for ch in text)


def to_decimal(val: Any) -> Optional[Decimal]:
    """Convert finite int, float, Decimal, or numeric string to exact Decimal without underflow."""
    if isinstance(val, bool): return None
    if isinstance(val, Decimal): return val if val.is_finite() else None
    if isinstance(val, int): return Decimal(val)
    if isinstance(val, float): return Decimal(str(val)) if math.isfinite(val) else None
    if isinstance(val, str):
        s = val.strip().replace("\u2212", "-").replace("\uff0d", "-").replace("\uff0b", "+")
        if not s: return None
        try: d = Decimal(s)
        except InvalidOperation: return None
        if not d.is_finite(): return None
        mant_part = s.split("e")[0].split("E")[0]
        if d == 0 and _has_nonzero_digit(mant_part):
            return None
        return d
    return None


def decimal_close(val: Decimal, target: Decimal, rel_tol: Decimal) -> bool:
    if not (val.is_finite() and target.is_finite()): return False
    if target == 0: return val == 0
    if val == 0 or (val > 0) != (target > 0): return False
    try:
        with localcontext() as ctx:
            ctx.Emax, ctx.Emin = MAX_EMAX, MIN_EMIN
            return abs((val / target) - Decimal(1)) <= rel_tol
    except ArithmeticError:
        return False


def number_grounded(val: float | int | Decimal, text: str) -> bool:
    target = to_decimal(val)
    if target is None: return False
    rel_tol = Decimal("1e-9")
    for m in _NUM_TOKEN_RE.finditer(normalize_math_text(text)):
        sign_s, mant_s, exp_e, exp_x10, exp_pow = m.groups()
        neg = sign_s in {"-", "\u2212"}
        sign = Decimal(-1) if neg else Decimal(1)
        clean_mant = _GRP_RE.sub("", mant_s)
        non_zero_mant = _has_nonzero_digit(clean_mant)
        try:
            if exp_e:
                tok_val = Decimal(("-" if neg else "") + clean_mant + exp_e.replace("\u2212", "-"))
            elif exp_x10:
                ei = int(exp_x10.strip("{}").replace("\u2212", "-"))
                if abs(ei) > 10000: continue
                tok_val = sign * Decimal(clean_mant) * (Decimal(10) ** ei)
            elif exp_pow:
                ei, base = int(exp_pow.strip("{}").replace("\u2212", "-")), Decimal(clean_mant)
                if abs(ei) > 10000 or (base == 0 and ei <= 0): continue
                tok_val = sign * (base ** ei)
            else:
                tok_val = Decimal(("-" if neg else "") + clean_mant)
        except (InvalidOperation, ArithmeticError, ValueError, OverflowError, ZeroDivisionError):
            continue
        if non_zero_mant and tok_val == 0:
            continue
        if decimal_close(tok_val, target, rel_tol):
            return True
    return False


def check_ai_statement_consistency(
    stmt: str, ai_log: Dict[str, Any], non_editing_cats: frozenset[str], errors: List[str]
) -> None:
    """Clause-level truthfulness and consistency check for AI disclosure statements."""
    logged_cats = set(ai_log["categories"])
    if (logged_cats & non_editing_cats) and RESTRICTIVE_AI_RE.search(stmt):
        errors.append("FALSE AI DISCLOSURE: non-editing AI use logged but statement claims language/editing only")
    clauses = [c.strip() for c in _AI_CLAUSE_SPLIT_RE.split(stmt) if c.strip()]
    if ai_log["used"] is False:
        for cl in clauses:
            if AFFIRMATIVE_AI_USE_RE.search(cl) and not NO_AI_CLAIM_RE.search(cl):
                errors.append("INCONSISTENT AI DISCLOSURE: AI_USE_LOG_JSON has used=false but statement claims AI usage")
                break
        return
    has_affirmative = any(AFFIRMATIVE_AI_USE_RE.search(cl) and not NO_AI_CLAIM_RE.search(cl) for cl in clauses)
    for cl in clauses:
        if not NO_AI_CLAIM_RE.search(cl):
            continue
        denied = [cat for cat in sorted(logged_cats) if cat in _CAT_DENIAL_RE and _CAT_DENIAL_RE[cat].search(cl)]
        if denied:
            errors.append(f"CONTRADICTORY AI DISCLOSURE: statement denies logged category {denied}")
            break
        any_cat_scoped = any(pat.search(cl) for pat in _CAT_DENIAL_RE.values())
        if (not _SCOPED_NO_AI_RE.search(cl) and not any_cat_scoped) or not has_affirmative:
            errors.append("FALSE AI DISCLOSURE: AI use logged but statement makes blanket no-AI claim")
            break


def find_substantive_section_indices(text: str, kw_pat: str, min_len: int = 15) -> Set[int]:
    """Return heading line indices whose section matches kw_pat and has >= min_len alnum/CJK chars."""
    lines, hdr_re = text.splitlines(), re.compile(rf"^\s*#{{1,6}}\s+.*(?:{kw_pat})", re.IGNORECASE)
    matched: Set[int] = set()
    for i, line in enumerate(lines):
        if not hdr_re.match(line):
            continue
        substantive_len = 0
        for nxt in lines[i + 1 :]:
            ns = nxt.strip()
            if re.match(r"^#{1,6}\s+", ns):
                break
            if not ns or _PAREN_HINT_RE.match(ns) or _BULLET_STUB_RE.match(ns):
                continue
            substantive_len += len(_ALNUM_CJK_RE.findall(_BULLET_PREFIX_RE.sub("", ns)))
        if substantive_len >= min_len:
            matched.add(i)
    return matched


def parse_checklist_table(vis_txt: str, errors: List[str]) -> Optional[Dict[str, Tuple[str, str, str]]]:
    """Parse visible ## CHECKLIST_ITEMS Markdown table after HTML comment stripping."""
    secs = re.findall(r"(?im)^##\s+CHECKLIST_ITEMS\b(.*?)(?=^##\s+|\Z)", vis_txt, re.DOTALL)
    if len(secs) != 1:
        errors.append(f"Gate 4 blocked: expected exactly 1 '## CHECKLIST_ITEMS' section (found {len(secs)})")
        return None
    seen: Dict[str, Tuple[str, str, str]] = {}
    for line in secs[0].splitlines():
        s = line.strip()
        if not s.startswith("|") or _MD_SEP_ROW_RE.fullmatch(s):
            continue
        inner = s[1:-1] if len(s) >= 2 and s.endswith("|") else s[1:]
        parts = [p.strip() for p in inner.split("|")]
        if parts and parts[0].lower() == "item_id":
            continue
        if len(parts) != 4 or not parts[0]:
            errors.append(f"Malformed checklist row: {s}")
            continue
        iid, st, dn, rs = parts[0], parts[1].lower(), parts[2].lower(), parts[3]
        if iid in seen:
            errors.append(f"Duplicate checklist item_id '{iid}' in SUBMISSION_CHECKLIST.md")
        seen[iid] = (st, dn, rs)
    return seen
