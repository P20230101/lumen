/* QuickSearchModal — Global Search across Tasks, Plans, Saved Articles & Local Folders */
import { apiGet } from "../lib/api.js?v=1.0.0";

const { ref, onMounted, onUnmounted } = window.Vue;
const PLAN_STATUS_LABELS = { active: "进行中", paused: "已暂停", done: "已完成", archived: "归档" };

export default {
  emits: ["close", "jump"],
  setup() {
    const q = ref("");
    const loading = ref(false);
    const searchErr = ref("");
    const res = ref({ tasks: [], plans: [], articles: [], files: [] });
    const inputEl = ref(null);
    let prevFocus = null;
    let seq = 0;

    async function doSearch() {
      const mySeq = ++seq;
      searchErr.value = "";
      if (!q.value.trim()) {
        loading.value = false;
        res.value = { tasks: [], plans: [], articles: [], files: [] };
        return;
      }
      loading.value = true;
      try {
        const data = await apiGet(`/api/search?q=${encodeURIComponent(q.value.trim())}`);
        if (mySeq === seq) res.value = data;
      } catch (err) {
        if (mySeq === seq) {
          res.value = { tasks: [], plans: [], articles: [], files: [] };
          searchErr.value = err?.message || "搜索暂时失败，请重试";
        }
      } finally {
        if (mySeq === seq) loading.value = false;
      }
    }

    onMounted(() => { prevFocus = document.activeElement; inputEl.value?.focus(); });
    onUnmounted(() => { prevFocus?.focus?.(); });
    return { PLAN_STATUS_LABELS, q, loading, searchErr, res, inputEl, doSearch };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div class="modal-card stack" role="dialog" aria-modal="true" aria-label="全局搜索">
        <div class="between">
          <strong>全局搜索</strong>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">关闭</button>
        </div>
        <div class="row">
          <input ref="inputEl" class="input" style="flex:1;" v-model="q" placeholder="输入关键词回车搜索待办、计划、文献或本机文件…" @keydown.enter="doSearch" />
          <button type="button" class="btn btn-primary" :disabled="loading" @click="doSearch">{{ loading ? '搜索中…' : '搜索' }}</button>
        </div>
        <div v-if="searchErr" class="pill pill-danger" role="alert">{{ searchErr }}</div>
        <div v-if="res.tasks.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>待办 ({{ res.tasks.length }})</strong></div>
          <button v-for="t in res.tasks" :key="'t-' + t.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'tasks')">
            <span>{{ t.title }}</span><span class="pill">{{ t.category }}</span>
          </button>
        </div>
        <div v-if="res.plans.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>研究计划 ({{ res.plans.length }})</strong></div>
          <button v-for="p in res.plans" :key="'p-' + p.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'plans')">
            <span>{{ p.title }}</span><span class="pill pill-info">{{ PLAN_STATUS_LABELS[p.status] || p.status }}</span>
          </button>
        </div>
        <div v-if="res.articles.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>科研动态 / 收藏 ({{ res.articles.length }})</strong></div>
          <button v-for="a in res.articles" :key="'a-' + a.id" type="button" class="task-item" style="cursor:pointer;text-align:left;" @click="$emit('jump', 'feed')">
            <span>{{ a.title }}</span><span class="pill">{{ a.venue || '文献' }}</span>
          </button>
        </div>
        <div v-if="res.files.length" class="stack" style="gap:6px;">
          <div class="muted"><strong>本机文件 ({{ res.files.length }})</strong></div>
          <div v-for="f in res.files" :key="f.abs_path" class="task-item">
            <div class="task-main"><div class="task-title">{{ f.name }}</div><div class="muted">{{ f.mount_label }} / {{ f.rel_path }}</div></div>
            <span class="pill">{{ f.ext.toUpperCase() }}</span>
          </div>
        </div>
      </div>
    </div>
  `,
};
