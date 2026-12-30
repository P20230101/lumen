/* TasksCalendarView — Categorized Tasks + Full Edit + Repeat + Calendar Timeline */
import { apiDelete, apiGet, apiPatch, apiPost, prioClass, prioLabel } from "../lib/api.js?v=1.0.0";

const { ref, watch } = window.Vue;
const REPEAT_LABELS = { daily: "每天", weekly: "每周", monthly: "每月" };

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
        emit("toast", err.message || "加载待办失败");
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
        newTitle.value = "";
        newDue.value = "";
        newRepeat.value = "";
        await load();
        emit("changed");
        emit("toast", "已新建待办");
      } catch (err) {
        emit("toast", err.message || "新建失败");
      }
    }

    async function toggleDone(t) {
      const next = t.status === "done" ? "todo" : "done";
      try {
        const res = await apiPatch(`/api/tasks/${t.id}`, { status: next });
        await load();
        emit("changed");
        if (res?.spawned) emit("toast", `已完成，已自动生成下一周期待办（${res.spawned.due_at || "下期"}）`);
      } catch (err) {
        emit("toast", err.message || "更新状态失败");
      }
    }

    async function removeTask(id) {
      try {
        await apiDelete(`/api/tasks/${id}`);
        await load();
        emit("changed");
      } catch (err) {
        emit("toast", err.message || "删除待办失败");
      }
    }

    return {
      REPEAT_LABELS, mode, statusFilter, catFilter, calTab, tasks, categories, counts, cal,
      newTitle, newCat, newPrio, newDue, newRepeat, createTask, toggleDone, removeTask, prioClass, prioLabel,
    };
  },
  template: `
    <section class="stack">
      <div class="card stack">
        <div class="between">
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: mode === 'tasks' }" @click="mode = 'tasks'">待办清单 ({{ counts.todo }})</button>
            <button type="button" class="seg-btn" :class="{ active: mode === 'calendar' }" @click="mode = 'calendar'">日历日程 ({{ cal.counts.scheduled }})</button>
          </div>
          <div v-if="mode === 'tasks'" class="row">
            <div class="seg-bar">
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">全部</button>
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'todo' }" @click="statusFilter = 'todo'">待处理</button>
              <button type="button" class="seg-btn" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">已完成</button>
            </div>
            <select class="select" v-model="catFilter" aria-label="按分类筛选">
              <option value="">全部分类</option>
              <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
            </select>
          </div>
        </div>

        <div class="row">
          <input class="input" style="flex:1;min-width:180px;" v-model="newTitle" placeholder="输入待办标题…" @keydown.enter="createTask" />
          <input class="input" style="width:104px;" v-model="newCat" placeholder="分类" />
          <select class="select" v-model="newPrio" aria-label="优先级">
            <option value="urgent">紧急</option>
            <option value="high">高</option>
            <option value="normal">普通</option>
            <option value="low">低</option>
          </select>
          <input class="input" style="width:146px;" type="date" v-model="newDue" aria-label="截止日期" />
          <select class="select" v-model="newRepeat" aria-label="重复周期">
            <option value="">不重复</option>
            <option value="daily">每天</option>
            <option value="weekly">每周</option>
            <option value="monthly">每月</option>
          </select>
          <button type="button" class="btn btn-primary" @click="createTask">+ 新建</button>
        </div>
      </div>

      <div v-if="mode === 'tasks'" class="card stack">
        <div v-if="!tasks.length" class="empty-box"><span>当前筛选条件下暂无待办，在上方输入标题即可快速记录。</span></div>
        <div v-else class="stack" style="gap:9px;">
          <div v-for="t in tasks" :key="t.id" class="task-item" :class="{ done: t.status === 'done' }">
            <input type="checkbox" class="task-check" :checked="t.status === 'done'" @change="toggleDone(t)" :aria-label="'标记完成：' + t.title" />
            <div class="task-main">
              <div class="task-title">{{ t.title }}</div>
              <div class="task-meta">
                <span>{{ t.category }}</span>
                <span v-if="t.remind_at" class="num">· 提醒 {{ t.remind_at }}</span>
                <span v-else-if="t.due_at" class="num">· 截止 {{ t.due_at }}</span>
                <span v-if="t.repeat_rule" class="pill pill-info" style="padding:1px 7px;font-size:11px;">{{ REPEAT_LABELS[t.repeat_rule] || t.repeat_rule }}</span>
                <span v-if="t.note">· {{ t.note }}</span>
              </div>
            </div>
            <span class="pill" :class="prioClass(t.priority)">{{ prioLabel(t.priority) }}</span>
            <button type="button" class="task-action-btn" @click="$emit('edit-task', t)" title="编辑详情" aria-label="编辑待办">
              <svg class="ico-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" aria-hidden="true"><path d="M17 3a2.83 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z"/></svg>
            </button>
            <button type="button" class="btn btn-ghost btn-sm" @click="removeTask(t.id)">删除</button>
          </div>
        </div>
      </div>

      <div v-else class="card stack">
        <div class="seg-bar" style="align-self:flex-start;">
          <button type="button" class="seg-btn" :class="{ active: calTab === 'days' }" @click="calTab = 'days'">日程 ({{ cal.counts.scheduled }})</button>
          <button type="button" class="seg-btn" :class="{ active: calTab === 'unscheduled' }" @click="calTab = 'unscheduled'">待安排 ({{ cal.counts.unscheduled }})</button>
          <button type="button" class="seg-btn" :class="{ active: calTab === 'overdue' }" @click="calTab = 'overdue'">已逾期 ({{ cal.counts.overdue }})</button>
        </div>
        <template v-if="calTab === 'days'">
          <div v-if="!cal.days.length" class="empty-box"><span>暂无已排期日程，给待办或研究计划设置日期后会自动汇总到这里。</span></div>
          <div v-for="g in cal.days" :key="g.date" class="stack" style="gap:7px;">
            <strong class="num" style="color:var(--accent);font-size:14px;">{{ g.date }}</strong>
            <div v-for="it in g.items" :key="it.kind + '-' + it.id" class="task-item">
              <div class="task-main">
                <div class="task-title">{{ it.title }}</div>
                <div class="muted">{{ it.category }} · {{ it.tag }} {{ it.time_label }}</div>
              </div>
              <span class="pill" :class="prioClass(it.priority)">{{ prioLabel(it.priority) }}</span>
            </div>
          </div>
        </template>
        <template v-else-if="calTab === 'unscheduled'">
          <div v-if="!cal.unscheduled.length" class="empty-box"><span>所有待办均已安排日期 ✓</span></div>
          <div v-for="it in cal.unscheduled" :key="it.id" class="task-item">
            <div class="task-main"><div class="task-title">{{ it.title }}</div><div class="muted">{{ it.category }}</div></div>
            <span class="pill" :class="prioClass(it.priority)">{{ prioLabel(it.priority) }}</span>
          </div>
        </template>
        <template v-else>
          <div v-if="!cal.overdue.length" class="empty-box"><span>没有已逾期事项，节奏稳健 ✓</span></div>
          <div v-for="it in cal.overdue" :key="it.kind + '-' + it.id" class="task-item">
            <div class="task-main"><div class="task-title">{{ it.title }}</div><div class="muted num">原定 {{ it.date }} · {{ it.category }}</div></div>
            <span class="pill pill-danger">已逾期</span>
          </div>
        </template>
      </div>
    </section>
  `,
};
