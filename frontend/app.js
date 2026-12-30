/* Lumen v1.1.0 — Root Application Orchestrator + Luminous Ambient Light Engine */
import { apiGet, apiPost } from "./lib/api.js?v=1.1.0";
import { uiLocale, t, toggleUiLocale, formatTodayLabel } from "./lib/i18n.js?v=1.1.0";
import HomeView from "./views/HomeView.js?v=1.1.0";
import TasksCalendarView from "./views/TasksCalendarView.js?v=1.1.0";
import PlansView from "./views/PlansView.js?v=1.1.0";
import FeedView from "./views/FeedView.js?v=1.1.0";
import CollectionsView from "./views/CollectionsView.js?v=1.1.0";
import FilesMountsView from "./views/FilesMountsView.js?v=1.1.0";
import WorkflowView from "./views/WorkflowView.js?v=1.1.0";
import MiniNoteView from "./views/MiniNoteView.js?v=1.1.0";
import QuickSearchModal from "./components/QuickSearchModal.js?v=1.1.0";
import AppearanceModal from "./components/AppearanceModal.js?v=1.1.0";
import TaskEditModal from "./components/TaskEditModal.js?v=1.1.0";
import DataBackupModal from "./components/DataBackupModal.js?v=1.1.0";

const { createApp, ref, computed, onMounted, onUnmounted } = window.Vue;

const NAV_ITEMS = [
  { id: "home", labelKey: "nav_home" },
  { id: "feed", labelKey: "nav_feed" },
  { id: "tasks", labelKey: "nav_tasks" },
  { id: "plans", labelKey: "nav_plans" },
  { id: "workflow", labelKey: "nav_workflow" },
  { id: "saved", labelKey: "nav_saved" },
  { id: "files", labelKey: "nav_files" },
];

