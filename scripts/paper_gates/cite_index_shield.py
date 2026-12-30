#!/usr/bin/env python3
"""Anti-Hallucination Integer-Index Citation Shield (search / select / enrich / audit)."""
from __future__ import annotations

import argparse, difflib, json, os, re, tempfile, time, unicodedata, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

_BIB_ENTRY_RE = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
_SKIP_TYPES = frozenset({"comment", "string", "preamble"})
_VALID_DOI_RE = re.compile(r"^10\.\d{4,9}/[^\s\}\"\\]+$")
_PREPRINT_DOI_RE = re.compile(r"^10\.(?:48550/arxiv\.|1101/|2139/ssrn\.|21203/rs\.|26434/chemrxiv\.|31219/osf\.|20944/preprints|22541/au\.|5281/zenodo\.)", re.IGNORECASE)
_STD_RE = re.compile(r"\b(?:ISO|ASTM|GB/T|DIN|IEC|SAE|BS)\s*\d", re.IGNORECASE)
_UA = {"User-Agent": "MechanicsWorkbench/1.0 (mailto:mechanics.workbench@example.edu)"}


def _is_valid_journal_doi(doi: str) -> bool:
    s = (doi or "").strip()
    return bool(s and "\\" not in s and "doi.org" not in s.lower() and not _PREPRINT_DOI_RE.match(s) and _VALID_DOI_RE.match(s))


def _safe_cr_year(it: dict[str, Any]) -> str:
    dp = (it.get("issued") or {}).get("date-parts")
    if isinstance(dp, list) and dp and isinstance(dp[0], list) and dp[0] and dp[0][0] is not None:
        return str(dp[0][0]).strip()
    return ""


