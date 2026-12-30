/* Lumen Universal Workflow Roadmap — 8-Stage Spine (S0-S7), 4 Phases & 5 Guardrails */
import { UNIVERSAL_TRACKS, buildUniversalTrackS1S2S3 } from "./workflow_tracks.js?v=1.0.0";
import { resolveWritingBase, buildPreWriteSkeletonPrompt } from "./writing_base_map.js?v=1.0.0";

export { UNIVERSAL_TRACKS };

export const DAY0_UNIVERSAL_PROMPT =
  "我只说大白话：我的学科/专业方向是【…】，手头可用的资源（设备/数据/档案/样本）是【…】，时间和预算大概【…】，目标档次是【…】，底线/最不想干【…】。别讲术语，按这个顺序帮我起步：① 先盘清家底以及数据/样本/材料或档案的获取渠道、授权、成本、周期与替代来源；② 给出 3 套具体方案（最省事 / 最稳妥 / 冲高档），说清大概怎么做和最容易翻在哪；③ 再查近 3 年顶刊有没有撞车；④ 同步记下本次 AI 辅助使用记录（建课题空间前先临时留存，建仓后第一时间并入正式 AI 辅助使用日志），我来挑。";

export const UNIVERSAL_GUARDRAILS = [
  { title: "每篇论文独立隔离", desc: "每篇论文单独建干净课题空间、数据/引证与稿件，互不串数污染，大论文统一汇总。" },
  { title: "Day-0 起如实留痕 AI", desc: "从第一次请 AI 选题起留存记录并核查目标刊 AI 政策，投稿时逐项如实披露，绝不虚报「仅润色」。" },
  { title: "先锁唯一事实总表", desc: "定量锁唯一核定结果表、质性/理论锁核心审计与引证总表；正文与图表全量对账，绝不口头改数。" },
  { title: "先母语定逻辑再转终稿", desc: "先用母语把论证漏洞和结构彻底拍板，再 1:1 忠实转为目标投稿语种（中/英/多语皆可）。" },
  { title: "独立盲审 0 致命伤才投", desc: "另开干净会话做模拟外审清零致命伤并核真全部引文凭证；换刊转投或大改重投须回 S5 重过 Gate 4。" },
];

export const S05_SOURCING_MATRIX = [
  { scene: "AI / 计算机", source: "HuggingFace / Kaggle / UCI / PhysioNet / PapersWithCode", fallback: "算力不够改轻量基准、LoRA 微调或转算法与计算系统优化（B_SYS）" },
  { scene: "医学 / 生物（无医院通道）", source: "SEER / MIMIC-IV（需 CITI 授权）/ TCGA / GEO / NHANES / GBD", fallback: "转观察性研究与临床预测模型（C_OBS）或规范化系统综述（PRISMA + SWiM）" },
  { scene: "社科 / 经管 / 教育", source: "CFPS / CGSS / CHARLS / CHFS / World Bank / OECD / 公开判例", fallback: "采用政策准自然实验、公开年报文本分析或低成本合规线上调查" },
  { scene: "材料 / 工程实验", source: "供应商规格书对比表（货期/单价/制样/夹具传感器量程兼容）", fallback: "改用开源公开实验基准集、第三方委托测试核心工况或联合合作者" },
  { scene: "化学（无湿实验室）", source: "Quantum ESPRESSO / GROMACS / ORCA 学术版 · ChEMBL / QM9 / Materials Project", fallback: "转向第一性原理/分子动力学机理计算、化学信息学或公开谱图再分析" },
  { scene: "系统综述 / 人文（无付费库）", source: "PubMed + OpenAlex + Europe PMC + Cochrane Central + Crossref / 开放档案馆", fallback: "馆际互借补核心全文，在方法与局限性中透明声明未检付费库的覆盖边界" },
];

