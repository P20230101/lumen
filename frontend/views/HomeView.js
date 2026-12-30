/* HomeView — Lumen Dashboard: 3-KPI Strip + One-Click Demo Banner + Todo Groups + Feed + Active Plans */
import { apiPatch, apiPost, prioClass, prioLabel } from "../lib/api.js?v=1.1.0";
import { t, uiLocale, catLabel, repeatLabel } from "../lib/i18n.js?v=1.1.0";

const { ref, computed } = window.Vue;
const DEFAULT_GROUPS = ["科研", "工作", "学习", "生活"];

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
    const seeding = ref(false);

    const projectMounts = computed(() => (props.mounts || []).filter((m) => m.kind === "project_kit"));
    const paperMounts = computed(() => (props.mounts || []).filter((m) => m.paper_workspace));
    const isWorkspaceEmpty = computed(() => {
      const tasks = props.dash?.all_tasks || props.dash?.tasks || [];
      const plans = props.dash?.plans || [];
      return tasks.length === 0 && plans.length === 0;
    });
    const filteredTasks = computed(() => {
      const list = props.dash?.all_tasks || props.dash?.tasks || [];
      if (todoTab.value === "all") return list;
      return list.filter((x) => x.status === todoTab.value);
    });

    const groupedTasks = computed(() => {
      const map = new Map();
      for (const g of DEFAULT_GROUPS) map.set(g, []);
      for (const item of filteredTasks.value) {
        const cat = item.category || "科研";
        if (!map.has(cat)) map.set(cat, []);
        map.get(cat).push(item);
      }
      return Array.from(map.entries())
        .filter(([cat, list]) => list.length > 0 || (todoTab.value === "todo" && DEFAULT_GROUPS.slice(0, 3).includes(cat)))
        .map(([cat, list]) => ({ cat, list }));
    });

    function toggleGroup(cat) { collapsed.value = { ...collapsed.value, [cat]: !collapsed.value[cat] }; }
    function openCatAdd(cat) {
      if (todoTab.value === "done" || todoTab.value === "cancelled") todoTab.value = "todo";
      collapsed.value = { ...collapsed.value, [cat]: false };
      addingCat.value = addingCat.value === cat ? "" : cat;
      inlineTitle.value = "";
    }

    async function loadDemoWorkspace() {
      if (seeding.value) return;
      seeding.value = true;
      try {
        const res = await apiPost("/api/demo/seed", { lang: uiLocale.value });
        emit("changed");
        emit("toast", res?.seeded ? t("demo_seed_ok") : t("demo_seed_skip"));
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally {
        seeding.value = false;
      }
    }

    async function commitInlineAdd(cat) {
      if (!inlineTitle.value.trim() || busy.value) return;
      busy.value = true;
      try {
        await apiPost("/api/tasks", { title: inlineTitle.value.trim(), category: cat, priority: inlinePrio.value });
        inlineTitle.value = "";
        addingCat.value = "";
        emit("changed");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally {
        busy.value = false;
      }
    }

    async function setTaskStatus(id, status) {
      try {
        const res = await apiPatch(`/api/tasks/${id}`, { status });
        emit("changed");
        if (res?.spawned) emit("toast", uiLocale.value === "en" ? `Completed! Next recurring task scheduled (${res.spawned.due_at || "next"})` : `已完成，已自动生成下一周期待办（${res.spawned.due_at || "下期"}）`);
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      }
    }

    function sourceLabel(src) {
      return src === "manual" ? (uiLocale.value === "en" ? "Manual" : "手动收藏") : src === "openalex" ? "OpenAlex" : src === "arxiv" ? "arXiv" : (src || "Paper");
    }

    return {
      todoTab, collapsed, addingCat, inlineTitle, inlinePrio, busy, seeding, t, catLabel, repeatLabel,
      isWorkspaceEmpty, projectMounts, paperMounts, groupedTasks,
      toggleGroup, openCatAdd, loadDemoWorkspace, commitInlineAdd, setTaskStatus, sourceLabel, prioClass, prioLabel,
    };
  },
  template: `
    <section v-if="dash" class="stack">
      <div v-if="isWorkspaceEmpty" class="card between" style="gap:12px;border:1px dashed var(--accent);">
        <div class="stack" style="gap:3px;">
          <strong>{{ t('demo_banner_title') }}</strong>
          <span class="muted" style="font-size:13px;">{{ t('demo_banner_desc') }}</span>
        </div>
        <button type="button" class="btn btn-primary btn-sm" :disabled="seeding" @click="loadDemoWorkspace">{{ seeding ? t('saving_btn') : t('demo_seed_btn') }}</button>
      </div>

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
            <button type="button" class="btn-icon" @click="$emit('navigate', 'tasks')" :title="t('nav_tasks')" :aria-label="t('nav_tasks')">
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
                  <span>{{ catLabel(grp.cat) }}</span>
                  <span class="muted num">({{ grp.list.length }})</span>
                </button>
                <button type="button" class="cat-add-btn" @click="openCatAdd(grp.cat)" :title="t('add_one')" :aria-label="t('add_one')">
                  <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>
                </button>
              </div>

              <div v-if="addingCat === grp.cat" class="row" style="padding:2px 0 4px;">
                <input class="input" style="flex:1;min-width:140px;" v-model="inlineTitle" :placeholder="t('tasks_title_ph')" @keydown.enter="commitInlineAdd(grp.cat)" />
                <select class="select" v-model="inlinePrio" :aria-label="t('edit_prio_lbl')">
                  <option value="urgent">{{ t('prio_urgent') }}</option><option value="high">{{ t('prio_high') }}</option><option value="normal">{{ t('prio_normal') }}</option><option value="low">{{ t('prio_low') }}</option>
                </select>
                <button type="button" class="btn btn-primary btn-sm" :disabled="busy" @click="commitInlineAdd(grp.cat)">{{ t('add_btn') }}</button>
              </div>

              <template v-if="!collapsed[grp.cat]">
                <div v-if="!grp.list.length" class="muted" style="padding:2px 28px;font-size:12.5px;">{{ t('empty_items') }}</div>
                <div v-for="item in grp.list" :key="item.id" class="task-item" :class="{ done: item.status === 'done' }">
                  <input type="checkbox" class="task-check" :checked="item.status === 'done'" @change="setTaskStatus(item.id, item.status === 'done' ? 'todo' : 'done')" />
                  <div class="task-main">
                    <div class="task-title">{{ item.title }}</div>
                    <div v-if="item.due_at || item.remind_at || item.repeat_rule || item.note" class="task-meta">
                      <span v-if="item.remind_at" class="num">{{ t('remind_prefix') }}{{ item.remind_at }}</span>
                      <span v-else-if="item.due_at" class="num">{{ t('due_prefix') }}{{ item.due_at }}</span>
                      <span v-if="item.repeat_rule" class="pill pill-info" style="padding:1px 7px;font-size:11px;">{{ repeatLabel(item.repeat_rule) }}</span>
                      <span v-if="item.note" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:220px;">{{ item.note }}</span>
                    </div>
                  </div>
                  <span v-if="item.priority !== 'normal'" class="pill" :class="prioClass(item.priority)">{{ prioLabel(item.priority) }}</span>
                  <button type="button" class="task-action-btn" @click="$emit('edit-task', item)" :title="t('edit_task_title')" :aria-label="t('edit_task_title')">
                    <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>
                  </button>
                  <button v-if="item.status !== 'cancelled'" type="button" class="task-cancel-btn" @click="setTaskStatus(item.id, 'cancelled')" :title="t('tab_cancelled')" :aria-label="t('tab_cancelled')">×</button>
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
              <span>{{ t('feed_empty_home') }}</span>
              <button type="button" class="btn btn-secondary btn-sm" @click="$emit('navigate', 'feed')">{{ t('feed_add_topic_cta') }}</button>
            </div>
            <div v-else class="stack" style="gap:9px;">
              <div v-for="a in dash.latest_feed.slice(0, 4)" :key="a.id" class="feed-card" :class="{ read: a.is_read }">
                <div style="font-weight:660;font-size:14px;line-height:1.45;">{{ a.title }}</div>
                <div class="muted" style="font-size:12.5px;">{{ a.venue || sourceLabel(a.source) }} <span v-if="a.published_at" class="num">· {{ a.published_at }}</span> <span v-if="a.authors">· {{ a.authors }}</span></div>
                <div class="row" style="gap:6px;">
                  <span v-if="a.topic_name" class="pill pill-info">{{ a.topic_name }}</span>
                  <span v-if="a.is_saved" class="pill pill-pass">{{ t('saved_tag') }}</span>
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
              <span>{{ t('plans_empty_home') }}</span>
              <div class="row" style="justify-content:center;">
                <button type="button" class="btn btn-secondary btn-sm" @click="$emit('navigate', 'plans')">{{ t('plans_create_cta') }}</button>
                <button type="button" class="btn btn-primary btn-sm" @click="$emit('navigate', 'workflow')">{{ t('plans_wf_cta') }}</button>
              </div>
            </div>
            <div v-else class="stack" style="gap:10px;">
              <div v-for="p in dash.plans.slice(0, 3)" :key="p.id" class="plan-card">
                <div class="between">
                  <strong style="font-size:14.5px;">{{ p.title }}</strong>
                  <span class="pill pill-info num">{{ p.pct }}%</span>
                </div>
                <div class="prog-track"><div class="prog-fill" :style="{ width: p.pct + '%' }"></div></div>
                <div class="muted num" style="font-size:12.5px;">{{ t('active_status') }} · {{ p.leaf_done }} / {{ p.leaf_total }} <span v-if="p.due_at">· {{ t('due_prefix') }}{{ p.due_at }}</span></div>
                <div class="between" style="font-size:13px;">
                  <span class="muted">{{ t('next_step') }}{{ p.next_step ? p.next_step.title : t('all_done') }}</span>
                  <button v-if="p.next_step" type="button" class="btn btn-secondary btn-sm" @click="setTaskStatus(p.next_step.id, 'done')">{{ t('complete_next') }}</button>
                </div>
              </div>
            </div>
          </div>

          <div v-if="paperMounts.length" class="card stack" style="gap:8px;">
            <div class="between">
              <h3>{{ t('nav_workflow') }}</h3>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'workflow')">{{ t('view_all') }}</button>
            </div>
            <div v-for="m in paperMounts" :key="'pw-' + m.id" class="plan-card" style="padding:11px 13px;">
              <div class="between">
                <strong>{{ m.paper_workspace.title || m.label }}</strong>
                <span class="pill pill-info">{{ m.paper_workspace.track }}</span>
              </div>
              <div class="between">
                <span class="muted">{{ m.label }}</span>
                <button type="button" class="btn btn-secondary btn-sm" @click="$emit('inspect-paper', m.path)">{{ t('view_all') }}</button>
              </div>
            </div>
          </div>

          <div v-if="projectMounts.length" class="card stack" style="gap:8px;">
            <div class="between">
              <h3>{{ t('nav_files') }}</h3>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('navigate', 'files')">{{ t('view_all') }}</button>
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