def _norm_text(s: str) -> str:
    s = re.sub(r"\\['\"`^~=.uvHc]\{?([A-Za-z])\}?", r"\1", s or "")
    s = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", s)
    s = unicodedata.normalize("NFKD", re.sub(r"[{}]", "", s)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def _extract_fields(body: str) -> dict[str, str]:
    fields, i, n = {}, 0, len(body)
    while i < n:
        fm = re.search(r"([A-Za-z0-9_-]+)\s*=\s*", body[i:])
        if not fm:
            break
        k, j = fm.group(1).lower(), i + fm.end()
        while j < n and body[j].isspace():
            j += 1
        if j >= n:
            break
        if body[j] == "{":
            depth, start, j = 1, j + 1, j + 1
            while j < n and depth > 0:
                depth += (1 if body[j] == "{" else (-1 if body[j] == "}" else 0))
                j += 1
            val = body[start : j - 1]
        elif body[j] == '"':
            start, j = j + 1, j + 1
            while j < n and not (body[j] == '"' and body[j - 1] != "\\"):
                j += 1
            val, j = body[start:j], j + 1
        else:
            start = j
            while j < n and body[j] not in ",\r\n}":
                j += 1
            val = body[start:j]
        val = " ".join(val.split()).strip()
        while len(val) >= 2 and val.startswith("{") and val.endswith("}"):
            val = val[1:-1].strip()
        fields[k], i = val, j
    return fields


def _iter_bib_entries(text: str) -> list[dict[str, Any]]:
    out, n = [], len(text)
    for m in _BIB_ENTRY_RE.finditer(text):
        etype = m.group(1).strip().lower()
        if etype in _SKIP_TYPES: continue
        depth, i, end = 1, m.end(), n
        while i < n:
            depth += (1 if text[i] == "{" else (-1 if text[i] == "}" else 0))
            if depth == 0: end = i + 1; break
            i += 1
        out.append({"type": etype, "key": m.group(2).strip(), "start": m.start(), "end": end, "fields": _extract_fields(text[m.end() : max(m.end(), end - 1)])})
    return out


def is_doi_exempt(etype: str, key: str, fields: dict[str, str]) -> str:
    if "doi-exempt" in fields.get("note", "").lower(): return "explicit_exempt"
    if etype in {"manual", "techreport"} or _STD_RE.search(f"{key} {fields.get('title', '')}"): return "standard"
    yr_s = fields.get("year", "")
    return "classic_pre_1960" if (yr_s.isdigit() and 0 < int(yr_s) < 1960) else ""


def _slug_key(first_author: str, year: str, title: str) -> str:
    au = re.sub(r"[^A-Za-z]", "", first_author or "Anon")[:14] or "Anon"
    yr = re.sub(r"[^0-9]", "", year or "0000")[:4] or "0000"
    return f"{au}{yr}{re.sub(r'[^A-Za-z]', '', (title or 'paper').split()[0])[:10]}"


def _format_bibtex(item: dict[str, Any]) -> str:
    extra = [f"  {k}={{{item[k]}}}," for k in ("volume", "pages") if item.get(k)]
    return "\n".join([
        f"@article{{{item['ref_key']},", f"  title={{{{{item['title']}}}}},",
        f"  author={{{item['authors']}}},", f"  journal={{{item['journal']}}},",
        f"  year={{{item['year']}}},", *extra, f"  doi={{{item['doi']}}}", "}",
    ]) + "\n"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(newurl, code, "Redirect blocked", headers, fp)

_CR_OPENER, _CR_MAX_BYTES = urllib.request.build_opener(_NoRedirect()), 2 * 1024 * 1024

def _crossref_mailto() -> str:
    return os.environ.get("CROSSREF_MAILTO", "lumen.research@example.org").strip() or "lumen.research@example.org"

def _cr_get_json(url: str, timeout: int = 15) -> dict[str, Any]:
    with _CR_OPENER.open(urllib.request.Request(url, headers=_UA), timeout=timeout) as resp:
        raw = resp.read(_CR_MAX_BYTES + 1)
    if len(raw) > _CR_MAX_BYTES: raise ValueError("Crossref response exceeds 2 MiB limit")
    return json.loads(raw.decode("utf-8"))


def search_crossref(query: str, limit: int = 8, out_path: Path | None = None) -> list[dict[str, Any]]:
    qs = urllib.parse.urlencode({"query": query, "rows": limit, "select": "DOI,title,author,container-title,issued,volume,page,type", "mailto": _crossref_mailto()})
    items = (_cr_get_json(f"https://api.crossref.org/works?{qs}", timeout=15).get("message") or {}).get("items") or []
    candidates: list[dict[str, Any]] = []
    for it in items:
        doi, title = str(it.get("DOI") or "").strip(), str((it.get("title") or [""])[0]).strip()
        if not title or not _is_valid_journal_doi(doi) or str(it.get("type") or "") in ("posted-content", "peer-review", "component"):
            continue
        au_raw = it.get("author") or []
        yr = _safe_cr_year(it)
        rec = {
            "index": len(candidates),
            "ref_key": _slug_key(au_raw[0].get("family", "Anon") if au_raw else "Anon", yr, title),
            "title": title, "authors": " and ".join(f"{a.get('family', '')}, {a.get('given', '')}".strip(", ") for a in au_raw[:12] if a.get("family")),
            "journal": str((it.get("container-title") or [""])[0]).strip(), "year": yr,
            "volume": str(it.get("volume") or "").strip(), "pages": str(it.get("page") or "").strip(), "doi": doi,
        }
        rec["bibtex"] = _format_bibtex(rec)
        candidates.append(rec)
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"query": query, "candidates": candidates}, ensure_ascii=False, indent=2), encoding="utf-8")
    return candidates


def select_by_indices(candidates_path: Path, indices: list[int], bib_path: Path) -> dict[str, Any]:
    cands = (json.loads(candidates_path.read_text(encoding="utf-8"))).get("candidates") or []
    existing = bib_path.read_text(encoding="utf-8", errors="ignore") if bib_path.is_file() else ""
    existing_dois = {e["fields"].get("doi", "").lower() for e in _iter_bib_entries(existing) if e["fields"].get("doi")}
    added, skipped, chunks = [], [], []
    for idx in indices:
        if not (0 <= idx < len(cands)):
            raise ValueError(f"Index {idx} out of range (0..{len(cands) - 1})")
        c = cands[idx]
        if c["doi"].lower() in existing_dois:
            skipped.append(c["ref_key"])
            continue
        chunks.append(c["bibtex"])
        existing_dois.add(c["doi"].lower())
        added.append(c["ref_key"])
    if chunks:
        bib_path.parent.mkdir(parents=True, exist_ok=True)
        bib_path.write_text(existing + ("\n" if existing and not existing.endswith("\n\n") else "") + "\n".join(chunks), encoding="utf-8")
    return {"ok": True, "added": added, "skipped_duplicates": skipped, "bib": str(bib_path)}