export const ROLLBACK_LEVELS = [
  { lvl: "L0 原位微调", cls: "pill-info", desc: "字号、遮挡、笔误、路径参数小错 → 原阶段自动修并重验（上限 3 轮）" },
  { lvl: "L1 阶段内重跑", cls: "pill-warn", desc: "统计前提不满足、单图密度低、局部论证弱 → 回本阶段入口补算重绘并同步台账" },
  { lvl: "L2 跨阶段回退", cls: "pill-warn", desc: "效应不稳定、文献撞车、审稿指核心缺口 → 停下估算周期，拍板回退 S1/S2 补证" },
  { lvl: "L3 止损熔断", cls: "pill-danger", desc: "触碰 S0 放弃线（资源不可得或致命撞车）→ 必须暂停由你拍板换向或转有价值阴性报道" },
];

const PREPRINT_RULE =
  "预印本仅限背景调研，默认不作正式参考文献（若目标刊明确允许引用须保留官方政策链接并标注预印本身份，见刊后第一时间替换为正式出版版）";

const mk = (code, title, role, pillClass, summary, boss, steps, pitfalls, deliverable, rollback, prompt) => ({
  code, title, role, pillClass, summary, boss, steps, pitfalls, deliverable, rollback, prompt,
});

export function buildUniversalStages(track, rawTitle, subtrackCode = "") {
  const paperTitle = (rawTitle || "").trim() || "我的新研究课题";
  const tr = UNIVERSAL_TRACKS.find((t) => t.id === track) || UNIVERSAL_TRACKS[0];
  const wb = resolveWritingBase(tr.id, subtrackCode);
  const skeletonPrompt = buildPreWriteSkeletonPrompt(paperTitle, tr.id, wb.subtrackCode);
  const s123 = buildUniversalTrackS1S2S3(tr.id, paperTitle);
  const s1Title = tr.id === "theory" ? `论证架构与关键引理/原典试核 · ${tr.label}` : `方案设计与最小代表性小试 · ${tr.label}`;
  const s3Title = tr.id === "theory" ? `结构呈现与按需图示规范 · ${tr.label}` : `先画图再写字：故事板与视觉规范 · ${tr.label}`;
  const s3Role = tr.id === "theory" ? "按需图示 + 你审核" : "AI 出图 + 你审图";
  return [
    mk(
      "S0", "从零盘点家底、定材料数据路线与立项拍板（Gate 1）", "你来拍板", "pill-warn",
      "先盘点手头设备/数据/档案/样本、时间与预算并核查获取渠道与授权，出 3 选 1 方案，再多源核真近 3 年权威文献交 1 页立项单。",
      "挑定 3 选 1 路线并审 1 页立项单（Gate 1），确认问题真有价值、成本可控且止损线清晰再开工。",
      [
        "每篇论文独立建干净课题空间；先盘点手头资源（设备/数据/档案/样本）、时间与预算，核清获取渠道、授权、成本与周期。",
        "结合家底给出 3 选 1 具体方案（最省事 / 最稳妥 / 冲高档），写清材料/数据/档案来源、替代来源与最大翻车点。",
        `检索近 3 年目标权威期刊/核心原典，支持 DOI / PMID / ISBN / 标准号 / 档案号 / 官方永久链接多证核真；${PREPRINT_RULE}。`,
        "提取对手代表作的方法、样本/场景、核心指标与局限对照表，挑出 3–6 篇高参考价值标杆范文。",
        "把核心问题、目标刊 AI 政策核查、伦理分类与放弃线写进 1 页立项单（Gate 1）；从 Day-0 第一次 AI 对话起留存使用记录，建仓后第一时间并入正式 AI 辅助使用日志。",
      ],
      ["没盘清手头资源、数据授权或采购周期就立题，做到一半被成本或权限卡死。", "只搜二手转述没查近 3 年权威原文，撞车或漏记早期 AI 辅助使用记录。"],
      "家底与授权成本评估 + 3 选 1 方案单 + 多源核真对手对照表 + Gate 1 立项拍板单 + 已并入 Day-0 记录的 AI 辅助使用日志。",
      "查重撞车、来源不可得或价值单薄时停在 S0 换路线或换题，把沉没成本锁在第一周。",
      `我要从 0 启动「${tr.label}」方向课题「${paperTitle}」，请按顺序帮我：① 盘清手头资源（设备/数据/档案/样本）的获取渠道、授权、成本、周期与替代来源；② 出 3 选 1 方案（最省事/最稳妥/冲高档）；③ 查近 3 年权威文献（支持 DOI / PMID / ISBN / 标准号 / 档案号 / 官方永久链接核真；${PREPRINT_RULE}）并交 Gate 1 一页立项拍板单；④ 核查目标刊 AI 政策与伦理分类，并把从第一次对话起的临时 AI 辅助记录立即并入正式 AI 辅助使用日志。`
    ),
    { code: "S1", title: s1Title, role: "你把关 + AI 设计", pillClass: "pill-warn", ...s123.s1 },
    { code: "S2", title: `整理核验与锁定正式结果 · ${tr.label}（Gate 2）`, role: "你来拍板", pillClass: "pill-warn", ...s123.s2 },
    { code: "S3", title: s3Title, role: s3Role, pillClass: "pill-info", ...s123.s3 },
    {
      ...mk(
        "S4", `专家逆序写稿：先母语定逻辑 → 目标语种终稿（Gate 3B · ${wb.subtrackCode}）`, "你和导师拍板", "pill-warn",
        `挂载「${wb.corePath}」与本赛道风格卡「${wb.cardPath}」（${wb.branchHint}）：先建核心主张审计表与写前骨架（缺项标 [待补] 核问），再按顶刊逆序先母语定逻辑（Gate 3A）→ 目标语种终稿与全量对账（Gate 3B）。`,
        `先核对「${wb.coreFile}」核心主张审计表与「${wb.cardFile}」写前骨架（逐项补清 [待补]），与导师在母语版拍板论证逻辑（Gate 3A）后再放行目标语种终稿（Gate 3B）。`,
        [
          `先建双底座锚点：读取母层「${wb.corePath}」建立「核心主张审计表」（4 条普适公理 + 防 HARKing），并挂载本赛道风格卡「${wb.cardPath}」（${wb.branchHint}）执行写前骨架：${wb.skeletonHint}；缺失细节一律标 [待补] 汇总核问，绝不脑补。`,
          `若已锁定目标期刊与栏目，按「${wb.pluginTemplatePath}」检查或建立单刊插件卡「${wb.journalSlotPattern}」，严格增量覆盖且不触碰 00#A1–00#A4 红线。`,
          `严格逆序起草母语母稿（Gate 3A）：唯一事实源（${wb.evidenceAnchor}）与按需图表先行 → 方法/论证框架 → 结果/分析 → 讨论 → 引言 → 摘要 → 标题；逐条排查本赛道拒稿雷区：${wb.rejectMinefield}。`,
          "母语彻底拍板后，1:1 忠实转为目标刊语种（中文、英文或其他投稿语种皆可），按需同步更新图内文字（纯证明/人文无图稿可跳过转图），转写时绝不拔高主张强度。",
          "对照「核心主张审计表」完成标题、摘要、结论主张强度审计与全量对账，达到 Gate 3B 完稿标准后移交排版外审。",
        ],
        [
          "跳过写前骨架与 [待补] 核问直接硬憋外文正文，既易编造细节又难改逻辑。",
          `踩中本赛道高频拒稿雷区：${wb.rejectMinefield}。`,
        ],
        `核心主张审计表 + 「${wb.cardFile}」写前骨架（零 [待补]）+ Gate 3A 母语母稿 + Gate 3B 目标语种终稿与全量对账单。`,
        "若讨论无法完成反证义务或漏掉前人关键解释，回退 S2/S3 补证并同步更新核心主张审计表后再定稿。",
        `请为课题「${paperTitle}」（细分赛道：${wb.subtrackCode} · ${wb.subtrackLabel}）执行 S4 专家逆序写稿：① 先读取通用母层「${wb.corePath}」建立「核心主张审计表」，并挂载学科风格卡「${wb.cardPath}」（${wb.branchHint}）搭好写前骨架（${wb.skeletonHint}），缺失项一律标 [待补] 汇总核问，绝不脑补；② 若已定目标刊与栏目，按「${wb.pluginTemplatePath}」挂载单刊插件槽「${wb.journalSlotPattern}」；③ 基于唯一事实源「${wb.evidenceAnchor}」按逆序先写母语母稿（Gate 3A），逐条避开本赛道拒稿雷区（${wb.rejectMinefield}）；④ 拍板后忠实转为目标投稿语种终稿、按需同步终图并完成主张强度与全量对账（Gate 3B）。`
      ),
      writingBase: wb,
      skeletonPrompt,
    },
    {
      ...mk(
        "S5", "目标刊排版、单刊插件核验与独立模拟外审（Gate 4 放行）", "独立交叉严审", "pill-danger",
        `按「${wb.pluginTemplatePath}」核验目标刊单刊插件卡（${wb.journalSlotPattern}）与官方模板，对照「${wb.coreFile}」核心主张审计表与「${wb.cardFile}」拒稿雷区完成独立模拟外审（Gate 4）后实投。`,
        "复核单刊插件卡 4 级证据分级、Gate 4 放行单（0 致命伤 + 0 未书面豁免严重问题）与投稿包后，由本人登录系统提交。",
        [
          `套用目标刊官方模板排版，并按「${wb.pluginTemplatePath}」核对或补建本刊单刊插件卡「${wb.journalSlotPattern}」（区分 L1 官方硬规与 L3/L4 风格提示），同时保留导师批注通用版。`,
          `备齐合规全件（标题页、作者贡献、利益冲突、伦理与数据/代码声明、投稿信），对照「${wb.corePath}」核心主张审计表复核标题/摘要/结论/Cover Letter 主张强度，并按 Day-0 起真实记录如实逐项披露 AI 辅助（绝不虚报「仅润色」）。`,
          `按目标刊要求准备亮点摘要/按需图文摘要（纯证明/人文无图稿不强求），仅双盲期刊做双盲脱敏；复核全部引文凭证（DOI / PMID / ISBN / 标准号 / 档案号 / 官方永久链接）；${PREPRINT_RULE}。`,
          `另开干净独立会话（条件允许换另一个独立 AI 模型）依据「${wb.cardPath}」拒稿雷区（${wb.rejectMinefield}）与母层 4 条公理模拟苛刻小同行盲审，严查方法漏洞、引文真伪与过度推论。`,
          "通过 Gate 4 投稿放行门：独立模拟外审达到「0 致命伤 + 0 未书面豁免严重问题」且合规包齐备，打包规范 ZIP 人工正式提交。",
        ],
        [
          "虚报「AI 仅用于语言润色」或忽略单刊官方硬规（L1）导致格式/政策秒拒。",
          `参考文献含核实不到的幻觉引文或违规预印本，或未排查「${wb.cardFile}」高频拒稿雷区。`,
        ],
        `目标刊成品稿 + 单刊插件核验单（${wb.journalSlotPattern}）+ 全套合规投稿包 ZIP + Gate 4 放行单。`,
        "模拟外审揪出核心论证缺陷或主张超标回退 S4 改稿；揪出数据/方法/考据硬伤回退 S2/S3 补证。",
        `请将「${paperTitle}」（赛道 ${wb.subtrackCode}）按目标刊官方模板排版，并按「${wb.pluginTemplatePath}」对照单刊插件槽「${wb.journalSlotPattern}」核验 L1 官方强制条款；依据「${wb.corePath}」核心主张审计表核验标题/摘要/结论/投稿信主张强度，补齐作者贡献、利益冲突、数据声明与真实 AI 披露，核真全部引文凭证（${PREPRINT_RULE}）；再另开干净独立会话结合「${wb.cardPath}」拒稿雷区（${wb.rejectMinefield}）做严苛模拟外审，达到 Gate 4 放行标准后打包供我人工提交。`
      ),
      writingBase: wb,
    },
    {
      ...mk(
        "S6", "投稿后全流程：秒拒止血 / R1-R2 返修 / 拒稿转投 / 清样与见刊核验", "循环跟进", "pill-info",
        `涵盖保密脱敏前置门、秒拒 48 小时止血、大小修逐条绑定证据与「${wb.coreFile}」核心主张审计表追踪、拒稿换刊转投（须回 S5 切换单刊插件卡重过 Gate 4），以及清样与见刊核验。`,
        "把编辑来信、审稿意见或清样交给 AI 前，先核查目标刊保密/隐私政策与 AI 工具授权并完成脱敏；随后拍板补证范围（含允许有据礼貌拒绝不合理要求）与独立出版归档记录。",
        [
          "保密与隐私前置门：把编辑来信、审稿意见或清样交给 AI 前，先核查目标刊保密/隐私政策与所用 AI 工具授权，先脱敏未公开涉密数据与审稿人隐私信息。",
          `初审秒拒（Desk Reject）：48 小时内判断是「范围错配」还是「包装未打中编辑」；无论是换刊转投还是原刊允许大改重投，均须退回 S5 按「${wb.pluginTemplatePath}」切换/新建目标刊单刊插件卡「${wb.journalSlotPattern}」、重核政策并重过 Gate 4（若实质修改证据或主张，先回 S2/S4 重验）。`,
          `收到 R1/R2 返修：拆成带编号独立小问题，按「${wb.corePath}」第 8 环节规则逐条决定补证据/补分析/改表述或有据礼貌拒绝不合理要求（绝不为讨好审稿人制造 HARKing）。`,
          `任何补证结果统一回写唯一事实源「${wb.evidenceAnchor}」与「${wb.coreFile}」核心主张审计表（追踪是否触发主张降格或边界修订），同步产出红蓝修订稿与礼貌克制的逐条回复信。`,
          `外审拒稿转投：先吸收最有价值的 2–3 条批评并对照「${wb.cardPath}」升级稿件，退回 S5 重核新刊政策与单刊插件卡「${wb.journalSlotPattern}」、重排栏宽并重过 Gate 4（若证据或主张实质改动先回 S2/S4 重验）。`,
          "录用清样与见刊核验：逐行核查公式/引文、图表序号、作者单位与基金号按期返回；论文上线 Online First 及分配正式卷期页码后再次下载核验，将最终 DOI、出版日期与卷期页码写入独立出版归档元信息（保持已冻结事实源及哈希不动）。",
        ],
        [
          "未脱敏直接把含涉密数据与审稿人隐私的编辑来信发给 AI，或换刊转投跳过 S5 单刊插件核查与 Gate 4 放行。",
          "返修补证只改回复信，忘了同步更新核心主张审计表、摘要/结论与唯一事实源，或回填 DOI 时误改冻结台账破坏哈希。",
        ],
        `逐条礼貌回复信 + 红蓝修订稿 + 同步更新的「核心主张审计表」（或重过 Gate 4 的新刊转投包 / 已校清样与独立出版归档 DOI 记录）。`,
        "所有换刊转投及初审秒拒后的原刊允许大改重投路径一律退回 S5 切换单刊插件卡重过 Gate 4；遇核心证据、样本或主张实质修改时先定向回滚至 S2/S4 补齐再进 S5。",
        `【发送前请亲自确认并删去本括号：已核查目标刊保密/隐私条款与 AI 工具授权，且已脱敏未公开涉密数据与审稿人隐私】以下是「${paperTitle}」（赛道 ${wb.subtrackCode}）收到的期刊来信/审稿意见/清样，请依据「${wb.corePath}」第 8 环节规则与「${wb.cardPath}」拆解核心质疑、规划最小补证/有据礼貌澄清清单，并同步追踪对「核心主张审计表」与「${wb.evidenceAnchor}」的影响；若涉及秒拒或拒稿转投，务必安排退回 S5 按「${wb.pluginTemplatePath}」更新新刊单刊插件卡「${wb.journalSlotPattern}」并重过 Gate 4；若已录用则同步整理清样、Online First/正式出版版核验与独立出版归档元信息回填清单。`
      ),
      writingBase: wb,
    },
    mk(
      "S7", "复现归档、精读答辩、组会 PPT 与长期成果沉淀", "长期复用", "pill-pass",
      "封存终版复现包（涉密/受限数据走三层替代归档），产出大白话精读与 10 道答辩追问，先审 1 页大纲再出汇报 PPT 并规范沉淀。",
      "做一次 10 题模拟答辩自测，先审 1 页 PPT 页序大纲再生成演示文稿，并确认受限数据三层归档边界。",
      [
        "把录用终版、唯一核定结果表或核心引证总表、按需高清图件、独立出版归档最终 DOI 与复现/查证步骤封存归档；涉密或受限原始数据严格走三层替代归档：① 脱敏样例 + 经授权可公开的脱敏处理脚本（不含涉密参数）对外可查；② 原始完整数据与涉密参数本地只读加密冷存并留存完整性指纹；③ 在数据可用性声明中写明受限原因、审批流程与受控访问条件，严禁违规外泄。",
        "提炼大白话精读手册：1 分钟讲透核心贡献、逐项讲清关键方法，并演练 10 道高频拷问。",
        "制作组会、学术会议或求职汇报 PPT 前，先审 1 页页序大纲定好每页核心论点，再出成稿与口播稿。",
        "按统一符号、最终 DOI 与独立核定口径汇入学位大论文或项目结题材料，绝不跨章串数。",
        "写下 3 条最值钱的复盘教训，沉淀为个人下一篇论文的避坑清单。",
      ],
      ["论文发表后零散文件到处放，或把涉密/未脱敏原始数据误传公网造成合规事故。", "汇报 PPT 直接把论文大段文字贴上屏幕，听众 3 分钟就走神。"],
      "长期复现归档包（含涉密/受限数据三层替代归档清单）+ 精读与 10 题答辩包 + 组会/会议 PPT 与口播稿。",
      "模拟答辩若卡壳在某条关键论证，回到精读包补齐底层直觉与备选解释。",
      `请为「${paperTitle}」整理录用复现归档清单（若含涉密或受限原始数据，按「① 脱敏样例 + 经授权可公开的脱敏处理脚本（不含涉密参数）对外可查；② 原始完整数据与涉密参数本地只读加密冷存并留存完整性指纹；③ 在数据可用性声明中写明受限原因、审批流程与受控访问条件」三层替代归档方案规划）、大白话精读手册与 10 道模拟答辩拷问题，并先出 1 页汇报 PPT 页序大纲给我审核。`
    ),
  ];
}

