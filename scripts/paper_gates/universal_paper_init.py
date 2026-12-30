#!/usr/bin/env python3
"""Universal 0-to-Publish Paper Scaffolder (stdlib Python 3 only).

Usage:
  python -B universal_paper_init.py init --dir <out> --track <TRACK> --title "..." [--lang zh] [--target-lang en]
  python -B universal_paper_init.py --self-test
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
import tempfile
from typing import Any, Dict, List, Tuple

_SCRIPT_DIR = str(pathlib.Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

from universal_gate_rules import (  # noqa: E402
    CANONICAL_ITEM_IDS,
    CANONICAL_SUBMISSION_ITEMS,
    ETHICS_REQUIRED_TRACKS,
    LANG_TAG_RE,
    NON_QUANT_TRACKS,
    QUANT_TRACKS,
    TRACK_SCHEMA,
)


def build_applicability(app_map: Dict[str, Tuple[str, str]]) -> Dict[str, Dict[str, str]]:
    return {
        k: {"status": st, "na_reason": rs if st == "na" else "", "notes": rs if st == "conditional" else ""}
        for k, (st, rs) in app_map.items()
    }


def _render_markdown_docs(
    title: str, track: str, lang: str, target_lang: str, spec: Dict[str, Any]
) -> Dict[str, str]:
    name = spec["name"]
    guideline = spec["guideline"]
    ethics_cls = spec["default_ethics"]
    today = dt.date.today().isoformat()
    is_quant = track in QUANT_TRACKS

    day0 = (
        f"# S-1 零基础大白话起手式（Day 0 Intake）\n\n"
        f"- **Working Title**: {title}\n"
        f"- **Track**: `{track}` ({name})\n"
        f"- **Working Language**: `{lang}` | **Target Language**: `{target_lang}`\n\n"
        f"## 五问定位（大白话填写）\n"
        f"1. **专业/背景**：TBD\n"
        f"2. **手头设备、算力或现成数据**：TBD\n"
        f"3. **时间周期与预算**：TBD\n"
        f"4. **目标发表档次**：TBD\n"
        f"5. **最怕踩什么坑**：TBD\n\n"
        f"## AI 生成的 3 档候选方向\n"
        f"| 档位 | 方向一句话 | 第 1–4 周每周任务举例 | 可行性分级 |\n|---|---|---|---|\n"
        f"| 1. 最省事稳妥 | TBD | TBD | `独立可完成 / 需合作 / 当前不可行` |\n"
        f"| 2. 性价比均衡 | TBD | TBD | `独立可完成 / 需合作 / 当前不可行` |\n"
        f"| 3. 冲刺高档 | TBD | TBD | `独立可完成 / 需合作 / 当前不可行` |\n"
    )
    resource = (
        f"# S0.5 研究对象、材料、试样与数据获取决策（Gate 1 前必完成）\n\n"
        f"- **Title**: {title}\n"
        f"- **Track**: `{track}`\n"
        f"- **Status**: `draft`\n\n"
        f"## 1. 主资源来源、许可、成本与设备兼容性\n"
        f"- **资源类型与来源渠道**：TBD\n"
        f"- **许可协议（License / DUA）与成本预算**：TBD\n"
        f"- **设备/夹具/算力可行性核验**：TBD\n\n"
        f"## 2. 备选降级路线（Fallback）\n"
        f"- **主资源不可得时的替代方案**：TBD\n\n"
        f"## 3. 伦理与预注册分类\n"
        f"- **Classification**: `{ethics_cls}` (`irb_approved` | `iacuc_approved` | `exempt_certified` | `public_deidentified_licensed` | `na`)\n"
        f"- **Approval / Registration ID**: TBD\n"
    )
    proposal = (
        f"# Gate 1 立项拍板单（<= 1 Page Proposal）\n\n"
        f"- **Title**: {title}\n"
        f"- **Track**: `{track}` ({name})\n"
        f"- **Reporting Guideline**: {guideline}\n\n"
        f"## 1. 核心研究问题与文献缺口对比（Literature Gap / 缺口）\n"
        f"- **现有假设或瓶颈与缺口（Gap）**：TBD\n"
        f"- **可检验增量（<= 3 条）**：TBD\n\n"
        f"## 2. 三档目标刊梯队与政策核查\n"
        f"- **Reach / Target / Safety**: TBD\n"
        f"- **Target Journal AI Policy Checked (Before Gate 1)**: `pending`\n"
        f"- **Preprint Policy**: `formal_only_unless_explicitly_allowed`\n\n"
        f"## 3. 量化放弃线（Kill Criteria，>= 2 条）\n"
        f"- **Kill Criteria**: TBD\n"
        f"（仅淘汰流程不可行，不因科学阴性结果随手弃题）\n"
    )
    ai_json = json.dumps({"used": False, "categories": [], "tools": []}, ensure_ascii=False, indent=2)
    ai_log = (
        f"# Day-0 生成式 AI 使用如实台账（AI_USE_LOG）\n\n"
        f"> 从 Day 0 起如实逐项登记 AI 协助；绝不套用“仅用于语言润色”等虚假预设声明。\n"
        f"> 允许类别：`literature` | `design` | `coding` | `analysis` | `plotting` | `drafting` | `editing` | `translation` | `formatting`\n\n"
        f"- **Title**: {title}\n\n"
        f"<!-- AI_USE_LOG_JSON\n{ai_json}\n-->\n\n"
        f"| date | stage | tool_and_version | category | scope_and_human_verification |\n|---|---|---|---|---|\n"
        f"| {today} | S-1 | none | none | Initial project scaffolding; update JSON and table whenever AI is used |\n"
    )
    disc_json = json.dumps(
        {
            "disclosed_categories": [],
            "statement": "TBD: update to truthfully mirror AI_USE_LOG.md before Gate 4.",
        },
        ensure_ascii=False,
        indent=2,
    )
    verdict_json = json.dumps(
        {
            "reviewer_context_isolated": False,
            "fatal_p0": 1,
            "unwaived_major_p1": 1,
            "minor_nit": 0,
            "waiver_notes": "Pending independent Gate 4 mock peer review.",
        },
        ensure_ascii=False,
        indent=2,
    )
    rows = "\n".join(
        f"| {iid} | {'required' if iid == 'ethics_statement' and track in ETHICS_REQUIRED_TRACKS else st} | false | {rs} |"
        for iid, st, rs in CANONICAL_SUBMISSION_ITEMS
    )
    ev_note = "Quantitative ledger.json verified against target manuscript" if is_quant else "Non-quantitative track; evidence/audit_trail.md verified"
    checklist = (
        f"# S5 投稿合规自查表与终审放行单（SUBMISSION_CHECKLIST）\n\n"
        f"- **Title**: {title}\n"
        f"- **Track**: `{track}`\n"
        f"- **Evidence Mode**: {ev_note}\n\n"
        f"## AI_DISCLOSURE_STATEMENT\n"
        f"<!-- AI_DISCLOSURE_JSON\n{disc_json}\n-->\n\n"
        f"## REDTEAM_VERDICT\n"
        f"<!-- REDTEAM_VERDICT_JSON\n{verdict_json}\n-->\n\n"
        f"## CHECKLIST_ITEMS\n| item_id | status | done | reason |\n|---|---|---|---|\n{rows}\n\n"
        f"## VOR_VERIFICATION (S6 -> S7)\n"
        f"- `galley_proof_signed`: false\n"
        f"- `online_first_checked`: false\n"
        f"- `vor_doi`: TBD\n"
        f"- `volume_issue_pages`: TBD\n"
    )
    docs: Dict[str, str] = {
        "DAY0_INTAKE.md": day0,
        "RESOURCE_PLAN.md": resource,
        "PROPOSAL.md": proposal,
        "AI_USE_LOG.md": ai_log,
        "SUBMISSION_CHECKLIST.md": checklist,
    }
    if track in NON_QUANT_TRACKS:
        mode = "Proof Dependency Chain & Primary-Source Collation Audit" if track == "E_THEORY" else "Dual-Coding, Saturation & Triangulation Audit Trail"
        docs["evidence/audit_trail.md"] = (
            f"# Gate 2 Alternative Evidence Audit Trail ({track})\n\n"
            f"- **Title**: {title}\n"
            f"- **Audit Mode**: {mode}\n\n"
            f"## Audit Record\n"
            f"<!-- Document complete proof steps / archival primary-source collation or dual-coding agreement before Gate 2. -->\n"
            f"TBD\n"
        )
    return docs


def scaffold_project(
    out_dir: pathlib.Path,
    track: str,
    title: str,
    lang: str = "zh",
    target_lang: str = "en",
    force: bool = False,
) -> pathlib.Path:
    if track not in TRACK_SCHEMA:
        raise ValueError(f"Unsupported track '{track}'. Choose from: {', '.join(sorted(TRACK_SCHEMA))}")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("--title must be a non-empty string")
    if not isinstance(lang, str) or not LANG_TAG_RE.match(lang):
        raise ValueError(f"Invalid --lang '{lang}'; use BCP-47 language tag (e.g. zh, en, de, fr)")
    if not isinstance(target_lang, str) or not LANG_TAG_RE.match(target_lang):
        raise ValueError(f"Invalid --target-lang '{target_lang}'; use BCP-47 language tag (e.g. en, zh, de, fr)")

    spec = TRACK_SCHEMA[track]
    app_map = spec["applicability"]
    ledger_applicable = track in QUANT_TRACKS

    json_files: Dict[str, Any] = {
        "ledger.json": {
            "schema_version": "2.1",
            "track": track,
            "applicable": ledger_applicable,
            "na_reason": "" if ledger_applicable else app_map["ledger_numeric"][1],
            "evidence_mode": (
                "quantitative_ssot"
                if ledger_applicable
                else ("proof_or_archival_chain" if track == "E_THEORY" else "qualitative_coding_audit")
            ),
            "metrics": {},
        },
        "citations_registry.json": {
            "schema_version": "2.1",
            "allowed_credentials": ["doi", "pmid", "isbn", "standard_id", "archive_id", "official_url"],
            "citations": [],
        },
        "workflow_state.json": {
            "schema_version": "2.1",
            "title": title.strip(),
            "track": track,
            "working_lang": lang,
            "target_lang": target_lang,
            "ethics_classification": spec["default_ethics"],
            "ethics_reason": spec["default_ethics_reason"],
            "journal_ai_policy_checked": False,
            "applicability": build_applicability(app_map),
            "gates": {
                "gate1": {"status": "pending", "note": "S0 proposal + S0.5 verified resource plan + journal AI policy + >=1 citation"},
                "gate2": {"status": "pending", "note": "S2 quantitative ledger or non-quant evidence/audit_trail.md locked"},
                "gate3a": {"status": "pending", "note": "S4 native-language manuscript (draft_native) locked"},
                "gate3b": {"status": "pending", "note": "S4 target-language manuscript (main) + numeric grounding locked"},
                "gate4_submission": {"status": "pending", "note": "S5 isolated redteam (0 P0, 0 P1) + 12-item checklist + truthful AI disclosure"},
                "published_vor": {"status": "pending", "note": "S6->S7 Galley proof, Online First/VoR verified, final DOI & archival release"},
            },
        },
    }

    all_files = _render_markdown_docs(title.strip(), track, lang, target_lang, spec)
    for k, obj in json_files.items():
        all_files[k] = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"

    planned = [(out_dir / rel, content) for rel, content in all_files.items()]
    if not force:
        conflicts = [str(p) for p, _ in planned if p.exists() or p.is_symlink()]
        if conflicts:
            raise FileExistsError(
                f"Pre-flight aborted (zero files written); existing target(s): {', '.join(conflicts)} (use --force to overwrite)"
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manuscript").mkdir(exist_ok=True)
    (out_dir / "evidence").mkdir(exist_ok=True)
    for fpath, content in planned:
        fpath.parent.mkdir(parents=True, exist_ok=True)
        fpath.write_text(content, encoding="utf-8")
    return out_dir


def run_self_test() -> int:
    checks = 0
    fixtures = 0

    def expect(cond: bool, msg: str) -> None:
        nonlocal checks
        checks += 1
        if not cond:
            raise RuntimeError(f"Self-test failure: {msg}")

    base_files = (
        "DAY0_INTAKE.md", "RESOURCE_PLAN.md", "PROPOSAL.md", "AI_USE_LOG.md",
        "SUBMISSION_CHECKLIST.md", "ledger.json", "citations_registry.json", "workflow_state.json",
    )
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for tr in sorted(TRACK_SCHEMA):
            fixtures += 1
            tlang = "zh-Hans-CN" if tr == "E_THEORY" else ("de" if tr == "D_QUAL" else "en")
            p = scaffold_project(root / tr, tr, f"Test Paper {tr}", lang="zh", target_lang=tlang)
            expect(all((p / ef).is_file() for ef in base_files), f"Missing scaffold files for {tr}")
            st = json.loads((p / "workflow_state.json").read_text(encoding="utf-8-sig"))
            ld = json.loads((p / "ledger.json").read_text(encoding="utf-8-sig"))
            res_txt = (p / "RESOURCE_PLAN.md").read_text(encoding="utf-8-sig")
            chk_txt = (p / "SUBMISSION_CHECKLIST.md").read_text(encoding="utf-8-sig")
            expect(st["target_lang"] == tlang, f"Wrong target_lang for {tr}")
            expect(st["journal_ai_policy_checked"] is False, f"journal_ai_policy_checked must start false for {tr}")
            expect(all(v["status"] == "pending" for v in st["gates"].values()), f"All gates must start pending for {tr}")
            expect("`draft`" in res_txt and "verified" not in res_txt.lower(), f"RESOURCE_PLAN must start draft for {tr}")
            expect("| true |" not in chk_txt, f"No checklist item may start true for {tr}")
            expect(all(f"| {iid} |" in chk_txt for iid in CANONICAL_ITEM_IDS), f"Missing canonical item in checklist for {tr}")
            exp_eth_st = "required" if tr in ETHICS_REQUIRED_TRACKS else "conditional"
            expect(f"| ethics_statement | {exp_eth_st} | false |" in chk_txt, f"Wrong ethics_statement status for {tr}")
            if tr in NON_QUANT_TRACKS:
                expect(ld["applicable"] is False and len(ld["na_reason"]) >= 10, f"Non-quant ledger flag wrong for {tr}")
                expect((p / "evidence" / "audit_trail.md").is_file(), f"Missing audit_trail.md scaffold for {tr}")
            else:
                expect(ld["applicable"] is True, f"Quant ledger must be applicable for {tr}")
            if tr == "C_RCT":
                expect(st["ethics_classification"] == "irb_approved", "C_RCT must default to irb_approved")
            if tr == "D_QUAL":
                expect(st["applicability"]["proof_or_archival_chain"]["status"] == "required", "D_QUAL proof_or_archival_chain must be required")
            if tr == "D_REVIEW":
                expect(st["ethics_classification"] == "exempt_certified", "D_REVIEW must default to exempt_certified")

        fixtures += 1
        conflict_dir = root / "conflict_case"
        conflict_dir.mkdir()
        (conflict_dir / "workflow_state.json").write_text("{}", encoding="utf-8")
        raised = False
        try:
            scaffold_project(conflict_dir, "A1", "Conflict Test", lang="zh", target_lang="en", force=False)
        except FileExistsError:
            raised = True
        expect(raised, "Expected FileExistsError on pre-flight conflict")
        expect(not (conflict_dir / "DAY0_INTAKE.md").exists(), "Partial file DAY0_INTAKE.md written despite conflict")
        expect(not (conflict_dir / "manuscript").exists(), "manuscript/ dir created despite pre-flight conflict")

        fixtures += 1
        scaffold_project(conflict_dir, "A1", "Conflict Overwrite", lang="en", target_lang="fr", force=True)
        expect((conflict_dir / "DAY0_INTAKE.md").is_file(), "Force overwrite failed to create files")

    print(f"SELF-TEST PASS: universal_paper_init.py verified {fixtures} fixtures ({checks} checks).")
    return 0


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Universal 0-to-Publish Paper Scaffolder")
    parser.add_argument("--self-test", action="store_true", help="Run built-in self-test suite")
    sub = parser.add_subparsers(dest="cmd")
    p_init = sub.add_parser("init", help="Scaffold a new standalone paper directory")
    p_init.add_argument("--dir", required=True, dest="out_dir")
    p_init.add_argument("--track", required=True, choices=sorted(TRACK_SCHEMA))
    p_init.add_argument("--title", required=True)
    p_init.add_argument("--lang", default="zh")
    p_init.add_argument("--target-lang", default="en", dest="target_lang")
    p_init.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if args.cmd == "init":
        out = scaffold_project(
            pathlib.Path(args.out_dir), args.track, args.title, args.lang, args.target_lang, force=args.force
        )
        print(f"OK: Initialized {args.track} paper workspace ({args.lang} -> {args.target_lang}) at {out}")
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
