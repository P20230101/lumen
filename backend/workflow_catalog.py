"""Static Catalog & Blueprint Builder for Lumen Universal 0-to-Publish Workflow."""
from __future__ import annotations

from typing import Any

WRITING_BASE_CORE = "docs/writing_base/00_通用全环节专家写作底座.md"
WRITING_PLUGIN_TEMPLATE = "docs/writing_base/99_单刊蒸馏插件模板.md"
WRITING_JOURNAL_SLOT = "docs/writing_base/journals/<slug>__<article_type>.md"

ETHICS_LABELS: dict[str, str] = {
    "irb_approved": "须人类伦理审批（IRB 批号）",
    "iacuc_approved": "须动物福利伦理审批（IACUC 批号）",
    "exempt_certified": "须机构伦理豁免或方案预注册",
    "public_deidentified_licensed": "公开脱敏库授权（DUA/许可）",
    "na": "不涉人/动物隐私（写明理由即可）",
}

SUBTRACKS: list[dict[str, Any]] = [
    {
        "code": "A1", "group": "eng", "name": "工程与物理实验",
        "guideline": "GUM / ISO / ASTM / ASME V&V", "ethics": "na",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "机器学习多种子",
        "writing_card": "docs/writing_base/01_工科与物理实验写作风格卡.md",
    },
    {
        "code": "A2", "group": "chem", "name": "化学合成与表征",
        "guideline": "ACS / RSC 表征规范", "ethics": "na",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "非预测类盲测集",
        "writing_card": "docs/writing_base/02_化学合成与表征写作风格卡.md",
    },
    {
        "code": "B_ML", "group": "ai", "name": "机器学习与随机训练",
        "guideline": "NeurIPS / ICML 复现规范", "ethics": "public_deidentified_licensed",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "非人体临床伦理",
        "writing_card": "docs/writing_base/03_AI与计算系统写作风格卡.md",
    },
    {
        "code": "B_SYS", "group": "ai", "name": "算法与计算系统（理论/随机化/实测）",
        "guideline": "ACM 制品复现规范", "ethics": "na",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "训练集划分与随机种子推断",
        "writing_card": "docs/writing_base/03_AI与计算系统写作风格卡.md",
    },
    {
        "code": "C_WET", "group": "bio", "name": "生医湿实验 / 动物实验",
        "guideline": "ARRIVE 2.0", "ethics": "iacuc_approved",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "机器学习盲测集",
        "writing_card": "docs/writing_base/04_生医与临床研究写作风格卡.md",
    },
    {
        "code": "C_RCT", "group": "bio", "name": "前瞻性随机对照 (RCT)",
        "guideline": "CONSORT 2025 / SPIRIT 2025 / ICH E9(R1)", "ethics": "irb_approved",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "机器学习盲测切分",
        "writing_card": "docs/writing_base/04_生医与临床研究写作风格卡.md",
    },
    {
        "code": "C_OBS", "group": "bio", "name": "观察性研究与临床预测模型",
        "guideline": "STROBE / TRIPOD+AI", "ethics": "public_deidentified_licensed",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "事后随机分组",
        "writing_card": "docs/writing_base/04_生医与临床研究写作风格卡.md",
    },
    {
        "code": "D_QUANT", "group": "social", "name": "社科定量 / 因果计量",
        "guideline": "APA JARS-Quant", "ethics": "exempt_certified",
        "ethics_label": "须机构伦理豁免或方案预注册（涉人问卷/行为实验须 IRB）",
        "evidence": "ledger.json", "evidence_label": "唯一核定数值台账",
        "na_allowed": "湿实验与动物伦理",
        "writing_card": "docs/writing_base/05_社科经管与系统综述写作风格卡.md",
    },
    {
        "code": "D_QUAL", "group": "social", "name": "社科质性 / 访谈田野",
        "guideline": "COREQ / SRQR", "ethics": "irb_approved",
        "evidence": "evidence/audit_trail.md", "evidence_label": "质性编码审计追踪",
        "na_allowed": "p 值假设检验与定量台账",
        "writing_card": "docs/writing_base/05_社科经管与系统综述写作风格卡.md",
    },
    {
        "code": "D_REVIEW", "group": "social", "name": "系统综述 (PRISMA+SWiM)",
        "guideline": "PRISMA 2020 + GRADE / SWiM", "ethics": "exempt_certified",
        "evidence": "ledger.json", "evidence_label": "筛选与证据计数台账",
        "na_allowed": "原始受试者伦理",
        "writing_card": "docs/writing_base/05_社科经管与系统综述写作风格卡.md",
    },
    {
        "code": "E_THEORY", "group": "theory", "name": "纯理论 / 数学 / 人文历史",
        "guideline": "证明依赖链 / 原典校勘规范", "ethics": "na",
        "evidence": "evidence/audit_trail.md", "evidence_label": "证明与原典审计追踪",
        "na_allowed": "实验信噪比、定量台账与配图",
        "writing_card": "docs/writing_base/06_纯理论与人文历史写作风格卡.md",
    },
]

