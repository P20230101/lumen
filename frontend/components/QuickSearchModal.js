/* QuickSearchModal — Global Search across Tasks, Plans, Saved Articles & Local Folders */
import { apiGet } from "../lib/api.js?v=1.1.0";
import { t, catLabel } from "../lib/i18n.js?v=1.1.0";

const { ref, computed, onMounted, onUnmounted } = window.Vue;

export default {
  emits: ["close", "jump"],
  setup() {
    const q = ref("");
    const loading = ref(false);
    const searched = ref(false);
    const searchErr = ref("");
    const copiedPath = ref("");
    const res = ref({ tasks: [], plans: [], articles: [], files: [] });
    const inputEl = ref(null);
    let prevFocus = null;
    let seq = 0;

    const totalHits = computed(() =>
      (res.value.tasks?.length || 0) + (res.value.plans?.length || 0) + (res.value.articles?.length || 0) + (res.value.files?.length || 0)
    );

    function planStatusLabel(st) {
      return st === "active" ? t("active_status") : st === "paused" ? t("paused_status") : st === "done" ? t("tab_done") : t("archived_status");
    }

    async function doSearch() {
      const mySeq = ++seq;
      searchErr.value = "";
      if (!q.value.trim()) {
        loading.value = false; searched.value = false;
        res.value = { tasks: [], plans: [], articles: [], files: [] };
        return;
      }
      loading.value = true;
      try {
        const data = await apiGet(`/api/search?q=${encodeURIComponent(q.value.trim())}`);
        if (mySeq === seq) { res.value = data; searched.value = true; }
      } catch (err) {
        if (mySeq === seq) {
          res.value = { tasks: [], plans: [], articles: [], files: [] };
          searchErr.value = err?.message || t("toast_refresh_err");
        }
      } finally {
        if (mySeq === seq) loading.value = false;
      }
    }

    async function copyFilePath(p) {
      try { await navigator.clipboard?.writeText(p); copiedPath.value = p; setTimeout(() => { if (copiedPath.value === p) copiedPath.value = ""; }, 1800); } catch (_) {}
    }

    onMounted(() => { prevFocus = document.activeElement; inputEl.value?.focus(); });
    onUnmounted(() => { prevFocus?.focus?.(); });
    return { t, catLabel, q, loading, searched, searchErr, copiedPath, res, totalHits, inputEl, doSearch, planStatusLabel, copyFilePath };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div class="modal-card stack" role="dialog" aria-modal="true" :aria-label="t('quick_search')">
        <div class="between">
          <strong>{{ t('quick_search') }}</strong>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">{{ t('close_btn') }}</button>
        </div>
        <div class="row">
          <input ref="inputEl" class="input" style="flex:1;" v-model="q" :placeholder="t('search_ph')" @keydown.enter="doSearch" />
          <button type="button" class="btn btn-primary" :disabled="loading" @click="doSearch">{{ loading ? t('searching_btn') : t('search_btn') }}</button>
        </div>
        <div v-if="searchErr" class="pill pill-danger" role="alert">{{ searchErr }}</div>
        <div v-if="searched && !loading && !searchErr && totalHits === 0" class="empty-box"><span>{{ t('search_no_hit') }}</span></div>
        <div v-if="res.tasks.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>{{ t('home_tasks') }} ({{ res.tasks.length }})</strong></div>
          <button v-for="item in res.tasks" :key="'t-' + item.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'tasks')">
            <span>{{ item.title }}</span><span class="pill">{{ catLabel(item.category) }}</span>
          </button>
        </div>
        <div v-if="res.plans.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>{{ t('home_plans') }} ({{ res.plans.length }})</strong></div>
          <button v-for="p in res.plans" :key="'p-' + p.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'plans')">
            <span>{{ p.title }}</span><span class="pill pill-info">{{ planStatusLabel(p.status) }}</span>
          </button>
        </div>
        <div v-if="res.articles.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>{{ t('home_feed') }} ({{ res.articles.length }})</strong></div>
          <button v-for="a in res.articles" :key="'a-' + a.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'feed')">
            <span>{{ a.title }}</span><span class="pill">{{ a.venue || 'Paper' }}</span>
          </button>
        </div>
        <div v-if="res.files.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>{{ t('nav_files') }} ({{ res.files.length }})</strong></div>
          <div v-for="f in res.files" :key="f.abs_path" class="task-item">
            <div class="task-main"><div class="task-title">{{ f.name }}</div><div class="muted">{{ f.mount_label }} / {{ f.rel_path }}</div></div>
            <button type="button" class="btn btn-secondary btn-sm" @click="copyFilePath(f.abs_path)">{{ copiedPath === f.abs_path ? t('search_copied') : t('search_copy_path') }}</button>
          </div>
        </div>
      </div>
    </div>
  `,
};
