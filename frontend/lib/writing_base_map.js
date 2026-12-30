/* Lumen Writing Base Map — 11 Sub-Tracks & 6 Discipline Groups -> docs/writing_base/ Closure */

export const WRITING_BASE_CORE = {
  corePath: "docs/writing_base/00_通用全环节专家写作底座.md",
  coreFile: "00_通用全环节专家写作底座.md",
  pluginTemplatePath: "docs/writing_base/99_单刊蒸馏插件模板.md",
  pluginTemplateFile: "99_单刊蒸馏插件模板.md",
  journalSlotPattern: "docs/writing_base/journals/<slug>__<article_type>.md",
};

export const GROUP_SUBTRACKS = {
  eng: ["A1"],
  chem: ["A2"],
  ai: ["B_ML", "B_SYS"],
  bio: ["C_WET", "C_RCT", "C_OBS"],
  social: ["D_QUANT", "D_QUAL", "D_REVIEW"],
  theory: ["E_THEORY"],
};

export const GROUP_DEFAULT_SUBTRACK = {
  eng: "A1",
  chem: "A2",
  ai: "B_ML",
  bio: "C_WET",
  social: "D_QUANT",
  theory: "E_THEORY",
};

const mkCard = (code, group, label, cardFile, branchHint, evidenceAnchor, skeletonHint, rejectMinefield) => ({
  code,
  group,
  label,
  cardFile,
  cardPath: `docs/writing_base/${cardFile}`,
  branchHint,
  evidenceAnchor,
  skeletonHint,
  rejectMinefield,
});

export const SUBTRACK_WRITING_MAP = {
  A1: mkCard(
    "A1", "eng", "工程与物理实验",
    "01_工科与物理实验写作风格卡.md", "Track A1", "ledger.json",
    "物理激励与测量/耦合链路 → 装置与标定溯源表 → 控制方程与量纲/守恒边界 → GUM 测量模型（A/B类+相关性）与 V&V 隔离",
    "混用同试样重复读数与独立试样、缺 GUM 测量模型与相关性项、校准与独立盲测未隔离、无证明宣称“保守误差上界”"
  ),
  A2: mkCard(
    "A2", "chem", "化学合成与表征",
    "02_化学合成与表征写作风格卡.md", "Track A2", "ledger.json",
    "反应/制备路线与安全警示 → 四类产率衡算口径锁 → 结构/纯度/相对与绝对构型四维表征 → 候选机理判别矩阵",
    "混用转化率与分离产率、以 HRMS 冒充结构或纯度证据、隐瞒不适用底物、仅凭单一捕获实验倒推唯一机理"
  ),
  B_ML: mkCard(
    "B_ML", "ai", "机器学习与随机训练",
    "03_AI与计算系统写作风格卡.md", "Track B · 2A (B_ML)", "ledger.json",
    "无公式全景导览 → 核心模块自检（停止判据+张量维度锁）→ 1 条真实样本前向追踪 → 数据合规/去重与独立统计单元推断",
    "以“跑 3–5 个 seeds”替代统计推断、未查预训练污染与跨切分近重复、同预算强基线不公、缺少等价算力替换的假消融"
  ),
  B_SYS: mkCard(
    "B_SYS", "ai", "算法与计算系统（理论/随机化/实测）",
    "03_AI与计算系统写作风格卡.md", "Track B · 2B (B_SYS)", "ledger.json",
    "模型假设与语义边界（理论/随机化/实测子类）→ 正确性不变量 vs 性能优化权衡 → 伪代码与复杂度/概率/并发验证 → 端到端路径与压测防造假",
    "混淆正确性不变量与性能权衡、实测系统漏报开放/闭合环与 Coordinated Omission 或 P50/P95/P99 尾延迟、对理论算法强套系统压测"
  ),
  C_WET: mkCard(
    "C_WET", "bio", "生医湿实验 / 动物实验",
    "04_生医与临床研究写作风格卡.md", "Track C · C_WET", "ledger.json",
    "细胞/动物/人源样本伦理与质控（STR/支原体/IACUC/IRB）→ 独立实验单位（笼/窝/供体）层级与技术重复归并 → 功能获得/缺失与挽救闭环",
    "将同笼/同窝/复孔技术重复混作独立样本（伪重复）、缺未裁剪原始全膜印迹与比例尺、缺预设排除标准与批次均衡"
  ),
  C_RCT: mkCard(
    "C_RCT", "bio", "前瞻性随机对照 (RCT)",
    "04_生医与临床研究写作风格卡.md", "Track C · C_RCT", "ledger.json",
    "CONSORT 2025 / SPIRIT 2025 预注册与 SAP 锁定时间线 → ICH E9(R1) Estimand 五要素 → 随机/分配隐藏/设盲与缺失敏感性分析",
    "事后换终点（Outcome Switching）、仅凭预设 mITT 放行而未交代 ICEs 处理策略、只报相对风险漏报安全性分母与绝对获益时间窗"
  ),
  C_OBS: mkCard(
    "C_OBS", "bio", "观察性研究与临床预测模型",
    "04_生医与临床研究写作风格卡.md", "Track C · C_OBS", "ledger.json",
    "任务定性（描述/关联/因果/临床预测）→ DAG 混杂与目标试验模拟（或 TRIPOD+AI 五大时间锚点防泄漏与按患者 ID 隔离）→ 区分度/校准度/DCA",
    "关联研究滥用因果动词、未控永生时间偏倚/对撞偏倚、预测模型含出院编码等时间泄漏或仅凭高 AUROC 宣称临床净获益"
  ),
  D_QUANT: mkCard(
    "D_QUANT", "social", "社科定量 / 因果计量",
    "05_社科经管与系统综述写作风格卡.md", "Track D · D_QUANT", "ledger.json",
    "先定 Estimand 再选估计量 → 识别假设核查（DID HonestDiD / IV 四前提+弱工具稳健推断 / RDD 操控检验）→ 误差聚类与机制一致性 vs 因果中介区分",
    "把事前趋势不显著当平行趋势成立、仅凭 F>10 忽视弱工具稳健推断、把分样本异质性直接宣称为因果中介验证、问卷漏查无应答与测量不变性"
  ),
  D_QUAL: mkCard(
    "D_QUAL", "social", "社科质性 / 访谈田野",
    "05_社科经管与系统综述写作风格卡.md", "Track D · D_QUAL", "evidence/audit_trail.md",
    "认识论范式声明（扎根/案例/RTA/民族志）→ 匹配质量标准（编码审计或信息力/反思备忘录）→ 拒访/转录/翻译损失留痕与负向案例核查",
    "不分认识论范式一刀切强套双人独立编码或饱和度、隐瞒研究者立场与权力关系、缺原始语料溯源与反例核查"
  ),
  D_REVIEW: mkCard(
    "D_REVIEW", "social", "系统综述 (PRISMA+SWiM)",
    "05_社科经管与系统综述写作风格卡.md", "Track D · D_REVIEW", "ledger.json",
    "PROSPERO/OSF 预注册与议题驱动检索式 → PRISMA 2020 记录/报告/独立研究去重与分析单位防重 → RoB/ROB-ME 与 GRADE/SWiM 解耦",
    "多臂共享对照组或整群试验重复计数、仅凭单一 I² 阈值机械决定合并、混淆偏倚风险（RoB）与证据确定性（GRADE）及推荐强度"
  ),
  E_THEORY: mkCard(
    "E_THEORY", "theory", "纯理论 / 数学 / 人文历史",
    "06_纯理论与人文历史写作风格卡.md", "Track E", "evidence/audit_trail.md",
    "动机直觉与主定理/核心论题前置 → 最小假设与充分/必要条件明辨（或一手原典五维史料批判）→ 证明 DAG 核验或最强反驳（Steelmanning）",
    "将证明用充分条件混为必要条件、隐蔽跳步或误引外部定理前提、二手转引冒充一手档案、把多份转抄同一来源误当多源互证"
  ),
};

