/* HomeView — Lumen Dashboard: 3-KPI Strip + Icon-Badged Todo Groups + Feed + Active Plans */
import { apiPatch, apiPost, prioClass, prioLabel } from "../lib/api.js?v=1.0.0";
import { t } from "../lib/i18n.js?v=1.0.0";

const { ref, computed } = window.Vue;
const DEFAULT_GROUPS = ["科研", "工作", "学习", "生活"];
const REPEAT_LABELS = { daily: "每天", weekly: "每周", monthly: "每月" };

export default {
  props: {
    dash: { type: Object, default: null },
    mounts: { type: Array, default: () => [] },
  },
  emits: ["navigate", "inspect-paper", "edit-task", "changed", "toast"],
  setup(props, { emit }) {
    const todoTab = ref("todo");
    const collapsed = ref({});
    const addingCat = ref("");
    const inlineTitle = ref("");
    const inlinePrio = ref("normal");
    const busy = ref(false);

    const projectMounts = computed(() => (props.mounts || []).filter((m) => m.kind === "project_kit"));
    const paperMounts = computed(() => (props.mounts || []).filter((m) => m.paper_workspace));
    const filteredTasks = computed(() => {
      const list = props.dash?.all_tasks || props.dash?.tasks || [];
      if (todoTab.value === "all") return list;
      return list.filter((t) => t.status === todoTab.value);
    });

    const groupedTasks = computed(() => {
      const map = new Map();
      for (const g of DEFAULT_GROUPS) map.set(g, []);
      for (const t of filteredTasks.value) {
        const cat = t.category || "科研";
        if (!map.has(cat)) map.set(cat, []);
        map.get(cat).push(t);
      }
      return Array.from(map.entries())
        .filter(([cat, list]) => list.length > 0 || (todoTab.value === "todo" && DEFAULT_GROUPS.slice(0, 3).includes(cat)))
        .map(([cat, list]) => ({ cat, list }));
    });

    function toggleGroup(cat) {
      collapsed.value = { ...collapsed.value, [cat]: !collapsed.value[cat] };
    }
    function openCatAdd(cat) {
      if (todoTab.value === "done" || todoTab.value === "cancelled") todoTab.value = "todo";
      collapsed.value = { ...collapsed.value, [cat]: false };
      addingCat.value = addingCat.value === cat ? "" : cat;
      inlineTitle.value = "";
    }

    async function commitInlineAdd(cat) {
      if (!inlineTitle.value.trim() || busy.value) return;
      busy.value = true;
      try {
        await apiPost("/api/tasks", { title: inlineTitle.value.trim(), category: cat, priority: inlinePrio.value });
        inlineTitle.value = "";
        addingCat.value = "";
        emit("changed");
        emit("toast", `已加入「${cat}」待办`);
      } catch (err) {
        emit("toast", err.message || "新建待办失败");
      } finally {
        busy.value = false;
      }
    }

    async function setTaskStatus(id, status) {
      try {
        const res = await apiPatch(`/api/tasks/${id}`, { status });
        emit("changed");
        if (res?.spawned) emit("toast", `已完成，已自动生成下一周期待办（${res.spawned.due_at || "下期"}）`);
      } catch (err) {
        emit("toast", err.message || "更新失败");
      }
    }

    function sourceLabel(src) {
      return src === "manual" ? "手动收藏" : src === "openalex" ? "OpenAlex" : src === "arxiv" ? "arXiv" : (src || "文献");
    }

    return {
      REPEAT_LABELS, todoTab, collapsed, addingCat, inlineTitle, inlinePrio, busy, t,
      projectMounts, paperMounts, groupedTasks, toggleGroup, openCatAdd, commitInlineAdd, setTaskStatus, sourceLabel, prioClass, prioLabel,
    };
  },
  template: `
    <section v-if="dash" class="stack">
      <div class="kpi-strip">
        <div class="kpi-pill">
          <span>{{ t('kpi_todo') }}</span>
          <strong class="num">{{ dash.kpi.todo_count }} {{ t('kpi_todo_unit') }}</strong>
        </div>
        <div class="kpi-pill">
          <span>{{ t('kpi_unread') }}</span>
          <strong class="num">{{ dash.kpi.unread_feed }} / {{ dash.kpi.total_feed || dash.kpi.unread_feed }} {{ t('kpi_paper_unit') }}</strong>
        </div>
        <div class="kpi-pill">
          <span>{{ t('kpi_plan_pct') }}</span>
          <strong class="num">{{ dash.kpi.plan_pct }}%</strong>
        </div>
      </div>

      <div class="home-grid">
        <div class="card stack" style="gap:12px;">
          <div class="between">
            <h2>{{ t('home_tasks') }}</h2>
            <button type="button" class="btn-icon" @click="$emit('navigate', 'tasks')" title="Tasks & Calendar" aria-label="Tasks & Calendar">
              <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/><polyline points="15 3 21 3 21 9"/><line x1="10" y1="14" x2="21" y2="3"/></svg>
            </button>
          </div>

          <div class="seg-bar" style="width:100%;justify-content:space-between;">
            <button type="button" class="seg-btn" style="flex:1;" :class="{ active: todoTab === 'all' }" @click="todoTab = 'all'">{{ t('tab_all') }}</button>
            <button type="button" class="seg-btn" style="flex:1;" :class="{ active: todoTab === 'todo' }" @click="todoTab = 'todo'">{{ t('tab_todo') }}</button>
            <button type="button" class="seg-btn" style="flex:1;" :class="{ active: todoTab === 'done' }" @click="todoTab = 'done'">{{ t('tab_done') }}</button>
            <button type="button" class="seg-btn" style="flex:1;" :class="{ active: todoTab === 'cancelled' }" @click="todoTab = 'cancelled'">{{ t('tab_cancelled') }}</button>
          </div>

          <div class="stack" style="gap:6px;">
            <div v-for="grp in groupedTasks" :key="grp.cat" class="cat-group">
              <div class="cat-head">
                <button type="button" class="cat-toggle" :aria-expanded="collapsed[grp.cat] ? 'false' : 'true'" @click="toggleGroup(grp.cat)">
                  <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" :style="{ transform: collapsed[grp.cat] ? 'rotate(-90deg)' : 'rotate(0deg)', transition: 'transform 140ms ease' }" aria-hidden="true"><polyline points="6 9 12 15 18 9"/></svg>
                  <svg v-if="grp.cat === '科研'" class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M10 2v7.31l-5.27 8.43A2 2 0 0 0 6.42 21h11.16a2 2 0 0 0 1.69-3.26L14 9.31V2"/><path d="M8.5 2h7"/></svg>
                  <svg v-else-if="grp.cat === '工作'" class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/></svg>
                  <svg v-else-if="grp.cat === '学习'" class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/></svg>
                  <svg v-else class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m3 9 9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
                  <span>{{ grp.cat }}</span>
                  <span class="muted num">({{ grp.list.length }})</span>
                </button>
                <button type="button" class="cat-add-btn" @click="openCatAdd(grp.cat)" :title="'在 ' + grp.cat + ' 下新增待办'" aria-label="新增待办">
                  <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
                </button>
              </div>

              <div v-if="addingCat === grp.cat" class="row" style="padding:2px 0 4px;">
                <input class="input" style="flex:1;min-width:140px;" v-model="inlineTitle" :placeholder="'新建「' + grp.cat + '」待办，回车保存…'" @keydown.enter="commitInlineAdd(grp.cat)" />
                <select class="select" v-model="inlinePrio" aria-label="优先级">
                  <option value="urgent">紧急</option><option value="high">高</option><option value="normal">普通</option><option value="low">低</option>
                </select>
                <button type="button" class="btn btn-primary btn-sm" :disabled="busy" @click="commitInlineAdd(grp.cat)">添加</button>
              </div>

              <template v-if="!collapsed[grp.cat]">
                <div v-if="!grp.list.length" class="muted" style="padding:2px 28px;font-size:12.5px;">暂无条目</div>
                <div v-for="t in grp.list" :key="t.id" class="task-item" :class="{ done: t.status === 'done' }">
                  <input type="checkbox" class="task-check" :checked="t.status === 'done'" @change="setTaskStatus(t.id, t.status === 'done' ? 'todo' : 'done')" aria-label="切换完成状态" />
                  <div class="task-main">
                    <div class="task-title">{{ t.title }}</div>
                    <div v-if="t.due_at || t.remind_at || t.repeat_rule || t.note" class="task-meta">
                      <span v-if="t.remind_at" class="num">提醒 {{ t.remind_at }}</span>
                      <span v-else-if="t.due_at" class="num">截止 {{ t.due_at }}</span>
                      <span v-if="t.repeat_rule" class="pill pill-info" style="padding:1px 7px;font-size:11px;">{{ REPEAT_LABELS[t.repeat_rule] || t.repeat_rule }}</span>
                      <span v-if="t.note" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px;">{{ t.note }}</span>
                    </div>
                  </div>
                  <span v-if="t.priority !== 'normal'" class="pill" :class="prioClass(t.priority)">{{ prioLabel(t.priority) }}</span>
                  <button type="button" class="task-action-btn" @click="$emit('edit-task', t)" title="编辑待办" aria-label="编辑待办">
                    <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>
                  </button>
                  <button v-if="t.status !== 'cancelled'" type="button" class="task-cancel-btn" @click="setTaskStatus(t.id, 'cancelled')" title="移至已取消" aria-label="取消待办">×</button>
                </div>
              </template>
            </div>
          </div>

          <div class="todo-foot">
            <span class="num">{{ t('kpi_todo') }} {{ dash.kpi.todo_count }} · {{ t('tab_done') }} {{ dash.kpi.done_count ?? dash.kpi.done_today }}</span>
            <div class="row" style="gap:6px;">
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'tasks')">{{ t('calendar_view') }}</button>
              <button type="button" class="btn btn-secondary btn-sm" @click="openCatAdd('科研')">{{ t('add_one') }}</button>
            </div>
          </div>
        </div>

        <div class="stack">
          <div class="card stack" style="gap:12px;">
            <div class="between">
              <div class="row" style="gap:8px;">
                <h2>{{ t('home_feed') }}</h2>
                <span class="muted num">{{ dash.today }} · {{ dash.kpi.unread_feed }}</span>
              </div>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'feed')">{{ t('view_all') }}</button>
            </div>
            <div v-if="!dash.latest_feed.length" class="empty-box">
              <span>添加感兴趣的研究方向关键词，一键追踪最新相关论文。</span>
              <button type="button" class="btn btn-secondary btn-sm" @click="$emit('navigate', 'feed')">去添加研究方向</button>
            </div>
            <div v-else class="stack" style="gap:9px;">
              <div v-for="a in dash.latest_feed.slice(0, 4)" :key="a.id" class="feed-card" :class="{ read: a.is_read }">
                <div style="font-weight:660;font-size:14px;line-height:1.45;">{{ a.title }}</div>
                <div class="muted" style="font-size:12.5px;">{{ a.venue || sourceLabel(a.source) }} <span v-if="a.published_at" class="num">· {{ a.published_at }}</span> <span v-if="a.authors">· {{ a.authors }}</span></div>
                <div class="row" style="gap:6px;">
                  <span v-if="a.topic_name" class="pill pill-info">{{ a.topic_name }}</span>
                  <span v-if="a.is_saved" class="pill pill-pass">已收藏</span>
                </div>
              </div>
            </div>
          </div>

          <div class="card stack" style="gap:12px;">
            <div class="between">
              <h2>{{ t('home_plans') }}</h2>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'plans')">{{ t('all_plans') }}</button>
            </div>
            <div v-if="!dash.plans.length" class="empty-box">
              <span>把大课题拆成阶段与子任务，每勾一项自动更新进度。</span>
              <div class="row" style="justify-content:center;">
                <button type="button" class="btn btn-secondary btn-sm" @click="$emit('navigate', 'plans')">+ 创建研究计划</button>
                <button type="button" class="btn btn-primary btn-sm" @click="$emit('navigate', 'workflow')">按「论文路线」一键建计划</button>
              </div>
            </div>
            <div v-else class="stack" style="gap:10px;">
              <div v-for="p in dash.plans.slice(0, 3)" :key="p.id" class="plan-card">
                <div class="between">
                  <strong style="font-size:14.5px;">{{ p.title }}</strong>
                  <span class="pill pill-info num">{{ p.pct }}%</span>
                </div>
                <div class="prog-track"><div class="prog-fill" :style="{ width: p.pct + '%' }"></div></div>
                <div class="muted num" style="font-size:12.5px;">进行中 · {{ p.leaf_done }} / {{ p.leaf_total }} 项任务 <span v-if="p.due_at">· 截止 {{ p.due_at }}</span></div>
                <div class="between" style="font-size:13px;">
                  <span class="muted">{{ t('next_step') }}{{ p.next_step ? p.next_step.title : t('all_done') }}</span>
                  <button v-if="p.next_step" type="button" class="btn btn-secondary btn-sm" @click="setTaskStatus(p.next_step.id, 'done')">{{ t('complete_next') }}</button>
                </div>
              </div>
            </div>
          </div>

          <div v-if="paperMounts.length" class="card stack" style="gap:8px;">
            <div class="between">
              <h3>已关联论文进度</h3>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'workflow')">论文路线 →</button>
            </div>
            <div v-for="m in paperMounts" :key="'pw-' + m.id" class="plan-card" style="padding:11px 13px;">
              <div class="between">
                <strong>{{ m.paper_workspace.title || m.label }}</strong>
                <span class="pill pill-info">{{ m.paper_workspace.track }}</span>
              </div>
              <div class="between">
                <span class="muted">{{ m.label }}</span>
                <button type="button" class="btn btn-secondary btn-sm" @click="$emit('inspect-paper', m.path)">检查进度 →</button>
              </div>
            </div>
          </div>

          <div v-if="projectMounts.length" class="card stack" style="gap:8px;">
            <div class="between">
              <h3>关联项目进度</h3>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'files')">管理 →</button>
            </div>
            <div v-for="m in projectMounts" :key="m.id" class="plan-card" style="padding:11px 13px;">
              <div class="between"><strong>{{ m.label }}</strong><span class="pill pill-pass num">{{ m.pct }}%</span></div>
              <div class="muted">{{ m.status_line }}</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  `,
};