createApp({
  components: {
    HomeView, TasksCalendarView, PlansView, WorkflowView, FeedView, CollectionsView, FilesMountsView, MiniNoteView,
    QuickSearchModal, AppearanceModal, TaskEditModal, DataBackupModal,
  },
  setup() {
    const isMiniMode = new URLSearchParams(window.location.search).get("mode") === "mini";
    const activeTab = ref("home");
    const dash = ref(null);
    const mounts = ref([]);
    const prefs = ref({
      theme_mode: "light", atmosphere: "glacier", atmosphere_enabled: true,
      light_mode: "mist", atm_hue: 222, atm_span: 26, atm_sat: 58, atm_alpha: 52,
      light_angle: 315, mini_effect: "glass",
    });
    const presets = ref([]);
    const tick = ref(0);
    const showSearch = ref(false);
    const showAppearance = ref(false);
    const showBackup = ref(false);
    const editingTask = ref(null);
    const pendingInspectPath = ref("");
    const isDarkActive = ref(false);
    const toast = ref("");
    let toastTimer = null;

    const currentTabLabel = computed(() => t((NAV_ITEMS.find((n) => n.id === activeTab.value) || NAV_ITEMS[0]).labelKey));
    const dateFullStr = computed(() => formatTodayLabel(uiLocale.value));
    function switchLocale() {
      toggleUiLocale();
      showToast(t("toast_lang"));
    }
    const activePresetGrad = computed(() => {
      if (!prefs.value.atmosphere_enabled) return "linear-gradient(135deg, #64748b, #1e3a5f)";
      const hit = (presets.value || []).find((x) => x.id === prefs.value.atmosphere);
      if (hit?.dot_grad) return hit.dot_grad;
      const h1 = Number(prefs.value.atm_hue ?? 214);
      const h2 = (h1 + Number(prefs.value.atm_span ?? 26) * 2) % 360;
      return `linear-gradient(135deg, hsl(${h1}, 82%, 68%), hsl(${h2}, 82%, 70%))`;
    });

    function showToast(msg) {
      toast.value = msg;
      if (toastTimer) clearTimeout(toastTimer);
      toastTimer = setTimeout(() => { toast.value = ""; }, 2800);
    }

    function applyPrefs(next) {
      prefs.value = { ...prefs.value, ...(next || {}) };
      const p = prefs.value;
      const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
      const effTheme = p.theme_mode === "system" ? (prefersDark ? "dark" : "light") : p.theme_mode;
      isDarkActive.value = effTheme === "dark";
      const root = document.documentElement;
      root.dataset.theme = effTheme;
      root.dataset.atm = p.atmosphere_enabled ? (p.atmosphere || "glacier") : "plain";
      root.dataset.light = p.light_mode || "mist";

      const hue = Number(p.atm_hue ?? 214);
      const span = Number(p.atm_span ?? 26);
      const sat = Math.max(48, Math.min(96, Number(p.atm_sat ?? 72) + 18));
      const alpha = Math.max(0.28, Math.min(0.76, Number(p.atm_alpha ?? 56) / 92));
      const rad = ((Number(p.light_angle ?? 315) - 90) * Math.PI) / 180;
      const lx = Math.round(50 + Math.cos(rad) * 42);
      const ly = Math.round(50 + Math.sin(rad) * 42);
      const lx2 = Math.round(100 - lx);
      const ly2 = Math.round(100 - ly);

      root.style.setProperty("--atm-hue", String(hue));
      root.style.setProperty("--atm-hue2", String((hue + span * 2) % 360));
      root.style.setProperty("--atm-sat", `${sat}%`);
      root.style.setProperty("--atm-alpha", alpha.toFixed(3));
      root.style.setProperty("--light-x", `${lx}%`);
      root.style.setProperty("--light-y", `${ly}%`);
      root.style.setProperty("--light-x2", `${lx2}%`);
      root.style.setProperty("--light-y2", `${ly2}%`);
    }

    async function quickToggleDark() {
      const prevMode = prefs.value.theme_mode;
      const nextMode = isDarkActive.value ? "light" : "dark";
      applyPrefs({ theme_mode: nextMode });
      try {
        await apiPost("/api/prefs", { theme_mode: nextMode });
      } catch (err) {
        applyPrefs({ theme_mode: prevMode });
        showToast(err?.message || t("toast_theme_err"));
      }
    }

    async function loadPrefs() {
      try {
        const p = await apiGet("/api/prefs");
        presets.value = p.presets || [];
        applyPrefs(p.prefs);
      } catch (_) {}
    }

    async function refreshAll() {
      try {
        const [d, m] = await Promise.all([apiGet("/api/dashboard/today"), apiGet("/api/mounts")]);
        dash.value = d;
        mounts.value = m.items || [];
        tick.value += 1;
      } catch (err) {
        showToast(err.message || t("toast_refresh_err"));
      }
    }

    async function onRestored() {
      await loadPrefs();
      await refreshAll();
    }

    async function openMiniNote() {
      try {
        if (window.pywebview?.api?.open_mini_note) {
          await window.pywebview.api.open_mini_note();
          showToast(t("toast_mini_ok"));
        } else {
          window.open("/?mode=mini", "lumen_mini", "width=360,height=520");
        }
      } catch (err) {
        showToast(err?.message || t("toast_mini_err"));
      }
    }

    function onSearchJump(tab) { showSearch.value = false; activeTab.value = tab; }
    function onInspectPaper(path) { pendingInspectPath.value = path || ""; activeTab.value = "workflow"; }
    function onKey(ev) {
      if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") {
        ev.preventDefault(); showSearch.value = !showSearch.value;
      } else if (ev.key === "Escape") {
        showSearch.value = false; showAppearance.value = false; showBackup.value = false; editingTask.value = null;
      }
    }

    onMounted(async () => {
      window.addEventListener("keydown", onKey);
      await loadPrefs();
      if (!isMiniMode) await refreshAll();
    });
    onUnmounted(() => window.removeEventListener("keydown", onKey));

    return {
      NAV_ITEMS, isMiniMode, activeTab, dash, mounts, prefs, presets, tick,
      showSearch, showAppearance, showBackup, editingTask, pendingInspectPath, isDarkActive, toast,
      currentTabLabel, dateFullStr, activePresetGrad, uiLocale, t, switchLocale,
      showToast, applyPrefs, quickToggleDark, refreshAll, onRestored, openMiniNote, onSearchJump, onInspectPaper,
    };
  },
}).mount("#app");