def write_verified_json(entries: list[dict[str, Any]], out_path: Path, verified_keys: set[str] | None = None) -> Path:
    vkeys = verified_keys if verified_keys is not None else set()
    recs = []
    for e in entries:
        f = e["fields"]
        doi, exempt = f.get("doi", "").strip(), is_doi_exempt(e["type"], e["key"], f)
        if not doi and not exempt:
            continue
        is_cr = bool(doi and _is_valid_journal_doi(doi) and e["key"] in vkeys)
        recs.append({
            "citation_key": e["key"], "title": f.get("title", e["key"]), "authors": f.get("author", ""),
            "journal": f.get("journal") or f.get("booktitle", ""), "year": f.get("year", ""),
            "doi": doi, "doi_verified": is_cr,
            "doi_exempt": bool(exempt and not doi), "exempt_reason": exempt if not doi else "",
            "verified_via": "crossref" if is_cr else ("syntax_only" if doi else "exempt_rule"),
        })
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {"schema_version": "citations.v1", "generated_at": datetime.now(timezone.utc).isoformat()}
    if out_path.is_file():
        try:
            old = json.loads(out_path.read_text(encoding="utf-8"))
            if isinstance(old, dict):
                for keep_k in ("project_id", "background_only_preprints"):
                    if keep_k in old:
                        payload[keep_k] = old[keep_k]
        except Exception:
            pass
    payload.update({"total": len(recs), "citations": recs})
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


def _load_verified_key_doi(path: Path | None) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path or not path.is_file(): return out
    try:
        prev = json.loads(path.read_text(encoding="utf-8"))
        for c in (prev.get("citations") or prev.get("verified_entries") or [] if isinstance(prev, dict) else []):
            if isinstance(c, dict) and (c.get("doi_verified") is True or c.get("verified_via") == "crossref"):
                rk, doi = str(c.get("citation_key") or c.get("key") or "").strip(), str(c.get("doi") or "").strip().lower()
                if rk and doi: out[rk] = doi
    except Exception: pass
    return out


def audit_bib(bib_path: Path, out_verified: Path | None = None) -> dict[str, Any]:
    entries = _iter_bib_entries(bib_path.read_text(encoding="utf-8", errors="ignore"))
    missing_doi, bad_doi, exempt_doi, dup_keys, dup_dois, seen_keys, seen_dois = [], [], [], [], [], set(), set()
    for e in entries:
        if e["key"].lower() in seen_keys: dup_keys.append(e["key"])
        seen_keys.add(e["key"].lower())
        doi = e["fields"].get("doi", "").strip()
        if doi:
            if not _is_valid_journal_doi(doi): bad_doi.append({"key": e["key"], "doi": doi})
            elif doi.lower() in seen_dois: dup_dois.append({"key": e["key"], "doi": doi})
            seen_dois.add(doi.lower())
        elif is_doi_exempt(e["type"], e["key"], e["fields"]): exempt_doi.append(e["key"])
        else: missing_doi.append(e["key"])
    passed = bool(entries) and not (missing_doi or bad_doi or dup_keys or dup_dois)
    if out_verified and passed:
        prev = _load_verified_key_doi(out_verified)
        kept = {e["key"] for e in entries if (d := e["fields"].get("doi", "").strip().lower()) and prev.get(e["key"]) == d}
        write_verified_json(entries, out_verified, verified_keys=kept)
    return {"gate": "citation_doi_audit", "passed": passed, "total_entries": len(entries), "missing_doi": missing_doi, "bad_doi": bad_doi, "exempt_doi": exempt_doi, "duplicate_keys": dup_keys, "duplicate_dois": dup_dois}


def _first_surname(author: str) -> str:
    first = re.split(r"\band\b", author or "", maxsplit=1)[0].strip()
    return _norm_text(first.split(",", 1)[0] if "," in first else (first.split()[-1] if first.split() else ""))


def _crossref_query_items(title: str, surname: str) -> list[dict[str, Any]]:
    params = {"query.title": re.sub(r"[{}]", "", title), "rows": 5, "select": "DOI,title,author,issued,container-title,type", "mailto": _crossref_mailto()}
    if surname:
        params["query.author"] = surname
    url = f"https://api.crossref.org/works?{urllib.parse.urlencode(params)}"
    for attempt in range(3):
        try:
            return (_cr_get_json(url, timeout=20).get("message") or {}).get("items") or []
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                time.sleep(2.5 * (attempt + 1))
                continue
            raise
    return []