for _s in SUBTRACKS:
    _s.setdefault("ethics_label", ETHICS_LABELS[_s["ethics"]])
    _s["writing_core"] = WRITING_BASE_CORE
    _s["writing_plugin_template"] = WRITING_PLUGIN_TEMPLATE

SUBTRACK_MAP: dict[str, dict[str, Any]] = {s["code"]: s for s in SUBTRACKS}


def build_bootstrap_blueprint(spec: dict[str, Any], target_lang: str) -> list[tuple[str, list[tuple[str, list[str]]]]]:
    """Return the fixed 4-phase / 8-step / 12-subtask research plan blueprint."""
    ev_label = (
        "冻结唯一核定结果表（ledger.json）"
        if spec["evidence"] == "ledger.json"
        else "冻结核心审计追踪（evidence/audit_trail.md）"
    )
    writing_card = spec["writing_card"]
    return [
        ("第一阶段 · 从零立项与最小小试 (S0–S1)", [
            ("S0 盘家底、找数据源与立项拍板", [
                f"落实材料/数据来源与伦理分类（{spec['ethics_label']}）",
                "核真 ≥10 篇近 3 年文献缺口、核查目标刊 AI 政策并过第 1 关",
            ]),
            (f"S1 方案设计与最小代表性小试（{spec['guideline']}）", [
                "事前写死异常剔除规则并跑通最小闭环探针",
            ]),
        ]),
        ("第二阶段 · 证据锁真与视觉呈现 (S2–S3)", [
            ("S2 数据/考据核验与锁定唯一事实源", [
                f"{ev_label}并完成前置独立排雷",
                "产出核心证据草图或论证大纲并过第 2 关拍板",
            ]),
            ("S3 故事板与出版级图表/结构呈现", [
                "按目标刊真实栏宽出齐主图故事板或结构呈现清单（过黑白/色盲体检）",
            ]),
        ]),
        ("第三阶段 · 专家逆序成稿与模拟外审 (S4–S5)", [
            (f"S4 逆序写稿（先母语定逻辑 → 目标语种 {target_lang} 终稿）", [
                f"按 {writing_card} 与 00 母层完成写前骨架、核心主张审计表与母语母稿拍板（第 3A 关）",
                f"完成 {target_lang} 目标语种终稿、引文核真与全量对账（第 3B 关）",
            ]),
            ("S5 官模排版、12 项合规与独立模拟外审", [
                "核齐合规清单与如实 AI 披露（绝不虚报仅润色）",
                "另开干净独立会话盲审清零致命伤，过第 4 关并人工提交",
            ]),
        ]),
        ("第四阶段 · 投稿返修、清样见刊与归档 (S6–S7)", [
            ("S6 秒拒/返修闭环与清样见刊核验", [
                "先脱敏再拆解审稿意见（换刊转投必回 S5 重过第 4 关），见刊独立回填 DOI",
            ]),
            ("S7 三层合规归档、10 题答辩与汇报沉淀", [
                "完成复现包或三层受限归档、大白话精读答辩与先审 1 页大纲再出 PPT",
            ]),
        ]),
    ]
