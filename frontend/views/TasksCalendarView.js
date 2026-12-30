/* TasksCalendarView — Categorized Tasks + Full Edit + Repeat + Interactive Calendar Timeline */
import { apiDelete, apiGet, apiPatch, apiPost, prioClass, prioLabel } from "../lib/api.js?v=1.1.0";
import { t, catLabel, repeatLabel, uiLocale } from "../lib/i18n.js?v=1.1.0";

const { ref, watch } = window.Vue;

export default {
  props: { refreshTick: { type: Number, default: 0 } },
  emits: ["edit-task", "changed", "toast"],
  setup(props, { emit }) {
    const mode = ref("tasks");
    const statusFilter = ref("todo");
    const catFilter = ref("");
    const calTab = ref("days");
    const tasks = ref([]);
    const categories = ref(["科研", "工作", "学习", "生活"]);
    const counts = ref({ all: 0, todo: 0, done: 0, cancelled: 0 });
    const cal = ref({ days: [], unscheduled: [], overdue: [], counts: { scheduled: 0, unscheduled: 0, overdue: 0 } });

    const newTitle = ref("");
    const newCat = ref("科研");
    const newPrio = ref("normal");
    const newDue = ref("");
    const newRepeat = ref("");

    async function load() {
      try {
        const qs = new URLSearchParams({ status: statusFilter.value, category: catFilter.value, top_only: "true" });
        const [tRes, cRes] = await Promise.all([apiGet(`/api/tasks?${qs}`), apiGet("/api/calendar")]);
        tasks.value = tRes.items || [];
        categories.value = tRes.categories || categories.value;
        counts.value = tRes.counts || counts.value;
        cal.value = cRes;
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      }
    }

    watch([() => props.refreshTick, statusFilter, catFilter], load, { immediate: true });

    async function createTask() {
      if (!newTitle.value.trim()) return;
      try {
        await apiPost("/api/tasks", {
          title: newTitle.value.trim(),
          category: newCat.value.trim() || "科研",
          priority: newPrio.value,
          due_at: newDue.value.trim(),
          repeat_rule: newRepeat.value,
        });
        newTitle.value = ""; newDue.value = ""; newRepeat.value = "";
        await load(); emit("changed");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      }
    }

    async function toggleDone(item) {
      const next = item.status === "done" ? "todo" : "done";
      try {
        const res = await apiPatch(`/api/tasks/${item.id}`, { status: next });
        await load(); emit("changed");
        if (res?.spawned) {
          emit("toast", uiLocale.value === "en" ? `Completed! Next recurring task scheduled (${res.spawned.due_at || "next"})` : `已完成，已自动生成下一周期待办（${res.spawned.due_at || "下期"}）`);
        }
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      }
    }

    async function removeTask(id) {
      if (!window.confirm(t("confirm_del_task"))) return;
      try {
        await apiDelete(`/api/tasks/${id}`);
        await load(); emit("changed");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      }
    }

    return {
      t, catLabel, repeatLabel, mode, statusFilter, catFilter, calTab, tasks, categories, counts, cal,
      newTitle, newCat, newPrio, newDue, newRepeat, createTask, toggleDone, removeTask, prioClass, prioLabel,
    };
  },
  template: `
    <section class="stack">
      <div class="card stack">
        <div class="between">
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: mode === 'tasks' }" @click="mode = 'tasks'">{{ t('tasks_list_tab') }} ({{ counts.todo }})</button>
            <button type="button" class="seg-btn" :class="{ active: mode === 'calendar' }" @click="mode = 'calendar'">{{ t('tasks_cal_tab') }} ({{ cal.counts.scheduled }})</button>
          </div>
          <div v-if="mode === 'tasks'" class="row">
            <div class="seg-bar">
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">{{ t('tab_all') }}</button>
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'todo' }" @click="statusFilter = 'todo'">{{ t('tab_todo') }}</button>
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">{{ t('tab_done') }}</button>
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'cancelled' }" @click="statusFilter = 'cancelled'">{{ t('tab_cancelled') }}</button>
            </div>
            <select class="select" v-model="catFilter" :aria-label="t('tasks_all_cats')">
              <option value="">{{ t('tasks_all_cats') }}</option>
              <option v-for="c in categories" :key="c" :value="c">{{ catLabel(c) }}</option>
            </select>
          </div>
        </div>

        <div class="row">
          <input class="input" style="flex:1;min-width:180px;" v-model="newTitle" :placeholder="t('tasks_title_ph')" @keydown.enter="createTask" />
          <input class="input" style="width:104px;" v-model="newCat" :placeholder="t('tasks_cat_ph')" />
          <select class="select" v-model="newPrio" :aria-label="t('edit_prio_lbl')">
            <option value="urgent">{{ t('prio_urgent') }}</option>
            <option value="high">{{ t('prio_high') }}</option>
            <option value="normal">{{ t('prio_normal') }}</option>
            <option value="low">{{ t('prio_low') }}</option>
          </select>
          <input class="input" style="width:146px;" type="date" v-model="newDue" :aria-label="t('edit_due_lbl')" />
          <select class="select" v-model="newRepeat" :aria-label="t('edit_rep_lbl')">
            <option value="">{{ t('rep_none') }}</option>
            <option value="daily">{{ t('rep_daily') }}</option>
            <option value="weekly">{{ t('rep_weekly') }}</option>
            <option value="monthly">{{ t('rep_monthly') }}</option>
          </select>
          <button type="button" class="btn btn-primary" @click="createTask">{{ t('tasks_new_btn') }}</button>
        </div>
      </div>

      <div v-if="mode === 'tasks'" class="card stack">
        <div v-if="!tasks.length" class="empty-box"><span>{{ t('tasks_empty') }}</span></div>
        <div v-else class="stack" style="gap:9px;">
          <div v-for="item in tasks" :key="item.id" class="task-item" :class="{ done: item.status === 'done' }">
            <input type="checkbox" class="task-check" :checked="item.status === 'done'" @change="toggleDone(item)" :aria-label="item.title" />
            <div class="task-main">
              <div class="task-title">{{ item.title }}</div>
              <div class="task-meta">
                <span>{{ catLabel(item.category) }}</span>
                <span v-if="item.remind_at" class="num">· {{ t('remind_prefix') }}{{ item.remind_at }}</span>
                <span v-else-if="item.due_at" class="num">· {{ t('due_prefix') }}{{ item.due_at }}</span>
                <span v-if="item.repeat_rule" class="pill pill-info" style="padding:1px 7px;font-size:11px;">{{ repeatLabel(item.repeat_rule) }}</span>
                <span v-if="item.note">· {{ item.note }}</span>
              </div>
            </div>
            <span class="pill" :class="prioClass(item.priority)">{{ prioLabel(item.priority) }}</span>
            <button type="button" class="task-action-btn" @click="$emit('edit-task', item)" :title="t('edit_task_title')" :aria-label="t('edit_task_title')">
              <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>
            </button>
            <button type="button" class="btn btn-ghost btn-sm" @click="removeTask(item.id)">{{ t('delete_btn') }}</button>
          </div>
        </div>
      </div>

      <div v-else class="card stack">
        <div class="seg-bar" style="align-self:flex-start;">
          <button type="button" class="seg-btn" :class="{ active: calTab === 'days' }" @click="calTab = 'days'">{{ t('cal_scheduled') }} ({{ cal.counts.scheduled }})</button>
          <button type="button" class="seg-btn" :class="{ active: calTab === 'unscheduled' }" @click="calTab = 'unscheduled'">{{ t('cal_unscheduled') }} ({{ cal.counts.unscheduled }})</button>
          <button type="button" class="seg-btn" :class="{ active: calTab === 'overdue' }" @click="calTab = 'overdue'">{{ t('cal_overdue') }} ({{ cal.counts.overdue }})</button>
        </div>
        <template v-if="calTab === 'days'">
          <div v-if="!cal.days.length" class="empty-box"><span>{{ t('cal_empty_days') }}</span></div>
          <div v-for="g in cal.days" :key="g.date" class="stack" style="gap:7px;">
            <strong class="num" style="color:var(--accent);font-size:14px;">{{ g.date }}</strong>
            <div v-for="it in g.items" :key="it.kind + '-' + it.id" class="task-item">
              <input v-if="it.kind === 'task'" type="checkbox" class="task-check" :checked="false" @change="toggleDone({ id: it.id, status: 'todo' })" :aria-label="it.title" />
              <div class="task-main">
                <div class="task-title">{{ it.title }}</div>
                <div class="muted">{{ catLabel(it.category) }} · {{ it.tag }} {{ it.time_label }}</div>
              </div>
              <span class="pill" :class="prioClass(it.priority)">{{ prioLabel(it.priority) }}</span>
            </div>
          </div>
        </template>
        <template v-else-if="calTab === 'unscheduled'">
          <div v-if="!cal.unscheduled.length" class="empty-box"><span>{{ t('cal_empty_unsched') }}</span></div>
          <div v-for="it in cal.unscheduled" :key="it.id" class="task-item">
            <input type="checkbox" class="task-check" :checked="false" @change="toggleDone({ id: it.id, status: 'todo' })" :aria-label="it.title" />
            <div class="task-main"><div class="task-title">{{ it.title }}</div><div class="muted">{{ catLabel(it.category) }}</div></div>
            <span class="pill" :class="prioClass(it.priority)">{{ prioLabel(it.priority) }}</span>
          </div>
        </template>
        <template v-else>
          <div v-if="!cal.overdue.length" class="empty-box"><span>{{ t('cal_empty_overdue') }}</span></div>
          <div v-for="it in cal.overdue" :key="it.kind + '-' + it.id" class="task-item">
            <input v-if="it.kind === 'task'" type="checkbox" class="task-check" :checked="false" @change="toggleDone({ id: it.id, status: 'todo' })" :aria-label="it.title" />
            <div class="task-main"><div class="task-title">{{ it.title }}</div><div class="muted num">{{ t('due_prefix') }}{{ it.date }} · {{ catLabel(it.category) }}</div></div>
            <span class="pill pill-danger">{{ t('cal_overdue') }}</span>
          </div>
        </template>
      </div>
    </section>
  `,
};