def _match_best_crossref(title: str, surname: str, year: str, items: list[dict[str, Any]]) -> dict[str, Any] | None:
    ntitle, best = _norm_text(title), None
    for it in items:
        cr_title, cr_doi, cr_type = str((it.get("title") or [""])[0]).strip(), str(it.get("DOI") or "").strip(), str(it.get("type") or "")
        if not _is_valid_journal_doi(cr_doi) or cr_type in ("posted-content", "peer-review", "component") or any(w in cr_title.lower() for w in ("corrigendum", "erratum")):
            continue
        sim = difflib.SequenceMatcher(None, ntitle, _norm_text(cr_title)).ratio()
        cr_authors = [_norm_text(a.get("family", "")) for a in (it.get("author") or []) if a.get("family")]
        auth_ok = bool(surname and any(surname == a or surname in a or a in surname for a in cr_authors))
        cr_yr = _safe_cr_year(it)
        yr_diff = abs(int(year) - int(cr_yr)) if (year.isdigit() and cr_yr.isdigit()) else 99
        score = sim + (0.15 if auth_ok else -0.25) + (0.08 if yr_diff <= 1 else (-0.15 if yr_diff > 2 else 0.0))
        if best is None or score > best["score"]:
            best = {"doi": cr_doi, "sim": round(sim, 3), "auth_ok": auth_ok, "yr_diff": yr_diff, "score": score}
    return best if (best and best["sim"] >= 0.86 and best["auth_ok"] and best["yr_diff"] <= 2) else None


def _verify_doi_crossref(doi: str, title: str, surname: str, year: str, fetcher: Callable[[str, str], list[dict[str, Any]]] | None = None) -> bool:
    if not _is_valid_journal_doi(doi): return False
    if fetcher is not None:
        items = fetcher(title, surname)
    else:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(doi, safe='')}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=_UA), timeout=20) as resp:
            msg = json.loads(resp.read().decode("utf-8")).get("message")
            items = [msg] if isinstance(msg, dict) else []
    ntitle = _norm_text(title)
    for it in items:
        cr_doi, cr_title, cr_type = str(it.get("DOI") or "").strip(), str((it.get("title") or [""])[0]).strip(), str(it.get("type") or "")
        if not _is_valid_journal_doi(cr_doi) or cr_doi.lower() != doi.lower() or cr_type in ("posted-content", "peer-review", "component"): continue
        sim = difflib.SequenceMatcher(None, ntitle, _norm_text(cr_title)).ratio() if ntitle and cr_title else 0.0
        cr_auth = [_norm_text(a.get("family", "")) for a in (it.get("author") or []) if a.get("family")]
        auth_ok = bool(surname and any(surname == a or surname in a or a in surname for a in cr_auth))
        if sim >= 0.75 or auth_ok: return True
    return False


