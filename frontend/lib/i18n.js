/* Lumen v1.0.0 — Zero-Dependency Offline Bilingual UI Dictionary (zh / en) */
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
    workspace: "工作空间",
    nav_home: "首页",
    nav_feed: "科研动态",
    nav_tasks: "待办与日历",
    nav_plans: "研究计划",
    nav_workflow: "论文路线",
    nav_saved: "文献收藏",
    nav_files: "本机文件",
    mini_note: "待办便签",
    mini_note_tip: "打开悬浮待办便签小窗",
    appearance: "外观",
    backup: "备份",
    ready: "就绪",
    refresh: "刷新",
    quick_search: "全局搜索",
    quick_search_tip: "全局搜索（快捷键 Ctrl+K）",
    theme_tip: "切换氛围配色",
    to_light: "切回浅色模式",
    to_dark: "切换护眼深色",
    lang_label: "EN",
    lang_tip: "Switch interface to English / 切换英文界面",
    toast_lang: "界面已切换为中文",
    toast_mini_ok: "已打开待办便签小窗",
    toast_mini_err: "打开待办便签小窗失败",
    toast_refresh_err: "刷新数据失败",
    toast_theme_err: "切换主题失败，已恢复原模式",
    kpi_todo: "待处理",
    kpi_todo_unit: "项",
    kpi_unread: "最新一批未读",
    kpi_paper_unit: "篇",
    kpi_plan_pct: "计划完成率",
    home_tasks: "待办",
    home_feed: "科研动态",
    home_plans: "研究计划",
    tab_all: "全部",
    tab_todo: "待处理",
    tab_done: "已完成",
    tab_cancelled: "已取消",
    view_all: "查看全部 →",
    all_plans: "全部计划 →",
    next_step: "下一步：",
    complete_next: "完成下一步",
    all_done: "全部完成",
    calendar_view: "日历视图",
    add_one: "+ 记一条",
    saved_tag: "已收藏",
    empty_items: "暂无条目",
    pub_cli_label: "随仓出版与质检 CLI：",
    pub_cite: "文献 DOI 核真",
    pub_fig: "600 DPI 作图体检",
    pub_sync: "真值数值对账",
    pub_docx: "LaTeX→Word 同步",
  },
  en: {
    workspace: "WORKSPACE",
    nav_home: "Home",
    nav_feed: "Research Feed",
    nav_tasks: "Tasks & Calendar",
    nav_plans: "Study Plans",
    nav_workflow: "0-to-Publish",
    nav_saved: "Library",
    nav_files: "Local Folders",
    mini_note: "Sticky Note",
    mini_note_tip: "Open floating always-on-top task note",
    appearance: "Themes",
    backup: "Backup",
    ready: "Ready",
    refresh: "Refresh",
    quick_search: "Search",
    quick_search_tip: "Global Quick Search (Ctrl+K)",
    theme_tip: "Customize ambient theme",
    to_light: "Switch to light mode",
    to_dark: "Switch to dark mode",
    lang_label: "中文",
    lang_tip: "切换为中文界面 / Switch to Chinese",
    toast_lang: "Interface switched to English",
    toast_mini_ok: "Opened floating sticky note",
    toast_mini_err: "Failed to open sticky note",
    toast_refresh_err: "Failed to refresh data",
    toast_theme_err: "Theme update failed; restored previous mode",
    kpi_todo: "Open Tasks",
    kpi_todo_unit: "",
    kpi_unread: "Unread Feed",
    kpi_paper_unit: "",
    kpi_plan_pct: "Plan Progress",
    home_tasks: "Tasks",
    home_feed: "Research Feed",
    home_plans: "Study Plans",
    tab_all: "All",
    tab_todo: "Open",
    tab_done: "Done",
    tab_cancelled: "Cancelled",
    view_all: "View all →",
    all_plans: "All plans →",
    next_step: "Next: ",
    complete_next: "Complete Next",
    all_done: "All completed",
    calendar_view: "Calendar",
    add_one: "+ Quick Add",
    saved_tag: "Saved",
    empty_items: "No items",
    pub_cli_label: "Bundled Publishing CLI:",
    pub_cite: "Citation DOI Shield",
    pub_fig: "600 DPI Figure Audit",
    pub_sync: "Truth Sync Check",
    pub_docx: "LaTeX→Word Sync",
  },
};

export function t(key) {
  const table = DICT[uiLocale.value] || DICT.zh;
  return table[key] ?? DICT.zh[key] ?? key;
}

export function formatTodayLabel(lang = uiLocale.value) {
  const now = new Date();
  if (lang === "en") {
    return now.toLocaleDateString("en-US", { weekday: "short", year: "numeric", month: "short", day: "numeric" });
  }
  const weekdays = ["星期日", "星期一", "星期二", "星期三", "星期四", "星期五", "星期六"];
  return `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日 ${weekdays[now.getDay()]}`;
}
