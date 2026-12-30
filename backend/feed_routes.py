"""Research Feed & Literature Collections API (Offline-First, Opt-In OpenAlex/arXiv Fetch, Last-Seen Anchor)."""
from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import db_core as db

router = APIRouter(prefix="/api/feed", tags=["feed"])
_MAX_FETCH_PER_RUN = 15


class TopicCreateReq(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    keywords: str = Field(..., min_length=1, max_length=240)

    @field_validator("name", "keywords")
    @classmethod
    def _non_blank(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("字段不能为空白")
        return s


class ArticleCreateReq(BaseModel):
    title: str = Field(..., min_length=2, max_length=400)
    doi: str = Field(default="", max_length=120)
    authors: str = Field(default="", max_length=400)
    venue: str = Field(default="", max_length=160)
    published_at: str = Field(default="", max_length=32)
    abstract: str = Field(default="", max_length=2000)
    url: str = Field(default="", max_length=400)
    topic_name: str = Field(default="手动收藏", max_length=80)
    is_saved: bool = True

    @field_validator("title")
    @classmethod
    def _v_title(cls, v: str) -> str:
        s = v.strip()
        if len(s) < 2:
            raise ValueError("论文标题至少需要 2 个有效字符")
        return s


class ArticlePatchReq(BaseModel):
    is_read: bool | None = None
    is_saved: bool | None = None
    note: str | None = Field(default=None, max_length=2000)


class AnchorReq(BaseModel):
    article_id: int


import ipaddress
import socket
import urllib.error


_MAX_UPSTREAM_BYTES = 2 * 1024 * 1024
_CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(newurl, code, "Redirect blocked by security policy", headers, fp)


_SAFE_OPENER = urllib.request.build_opener(_NoRedirectHandler())


def _safe_read_url(req: urllib.request.Request, timeout: int = 10) -> bytes:
    with _SAFE_OPENER.open(req, timeout=timeout) as resp:
        raw = resp.read(_MAX_UPSTREAM_BYTES + 1)
    if len(raw) > _MAX_UPSTREAM_BYTES:
        raise ValueError("Upstream response exceeds 2 MiB safety limit")
    return raw


def _is_forbidden_ip_literal(host: str) -> bool:
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # Catch alternate IPv4 notations (decimal 2130706433, hex 0x7f000001, shorthand 127.1)
        try:
            ip = ipaddress.IPv4Address(socket.inet_aton(host))
        except OSError:
            return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_loopback or ip.is_private or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
        return True
    if isinstance(ip, ipaddress.IPv4Address) and ip in _CGNAT_NET:
        return True
    return False


def _safe_http_url(raw: str) -> str:
    s = (raw or "").strip()
    if not s:
        return ""
    try:
        parsed = urllib.parse.urlparse(s)
    except ValueError:
        return ""
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme.lower() not in {"http", "https"} or not host or host in {"localhost", "localhost.localdomain"}:
        return ""
    if _is_forbidden_ip_literal(host):
        return ""
    return s[:400]


def _norm_doi(raw: str) -> str:
    s = (raw or "").strip().lower()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s)
    return s.strip()


def _dedup_key(doi: str, title: str) -> str:
    nd = _norm_doi(doi)
    if nd:
        return f"doi:{nd}"
    norm_t = re.sub(r"\W+", "", (title or "").lower())
    return "title:" + hashlib.sha1(norm_t.encode("utf-8")).hexdigest()[:16]


def _fetch_openalex(keywords: str, limit: int = 8) -> list[dict[str, Any]]:
    q = urllib.parse.quote(keywords)
    url = f"https://api.openalex.org/works?search={q}&per-page={limit}&sort=publication_date:desc"
    req = urllib.request.Request(url, headers={"User-Agent": "Lumen/1.0 (+https://github.com)"})
    data = json.loads(_safe_read_url(req, timeout=10).decode("utf-8", errors="ignore"))
    out: list[dict[str, Any]] = []
    for w in data.get("results") or []:
        title = str(w.get("title") or "").strip()
        if not title:
            continue
        authors = ", ".join(
            str((a.get("author") or {}).get("display_name") or "")
            for a in (w.get("authorships") or [])[:5]
            if (a.get("author") or {}).get("display_name")
        )
        src = ((w.get("primary_location") or {}).get("source") or {}).get("display_name") or ""
        doi = _norm_doi(str(w.get("doi") or ""))
        out.append({
            "title": title,
            "doi": doi,
            "authors": authors,
            "venue": str(src),
            "published_at": str(w.get("publication_date") or w.get("publication_year") or ""),
            "abstract": "",
            "url": _safe_http_url(f"https://doi.org/{doi}" if doi else str(w.get("id") or "")),
            "source": "openalex",
        })
    return out


def _fetch_arxiv(keywords: str, limit: int = 7) -> list[dict[str, Any]]:
    q = urllib.parse.quote(f"all:{keywords}")
    url = f"https://export.arxiv.org/api/query?search_query={q}&start=0&max_results={limit}&sortBy=submittedDate&sortOrder=descending"
    req = urllib.request.Request(url, headers={"User-Agent": "Lumen/1.0 (+https://github.com)"})
    raw = _safe_read_url(req, timeout=10)
    enc = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
    decoded_upper = raw.decode(enc, errors="ignore").upper()
    if "<!DOCTYPE" in decoded_upper or "<!ENTITY" in decoded_upper:
        raise ValueError("Rejected XML containing DTD or ENTITY declarations")
    root = ET.fromstring(raw)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    out: list[dict[str, Any]] = []
    for entry in root.findall("a:entry", ns):
        title = re.sub(r"\s+", " ", (entry.findtext("a:title", default="", namespaces=ns) or "")).strip()
        if not title:
            continue
        authors = ", ".join(
            (a.findtext("a:name", default="", namespaces=ns) or "").strip()
            for a in entry.findall("a:author", ns)[:5]
        )
        summary = re.sub(r"\s+", " ", (entry.findtext("a:summary", default="", namespaces=ns) or "")).strip()[:600]
        pub = (entry.findtext("a:published", default="", namespaces=ns) or "")[:10]
        link = (entry.findtext("a:id", default="", namespaces=ns) or "").strip()
        out.append({
            "title": title, "doi": "", "authors": authors, "venue": "arXiv (预印本)",
            "published_at": pub, "abstract": summary, "url": _safe_http_url(link), "source": "arxiv",
        })
    return out


@router.get("/topics")
def api_list_topics() -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        items = [dict(r) for r in conn.execute("SELECT * FROM feed_topics ORDER BY id DESC").fetchall()]
    return {"ok": True, "items": items}


@router.post("/topics")
def api_create_topic(req: TopicCreateReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute(
            "INSERT INTO feed_topics(name, keywords, enabled, created_at) VALUES(?, ?, 1, ?)",
            (req.name.strip(), req.keywords.strip(), db.now_iso()),
        )
        row = dict(conn.execute("SELECT * FROM feed_topics WHERE id = ?", (cur.lastrowid,)).fetchone())
    return {"ok": True, "item": row}


@router.delete("/topics/{topic_id}")
def api_delete_topic(topic_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM feed_topics WHERE id = ?", (topic_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定研究方向")
    return {"ok": True, "deleted_id": topic_id}


@router.get("/articles")
def api_list_articles(
    only_unread: bool = Query(default=False),
    only_saved: bool = Query(default=False),
    topic: str = Query(default=""),
    q: str = Query(default=""),
    limit: int = Query(default=120, ge=1, le=500),
) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        clauses, params = [], []
        if only_unread:
            clauses.append("is_read = 0")
        if only_saved:
            clauses.append("is_saved = 1")
        if topic.strip():
            clauses.append("topic_name = ?")
            params.append(topic.strip())
        if q.strip():
            like = f"%{q.strip()}%"
            clauses.append("(title LIKE ? OR authors LIKE ? OR venue LIKE ? OR doi LIKE ? OR note LIKE ?)")
            params.extend([like, like, like, like, like])
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        items = [dict(r) for r in conn.execute(f"SELECT * FROM feed_articles{where} ORDER BY discovered_at DESC, id DESC LIMIT ?", [*params, limit]).fetchall()]
        for it in items:
            it["url"] = _safe_http_url(str(it.get("url") or ""))
        unread = conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_read = 0").fetchone()[0]
        saved = conn.execute("SELECT COUNT(*) FROM feed_articles WHERE is_saved = 1").fetchone()[0]
    anchor = db.get_pref("feed_last_seen_id", "")
    return {"ok": True, "items": items, "unread_count": unread, "saved_count": saved, "last_seen_id": int(anchor) if anchor.isdigit() else 0}


@router.post("/articles")
def api_add_article(req: ArticleCreateReq) -> dict[str, Any]:
    doi = _norm_doi(req.doi)
    dk = _dedup_key(doi, req.title)
    safe_url = _safe_http_url(req.url)
    now = db.now_iso()
    with db._LOCK, db.connect() as conn:
        conn.execute(
            """
            INSERT INTO feed_articles(dedup_key, doi, title, authors, venue, published_at, abstract, url, source, topic_name, is_read, is_saved, discovered_at)
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, 'manual', ?, 0, ?, ?)
            ON CONFLICT(dedup_key) DO UPDATE SET is_saved = CASE WHEN excluded.is_saved = 1 THEN 1 ELSE feed_articles.is_saved END
            """,
            (dk, doi, req.title.strip(), req.authors.strip(), req.venue.strip(), req.published_at.strip(), req.abstract.strip(), safe_url, req.topic_name.strip() or "手动收藏", 1 if req.is_saved else 0, now),
        )
        row = dict(conn.execute("SELECT * FROM feed_articles WHERE dedup_key = ?", (dk,)).fetchone())
    return {"ok": True, "item": row}


@router.patch("/articles/{article_id}")
def api_patch_article(article_id: int, req: ArticlePatchReq) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("SELECT * FROM feed_articles WHERE id = ?", (article_id,)).fetchone()
        if not cur:
            raise HTTPException(status_code=404, detail="找不到指定文献")
        d = dict(cur)
        if req.is_read is not None:
            d["is_read"] = 1 if req.is_read else 0
        if req.is_saved is not None:
            d["is_saved"] = 1 if req.is_saved else 0
        if req.note is not None:
            d["note"] = req.note.strip()
        conn.execute("UPDATE feed_articles SET is_read=?, is_saved=?, note=? WHERE id=?", (d["is_read"], d["is_saved"], d["note"], article_id))
        row = dict(conn.execute("SELECT * FROM feed_articles WHERE id = ?", (article_id,)).fetchone())
    return {"ok": True, "item": row}


@router.delete("/articles/{article_id}")
def api_delete_article(article_id: int) -> dict[str, Any]:
    with db._LOCK, db.connect() as conn:
        cur = conn.execute("DELETE FROM feed_articles WHERE id = ?", (article_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="找不到指定文献")
    return {"ok": True, "deleted_id": article_id}


@router.post("/anchor")
def api_set_anchor(req: AnchorReq) -> dict[str, Any]:
    db.set_pref("feed_last_seen_id", str(req.article_id))
    return {"ok": True, "last_seen_id": req.article_id}


@router.post("/refresh")
def api_refresh_feed() -> dict[str, Any]:
    """Opt-in network fetch (sends ONLY user topic keywords to OpenAlex/arXiv, never local data)."""
    with db._LOCK, db.connect() as conn:
        topics = [dict(r) for r in conn.execute("SELECT * FROM feed_topics WHERE enabled = 1 ORDER BY id").fetchall()]
    if not topics:
        raise HTTPException(status_code=400, detail="请先添加至少一个研究方向与关键词后再拉取动态")
    added, errors = 0, []
    per_topic = max(3, _MAX_FETCH_PER_RUN // max(1, len(topics)))
    now = db.now_iso()
    for tp in topics:
        fetched: list[dict[str, Any]] = []
        try:
            fetched.extend(_fetch_openalex(tp["keywords"], limit=per_topic))
        except Exception:
            errors.append(f"OpenAlex({tp['name']}): 上游请求失败或响应异常")
        try:
            fetched.extend(_fetch_arxiv(tp["keywords"], limit=max(2, per_topic // 2)))
        except Exception:
            errors.append(f"arXiv({tp['name']}): 上游请求失败或响应异常")
        with db._LOCK, db.connect() as conn:
            for item in fetched[:_MAX_FETCH_PER_RUN]:
                dk = _dedup_key(item.get("doi", ""), item.get("title", ""))
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO feed_articles(dedup_key, doi, title, authors, venue, published_at, abstract, url, source, topic_name, discovered_at)
                    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (dk, item.get("doi", ""), item["title"], item.get("authors", ""), item.get("venue", ""), item.get("published_at", ""), item.get("abstract", ""), item.get("url", ""), item.get("source", "openalex"), tp["name"], now),
                )
                if cur.rowcount > 0:
                    added += 1
            conn.execute("UPDATE feed_topics SET last_checked_at = ? WHERE id = ?", (now, tp["id"]))
    return {"ok": True, "added": added, "errors": errors[:5], "refreshed_at": now}