def enrich_bib_dois(bib_path: Path, write: bool = False, out_verified: Path | None = None, fetcher: Callable[[str, str], list[dict[str, Any]]] | None = None, delay_s: float = 0.85) -> dict[str, Any]:
    raw = bib_path.read_text(encoding="utf-8", errors="ignore")
    eol, entries, query_fn = ("\r\n" if "\r\n" in raw else "\n"), _iter_bib_entries(raw), (fetcher or _crossref_query_items)
    enriched, exempt_list, unresolved, already, replacements = [], [], [], 0, []
    prev_map = _load_verified_key_doi(out_verified)
    verified_keys = {e["key"] for e in entries if (d := e["fields"].get("doi", "").strip().lower()) and prev_map.get(e["key"]) == d}
    for e in entries:
        f, title, surname = e["fields"], e["fields"].get("title", ""), _first_surname(e["fields"].get("author", ""))
        if _is_valid_journal_doi(f.get("doi", "")):
            already += 1
            if e["key"] not in verified_keys:
                try:
                    if _verify_doi_crossref(f["doi"].strip(), title, surname, f.get("year", ""), fetcher=fetcher): verified_keys.add(e["key"])
                except Exception: pass
                if fetcher is None and delay_s > 0: time.sleep(delay_s)
            continue
        if (ex_reason := is_doi_exempt(e["type"], e["key"], f)):
            exempt_list.append({"key": e["key"], "reason": ex_reason}); continue
        try: hit = _match_best_crossref(title, surname, f.get("year", ""), query_fn(title, surname))
        except Exception as exc: unresolved.append({"key": e["key"], "reason": f"error: {exc}"}); continue
        if fetcher is None and delay_s > 0: time.sleep(delay_s)
        if hit:
            enriched.append({"key": e["key"], "doi": hit["doi"], "sim": hit["sim"]}); verified_keys.add(e["key"]); f["doi"] = hit["doi"]
            body = raw[e["start"] : e["end"] - 1].rstrip()
            replacements.append((e["start"], e["end"], f"{body}{'' if body.endswith(',') else ','}{eol}  doi       = {{{hit['doi']}}}{eol}}}"))
        else: unresolved.append({"key": e["key"], "reason": "unverified_or_no_doi"})
    if write and replacements:
        buf, cursor, tmp_path = [], 0, None
        for s, end_i, rep in replacements: buf.extend((raw[cursor:s], rep)); cursor = end_i
        buf.append(raw[cursor:])
        try:
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", newline="", dir=str(bib_path.parent), prefix=".bib_", suffix=".tmp", delete=False) as tf:
                tf.write("".join(buf)); tmp_path = Path(tf.name)
            os.replace(tmp_path, bib_path)
        except Exception:
            if tmp_path and tmp_path.exists(): tmp_path.unlink(missing_ok=True)
            raise
    if out_verified: write_verified_json(entries, out_verified, verified_keys=verified_keys)
    return {"gate": "citation_doi_enrich", "written": bool(write and replacements), "already_had_doi": already, "enriched_count": len(enriched), "enriched": enriched, "exempt": exempt_list, "unresolved": unresolved}


