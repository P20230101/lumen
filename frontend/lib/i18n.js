/* Lumen v1.1.0 — Zero-Dependency Offline Bilingual UI Dictionary (zh / en) */
const { ref } = window.Vue;
const LOCALE_KEY = "lumen_ui_locale_v1";

function _detectInitialLocale() {
  try {
    const saved = window.localStorage?.getItem(LOCALE_KEY);
    if (saved === "zh" || saved === "en") return saved;
  } catch (_) {}
  const nav = String(navigator.language || "zh").toLowerCase();
  return nav.startsWith("zh") ? "zh" : "en";
}

export const uiLocale = ref(_detectInitialLocale());

export function setUiLocale(next) {
  const lang = next === "en" ? "en" : "zh";
  uiLocale.value = lang;
  document.documentElement.lang = lang === "en" ? "en" : "zh-CN";
  try { window.localStorage?.setItem(LOCALE_KEY, lang); } catch (_) {}
}

export function toggleUiLocale() {
  setUiLocale(uiLocale.value === "zh" ? "en" : "zh");
}

const DICT = {
  zh: {
    workspace: "工作空间", nav_home: "首页", nav_feed: "科研动态", nav_tasks: "待办与日历",
    nav_plans: "研究计划", nav_workflow: "论文路线", nav_saved: "文献收藏", nav_files: "本机文件",
    mini_note: "待办便签", mini_note_tip: "打开悬浮待办便签小窗", appearance: "外观", backup: "备份",
    ready: "就绪", refresh: "刷新", quick_search: "全局搜索", quick_search_tip: "全局搜索（快捷键 Ctrl+K）",
    theme_tip: "切换氛围配色", to_light: "切回浅色模式", to_dark: "切换护眼深色",
    lang_label: "EN", lang_tip: "Switch interface to English / 切换英文界面",
    toast_lang: "界面已切换为中文", toast_mini_ok: "已打开待办便签小窗", toast_mini_err: "打开待办便签小窗失败",
    toast_refresh_err: "刷新数据失败", toast_theme_err: "切换主题失败，已恢复原模式",
    kpi_todo: "待处理", kpi_todo_unit: "项", kpi_unread: "最新一批未读", kpi_paper_unit: "篇", kpi_plan_pct: "计划完成率",
    home_tasks: "待办", home_feed: "科研动态", home_plans: "研究计划",
    tab_all: "全部", tab_todo: "待处理", tab_done: "已完成", tab_cancelled: "已取消",
    view_all: "查看全部 →", all_plans: "全部计划 →", next_step: "下一步：", complete_next: "完成下一步",
    all_done: "全部完成", calendar_view: "日历视图", add_one: "+ 记一条", saved_tag: "已收藏", empty_items: "暂无条目",
    add_btn: "添加", close_btn: "关闭", cancel_btn: "取消", save_btn: "保存修改", saving_btn: "保存中…",
    delete_btn: "删除", done_btn: "完成", search_btn: "搜索", searching_btn: "搜索中…",
    prio_urgent: "紧急", prio_high: "高", prio_normal: "普通", prio_low: "低",
    rep_none: "不重复", rep_daily: "每天", rep_weekly: "每周", rep_monthly: "每月",
    cat_research: "科研", cat_work: "工作", cat_study: "学习", cat_life: "生活",
    due_prefix: "截止 ", remind_prefix: "提醒 ", active_status: "进行中", paused_status: "已暂停", archived_status: "归档",
    demo_banner_title: "第一次打开 Lumen？",
    demo_banner_desc: "一键载入示例待办、研究计划与开放获取文献，30 秒体验完整功能（随时可导出备份或删除）。",
    demo_seed_btn: "一键载入示例工作区", demo_seed_ok: "已载入示例体验数据", demo_seed_skip: "当前工作区已有数据，未覆盖",
    feed_empty_home: "添加感兴趣的研究方向关键词，一键追踪最新相关论文。", feed_add_topic_cta: "去添加研究方向",
    plans_empty_home: "把大课题拆成阶段与子任务，每勾一项自动更新进度。",
    plans_create_cta: "+ 创建研究计划", plans_wf_cta: "按「论文路线」一键建计划",
    tasks_list_tab: "待办清单", tasks_cal_tab: "日历日程", tasks_all_cats: "全部分类",
    tasks_title_ph: "输入待办标题…", tasks_cat_ph: "分类", tasks_new_btn: "+ 新建",
    tasks_empty: "当前筛选条件下暂无待办，在上方输入标题即可快速记录。",
    cal_scheduled: "日程", cal_unscheduled: "待安排", cal_overdue: "已逾期",
    cal_empty_days: "暂无已排期日程，给待办或研究计划设置日期后会自动汇总到这里。",
    cal_empty_unsched: "所有待办均已安排日期 ✓", cal_empty_overdue: "没有已逾期事项，节奏稳健 ✓",
    confirm_del_task: "确定删除这条待办吗？", confirm_del_plan: "确定删除整个研究计划及其里程碑吗？",
    confirm_del_article: "确定移除这篇文献记录吗？",
    search_ph: "输入关键词回车搜索待办、计划、文献或本机文件…", search_no_hit: "未找到匹配结果，换个关键词试试。",
    search_copy_path: "复制路径", search_copied: "已复制文件路径",
    backup_title: "数据备份与迁移",
    backup_desc: "你的所有待办、研究计划、收藏文献、精读笔记与外观偏好都保存在本机，可随时一键导出备份或换电脑迁移。",
    backup_restore_btn: "从备份文件恢复…", backup_export_btn: "一键导出备份",
    backup_confirm: "从备份恢复将替换为备份文件里的记录（系统会先自动保留一份恢复前快照）。确定继续吗？",
    edit_task_title: "编辑待办", edit_title_lbl: "待办标题", edit_cat_lbl: "分类", edit_prio_lbl: "优先级",
    edit_due_lbl: "截止日期", edit_remind_lbl: "提醒时间（可选）", edit_rep_lbl: "重复周期", edit_note_lbl: "备注",
    edit_del_btn: "删除此条",
    app_title: "外观与氛围光影", app_palette: "配色方案", app_solid: "纯色", app_atm: "氛围配色",
    app_mode: "主题模式", app_light: "浅色", app_dark: "深色", app_system: "跟随系统",
    app_presets: "氛围预设", app_hide_tune: "收起微调 ▲", app_show_tune: "展开微调 ▼",
    pub_cli_label: "随仓出版与质检 CLI：", pub_cite: "文献 DOI 核真", pub_fig: "600 DPI 作图体检",
    pub_sync: "真值数值对账", pub_docx: "LaTeX→Word 同步",
  },
  en: {
    workspace: "WORKSPACE", nav_home: "Home", nav_feed: "Research Feed", nav_tasks: "Tasks & Calendar",
    nav_plans: "Study Plans", nav_workflow: "0-to-Publish", nav_saved: "Library", nav_files: "Local Folders",
    mini_note: "Sticky Note", mini_note_tip: "Open floating always-on-top task note", appearance: "Themes", backup: "Backup",
    ready: "Ready", refresh: "Refresh", quick_search: "Search", quick_search_tip: "Global Quick Search (Ctrl+K)",
    theme_tip: "Customize ambient theme", to_light: "Switch to light mode", to_dark: "Switch to dark mode",
    lang_label: "中文", lang_tip: "切换为中文界面 / Switch to Chinese",
    toast_lang: "Interface switched to English", toast_mini_ok: "Opened floating sticky note",
    toast_mini_err: "Failed to open sticky note", toast_refresh_err: "Failed to refresh data",
    toast_theme_err: "Theme update failed; restored previous mode",
    kpi_todo: "Open Tasks", kpi_todo_unit: "", kpi_unread: "Unread Feed", kpi_paper_unit: "", kpi_plan_pct: "Plan Progress",
    home_tasks: "Tasks", home_feed: "Research Feed", home_plans: "Study Plans",
    tab_all: "All", tab_todo: "Open", tab_done: "Done", tab_cancelled: "Cancelled",
    view_all: "View all →", all_plans: "All plans →", next_step: "Next: ", complete_next: "Complete Next",
    all_done: "All completed", calendar_view: "Calendar", add_one: "+ Quick Add", saved_tag: "Saved", empty_items: "No items",
    add_btn: "Add", close_btn: "Close", cancel_btn: "Cancel", save_btn: "Save Changes", saving_btn: "Saving…",
    delete_btn: "Delete", done_btn: "Done", search_btn: "Search", searching_btn: "Searching…",
    prio_urgent: "Urgent", prio_high: "High", prio_normal: "Normal", prio_low: "Low",
    rep_none: "None", rep_daily: "Daily", rep_weekly: "Weekly", rep_monthly: "Monthly",
    cat_research: "Research", cat_work: "Work", cat_study: "Study", cat_life: "Life",
    due_prefix: "Due ", remind_prefix: "Remind ", active_status: "Active", paused_status: "Paused", archived_status: "Archived",
    demo_banner_title: "New to Lumen?",
    demo_banner_desc: "Load realistic sample tasks, research plans, and open-access papers in one click (safe & removable anytime).",
    demo_seed_btn: "Load Sample Workspace", demo_seed_ok: "Loaded sample workspace data", demo_seed_skip: "Workspace already has data; nothing overwritten",
    feed_empty_home: "Add topic keywords to track new OpenAlex & arXiv papers on demand.", feed_add_topic_cta: "Add Research Topic",
    plans_empty_home: "Break manuscripts or projects into milestones and subtasks with automatic progress.",
    plans_create_cta: "+ Create Plan", plans_wf_cta: "Bootstrap from 0-to-Publish",
    tasks_list_tab: "Task List", tasks_cal_tab: "Calendar", tasks_all_cats: "All Categories",
    tasks_title_ph: "Enter task title…", tasks_cat_ph: "Category", tasks_new_btn: "+ Add",
    tasks_empty: "No tasks match this filter. Type a title above to add one.",
    cal_scheduled: "Scheduled", cal_unscheduled: "Unscheduled", cal_overdue: "Overdue",
    cal_empty_days: "No scheduled items yet. Add due dates to tasks or plans to see them here.",
    cal_empty_unsched: "All tasks have dates scheduled ✓", cal_empty_overdue: "No overdue items — right on track ✓",
    confirm_del_task: "Delete this task?", confirm_del_plan: "Delete this entire plan and its milestones?",
    confirm_del_article: "Remove this saved article record?",
    search_ph: "Search tasks, plans, papers, or local mounted files…", search_no_hit: "No matching items found. Try another keyword.",
    search_copy_path: "Copy Path", search_copied: "Copied file path",
    backup_title: "Backup & Restore",
    backup_desc: "All tasks, research plans, saved papers, notes, and theme settings live locally in SQLite. Export or restore anytime.",
    backup_restore_btn: "Restore from JSON…", backup_export_btn: "Export Lossless Backup",
    backup_confirm: "Restoring replaces current records (an automatic pre-restore SQLite snapshot is saved first). Continue?",
    edit_task_title: "Edit Task", edit_title_lbl: "Title", edit_cat_lbl: "Category", edit_prio_lbl: "Priority",
    edit_due_lbl: "Due Date", edit_remind_lbl: "Reminder (optional)", edit_rep_lbl: "Repeat", edit_note_lbl: "Notes",
    edit_del_btn: "Delete Task",
    app_title: "Themes & Ambient Lighting", app_palette: "Color Style", app_solid: "Solid", app_atm: "Ambient",
    app_mode: "Color Mode", app_light: "Light", app_dark: "Dark", app_system: "System",
    app_presets: "Atmosphere Presets", app_hide_tune: "Hide Fine-Tuning ▲", app_show_tune: "Show Fine-Tuning ▼",
    pub_cli_label: "Bundled Publishing CLI:", pub_cite: "Citation DOI Shield", pub_fig: "600 DPI Figure Audit",
    pub_sync: "Truth Sync Check", pub_docx: "LaTeX→Word Sync",
  },
};

const CAT_MAP_EN = { "科研": "Research", "工作": "Work", "学习": "Study", "生活": "Life" };
const CAT_MAP_ZH = { Research: "科研", Work: "工作", Study: "学习", Life: "生活" };

export function t(key) {
  const table = DICT[uiLocale.value] || DICT.zh;
  return table[key] ?? DICT.zh[key] ?? key;
}

export function catLabel(cat) {
  if (uiLocale.value === "en") return CAT_MAP_EN[cat] || cat;
  return CAT_MAP_ZH[cat] || cat;
}

export function repeatLabel(rule) {
  if (!rule) return t("rep_none");
  return t(`rep_${rule}`) || rule;
}

export function formatTodayLabel(lang = uiLocale.value) {
  const now = new Date();
  if (lang === "en") {
    return now.toLocaleDateString("en-US", { weekday: "short", year: "numeric", month: "short", day: "numeric" });
  }
  const weekdays = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];
  return `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日 ${weekdays[now.getDay()]}`;
}