export function resolveWritingBase(groupId, subtrackCode = "") {
  const normCode = String(subtrackCode || "").trim().toUpperCase();
  const matched = SUBTRACK_WRITING_MAP[normCode];
  const fallbackCode = GROUP_DEFAULT_SUBTRACK[groupId] || "A1";
  const spec = matched && (!groupId || matched.group === groupId)
    ? matched
    : SUBTRACK_WRITING_MAP[fallbackCode];
  return {
    ...WRITING_BASE_CORE,
    ...spec,
    subtrackCode: spec.code,
    subtrackLabel: spec.label,
  };
}

export function buildPreWriteSkeletonPrompt(paperTitle, groupId, subtrackCode = "") {
  const title = (paperTitle || "").trim() || "我的新研究课题";
  const wb = resolveWritingBase(groupId, subtrackCode);
  return (
    `请为课题「${title}」（细分赛道：${wb.subtrackCode} · ${wb.subtrackLabel}）执行写前骨架搭建，严禁直接写成段落正文：\n` +
    `1. 先读取通用母层「${wb.corePath}」（遵守 00#A1–00#A4 四条公理与防 HARKing 铁律），建立「核心主张审计表」（含最近竞争工作、决定性证据、按认识论匹配的反证义务、推翻条件、允许表述强度与唯一事实源锚点 ${wb.evidenceAnchor}）；\n` +
    `2. 挂载本赛道学科风格卡「${wb.cardPath}」（${wb.branchHint}），按其写前骨架提示词输出结构化骨架：${wb.skeletonHint}；\n` +
    `3. 若已选定目标期刊与栏目，按「${wb.pluginTemplatePath}」检查或补建对应单刊插件卡「${wb.journalSlotPattern}」并仅做增量覆盖（4 级证据分级）；\n` +
    `4. 逐项排查本赛道高频拒稿雷区：${wb.rejectMinefield}；\n` +
    `5. 凡我未提供的参数、样本/统计口径、假设前提或原始出处一律标为 [待补: 具体缺失项] 并在文末汇总反问我，绝不脑补细节。`
  );
}