export function buildUniversalPhases(track, paperTitle, subtrackCode = "") {
  const s = buildUniversalStages(track, paperTitle, subtrackCode);
  const tr = UNIVERSAL_TRACKS.find((t) => t.id === track) || UNIVERSAL_TRACKS[0];
  const wb = resolveWritingBase(tr.id, subtrackCode);
  return [
    { key: "p1", phase: "第一阶段 · 从零立项与最小小试（S0–S1）", subtitle: `当前赛道：${tr.label}（${wb.subtrackCode}）· 先盘清家底与渠道授权、确认不撞车并跑通最小闭环`, cards: [s[0], s[1]] },
    { key: "p2", phase: "第二阶段 · 核验锁真与视觉呈现（S2–S3）", subtitle: `当前赛道：${tr.label}（${wb.subtrackCode}）· 先锁定唯一核定总表，再按需出清出版级主图故事板`, cards: [s[2], s[3]] },
    { key: "p3", phase: "第三阶段 · 专家逆序成稿与模拟外审（S4–S5）", subtitle: `挂载底座：00 母层 + ${wb.cardFile} + 99 单刊插件槽 · 先母语定逻辑再转终稿`, cards: [s[4], s[5]] },
    { key: "p4", phase: "第四阶段 · 投稿闭环、清样见刊与复现沉淀（S6–S7）", subtitle: "秒拒止血、大小修逐条回证与主张审计、VoR 核验回填与长期成果复用", cards: [s[6], s[7]] },
  ];
}
