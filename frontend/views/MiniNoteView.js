/* MiniNoteView — Frosted Always-On-Top Desktop Sticky Note Window (Matches 图 5 6-Theme Cards) */
import { apiGet, apiPatch, apiPost, prioClass, prioLabel } from "../lib/api.js?v=1.0.0";

const { ref, computed, onMounted } = window.Vue;
const GROUPS = ["科研", "工作", "学习", "生活"];

export default {
  props: {
    prefs: { type: Object, default: () => ({}) },
    dateLabel: { type: String, default: "" },
  },
  emits: ["open-appearance", "toast"],
  setup(_, { emit }) {
    const allTasks = ref([]);
    const counts = ref({ todo: 0, done: 0 });
    const filter = ref("todo");
    const collapsed = ref({});
    const addingCat = ref("");
    const newTitle = ref("");

    async function load() {
      try {
        const res = await apiGet("/api/tasks?status=all&top_only=true");
        allTasks.value = res.items || [];
        counts.value = res.counts || { todo: 0, done: 0 };
      } catch (err) {
        emit("toast", err.message || "加载待办失败");
      }
    }

    const grouped = computed(() => {
      const list = filter.value === "all" ? allTasks.value : allTasks.value.filter((t) => t.status === filter.value);
      const map = new Map();
      for (const g of GROUPS) map.set(g, []);
      for (const t of list) {
        const cat = t.category || "科研";
        if (!map.has(cat)) map.set(cat, []);
        map.get(cat).push(t);
      }
      return Array.from(map.entries())
        .filter(([cat, rows]) => rows.length > 0 || (filter.value === "todo" && GROUPS.slice(0, 3).includes(cat)))
        .map(([cat, rows]) => ({ cat, rows }));
    });

    async function addQuick(cat = "科研") {
      if (!newTitle.value.trim()) return;
      try {
        await apiPost("/api/tasks", { title: newTitle.value.trim(), category: cat, priority: "normal" });
        newTitle.value = "";
        addingCat.value = "";
        await load();
      } catch (err) {
        emit("toast", err.message || "新建待办失败");
      }
    }

    async function setStatus(t, status) {
      try {
        await apiPatch(`/api/tasks/${t.id}`, { status });
        await load();
      } catch (err) {
        emit("toast", err.message || "更新状态失败");
      }
    }

    function toggleCat(cat) { collapsed.value = { ...collapsed.value, [cat]: !collapsed.value[cat] }; }

    onMounted(load);
    return { counts, filter, collapsed, addingCat, newTitle, grouped, load, addQuick, setStatus, toggleCat, prioClass, prioLabel };
  },
  template: `
    <div class="mini-shell" :class="{ 'is-blur': prefs?.mini_effect === 'blur' }">
      <div class="mini-head">
        <div>
          <div class="row" style="gap:6px;">
            <img src="/static/assets/app-icon.png?v=1.0.0" alt="" aria-hidden="true" style="width:24px;height:24px;display:block;border-radius:6px;" />
            <strong style="font-size:14px;">Lumen</strong>
          </div>
          <div class="muted num" style="font-size:11px;margin-top:2px;">{{ dateLabel }}</div>
        </div>
        <div class="row" style="gap:4px;">
          <button type="button" class="btn-icon" style="width:28px;height:28px;" @click="$emit('open-appearance')" title="切换 6 套氛围配色" aria-label="切换氛围配色">
            <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>
          </button>
          <button type="button" class="btn-icon" style="width:28px;height:28px;" @click="load" title="刷新待办" aria-label="刷新待办">
            <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><path d="M21 3v6h-6"/></svg>
          </button>
        </div>
      </div>

      <div class="seg-bar" style="width:100%;justify-content:space-between;">
        <button type="button" class="seg-btn" style="flex:1;padding:4px 6px;font-size:12px;" :class="{ active: filter === 'all' }" @click="filter = 'all'">全部</button>
        <button type="button" class="seg-btn" style="flex:1;padding:4px 6px;font-size:12px;" :class="{ active: filter === 'todo' }" @click="filter = 'todo'">待处理</button>
        <button type="button" class="seg-btn" style="flex:1;padding:4px 6px;font-size:12px;" :class="{ active: filter === 'done' }" @click="filter = 'done'">已完成</button>
        <button type="button" class="seg-btn" style="flex:1;padding:4px 6px;font-size:12px;" :class="{ active: filter === 'cancelled' }" @click="filter = 'cancelled'">已取消</button>
      </div>

      <div class="stack" style="gap:6px;flex:1;overflow-y:auto;">
        <div v-for="grp in grouped" :key="grp.cat" class="cat-group">
          <div class="cat-head" style="font-size:12px;">
            <button type="button" class="cat-toggle" :aria-expanded="collapsed[grp.cat] ? 'false' : 'true'" @click="toggleCat(grp.cat)">
              <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true" :style="{ transform: collapsed[grp.cat] ? 'rotate(-90deg)' : 'rotate(0deg)' }"><polyline points="6 9 12 15 18 9"/></svg>
              <span>{{ grp.cat }}</span>
            </button>
            <button type="button" class="cat-add-btn" @click="addingCat = addingCat === grp.cat ? '' : grp.cat" title="添加" :aria-label="'在' + grp.cat + '下添加待办'">+</button>
          </div>
          <div v-if="addingCat === grp.cat" class="row" style="gap:5px;">
            <input class="input" style="flex:1;padding:5px 8px;font-size:12.5px;" v-model="newTitle" :placeholder="'新增「' + grp.cat + '」…'" @keydown.enter="addQuick(grp.cat)" />
            <button type="button" class="btn btn-primary btn-sm" @click="addQuick(grp.cat)">+</button>
          </div>
          <template v-if="!collapsed[grp.cat]">
            <div v-for="t in grp.rows" :key="t.id" class="task-item" :class="{ done: t.status === 'done' }" style="padding:6px 8px;">
              <input type="checkbox" class="task-check" :checked="t.status === 'done'" @change="setStatus(t, t.status === 'done' ? 'todo' : 'done')" :aria-label="'标记完成：' + t.title" />
              <div class="task-main"><div class="task-title" style="font-size:12.5px;">{{ t.title }}</div></div>
              <span v-if="t.priority !== 'normal'" class="pill" style="font-size:10.5px;" :class="prioClass(t.priority)">{{ prioLabel(t.priority) }}</span>
              <button v-if="t.status !== 'cancelled'" type="button" class="task-cancel-btn" @click="setStatus(t, 'cancelled')" title="取消" :aria-label="'取消待办：' + t.title">×</button>
            </div>
          </template>
        </div>
      </div>

      <div class="todo-foot" style="padding-top:8px;">
        <span class="num">待处理 {{ counts.todo }} · 已完成 {{ counts.done }}</span>
        <button type="button" class="btn btn-ghost btn-sm" @click="addingCat = '科研'">+ 速记</button>
      </div>
    </div>
  `,
};