def _run_self_test() -> int:
    with tempfile.TemporaryDirectory(prefix="cite_shield_") as td:
        tmp = Path(td)
        cand_file = tmp / "sources" / "cands.json"
        cand_file.parent.mkdir(parents=True)
        sample = [
            {"index": 0, "ref_key": "Alpha2021Methods", "title": "Reproducible Verification Methods", "authors": "Alpha, A.", "journal": "J. Open Sci.", "year": "2021", "doi": "10.1000/jos.12345"},
            {"index": 1, "ref_key": "Beta2019Benchmark", "title": "Cross-Domain Benchmark Study", "authors": "Beta, B.", "journal": "Meas. Sci.", "year": "2019", "doi": "10.1000/ms.2019.001"},
        ]
        for s in sample:
            s["bibtex"] = _format_bibtex(s)
        cand_file.write_text(json.dumps({"query": "benchmark", "candidates": sample}), encoding="utf-8")
        bib = tmp / "references.bib"
        assert select_by_indices(cand_file, [0, 1], bib)["added"] == ["Alpha2021Methods", "Beta2019Benchmark"]
        assert select_by_indices(cand_file, [0], bib)["added"] == [] and audit_bib(bib)["passed"] is True
        mix_bib = tmp / "mix.bib"
        mix_bib.write_text("@comment{ignored}\n@article{Gamma2024,\n  author={G{\\'a}mma, Claire},\n  title={{Multi-line\n    benchmark protocol}},\n  year={2024}\n}\n% trailing }\n@misc{ISO9001,\n  title={{ISO 9001:2015 Quality systems}},\n  year={2015}\n}\n@article{Classic1948,\n  author={Classic, E.},\n  title={{Foundational theory}},\n  year={1948}\n}\n@article{Fake2025,\n  author={Ghost, A.},\n  title={{Hallucinated Paper}},\n  year={2025}\n}\n", encoding="utf-8")
        mock_fetch = lambda t, s: [{"DOI": "10.1000/j.bench.2024.00001", "title": ["Multi-line benchmark protocol"], "author": [{"family": "Gámma"}], "issued": {"date-parts": [[2024]]}, "type": "journal-article"}] if "benchmark" in t.lower() else []
        ver_json = tmp / "citations_verified.json"
        ver_json.write_text(json.dumps({"project_id": "demo_keep", "background_only_preprints": ["arXiv:2501.00001"]}), encoding="utf-8")
        enr = enrich_bib_dois(mix_bib, write=True, out_verified=ver_json, fetcher=mock_fetch, delay_s=0.0)
        assert enr["enriched_count"] == 1 and len(enr["exempt"]) == 2 and len(enr["unresolved"]) == 1 and ver_json.is_file()
        ver_obj = json.loads(ver_json.read_text(encoding="utf-8"))
        assert ver_obj.get("project_id") == "demo_keep" and ver_obj.get("background_only_preprints") == ["arXiv:2501.00001"]
        ver_map = {c["citation_key"]: c["doi_verified"] for c in ver_obj["citations"]}
        assert ver_map == {"Gamma2024": True, "ISO9001": False, "Classic1948": False}
        esc_bib = tmp / "esc.bib"
        esc_bib.write_text("@article{A, doi={10.1016/j.a\\_1}}\n@misc{B, doi={10.48550/arXiv.2501.00001}}\n@misc{C, doi={10.1101/2024.01.01.123}}\n@misc{D, doi={10.2139/ssrn.4567890}}\n", encoding="utf-8")
        assert len(audit_bib(esc_bib)["bad_doi"]) == 4
        off_ver = tmp / "offline_verified.json"
        assert audit_bib(bib, out_verified=off_ver)["passed"] is True
        assert all(r["doi_verified"] is False and r["verified_via"] == "syntax_only" for r in json.loads(off_ver.read_text(encoding="utf-8"))["citations"])
        # Existing-DOI Crossref verification + audit_bib preservation
        verify_fetch = lambda t, s: [{"DOI": "10.1000/jos.12345", "title": ["Reproducible Verification Methods"], "author": [{"family": "Alpha"}], "type": "journal-article"}] if "verification" in t.lower() else []
        enrich_bib_dois(bib, write=False, out_verified=off_ver, fetcher=verify_fetch, delay_s=0.0)
        assert {c["citation_key"]: c["doi_verified"] for c in json.loads(off_ver.read_text(encoding="utf-8"))["citations"]} == {"Alpha2021Methods": True, "Beta2019Benchmark": False}
        assert audit_bib(bib, out_verified=off_ver)["passed"] is True
        assert {c["citation_key"]: c["doi_verified"] for c in json.loads(off_ver.read_text(encoding="utf-8"))["citations"]} == {"Alpha2021Methods": True, "Beta2019Benchmark": False}
    print("[PASS] cite_index_shield.py self-test (select + dedup + audit + exempt + enrich + doi-verify + preserve)")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Integer-index anti-hallucination citation shield"); sub = p.add_subparsers(dest="cmd", required=True); sub.add_parser("self-test")
    ps = sub.add_parser("search"); ps.add_argument("--query", required=True); ps.add_argument("--limit", type=int, default=8); ps.add_argument("--out", required=True)
    pl = sub.add_parser("select"); pl.add_argument("--candidates", required=True); pl.add_argument("--indices", required=True); pl.add_argument("--bib", required=True)
    pa = sub.add_parser("audit"); pa.add_argument("--bib", required=True); pa.add_argument("--out-verified", default="")
    pe = sub.add_parser("enrich"); pe.add_argument("--bib", required=True); pe.add_argument("--write", action="store_true"); pe.add_argument("--out-verified", default=""); pe.add_argument("--delay", type=float, default=0.85)
    args = p.parse_args(argv)
    if args.cmd == "self-test": return _run_self_test()
    if args.cmd == "search":
        res = search_crossref(args.query, args.limit, Path(args.out))
        print(json.dumps({"count": len(res), "candidates": [{k: v for k, v in c.items() if k != "bibtex"} for c in res]}, ensure_ascii=False, indent=2)); return 0
    if args.cmd == "select":
        print(json.dumps(select_by_indices(Path(args.candidates), [int(x.strip()) for x in args.indices.split(",") if x.strip()], Path(args.bib)), ensure_ascii=False, indent=2)); return 0
    if args.cmd == "audit":
        res = audit_bib(Path(args.bib), Path(args.out_verified) if args.out_verified else None)
        print(json.dumps(res, ensure_ascii=False, indent=2)); return 0 if res["passed"] else 1
    if args.cmd == "enrich":
        res = enrich_bib_dois(Path(args.bib), write=args.write, out_verified=Path(args.out_verified) if args.out_verified else None, delay_s=args.delay)
        print(json.dumps(res, ensure_ascii=False, indent=2)); return 0 if not res["unresolved"] else 2
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
