/* PlansView — Plans -> Milestones -> Tasks -> Subtasks with Inline Edit, Pause & Milestone Rename */
import { apiDelete, apiGet, apiPatch, apiPost } from "../lib/api.js?v=1.1.0";
import { t } from "../lib/i18n.js?v=1.1.0";

const { ref, watch } = window.Vue;

export default {
  props: {
    mounts: { type: Array, default: () => [] },
    refreshTick: { type: Number, default: 0 },
  },
  emits: ["changed", "toast"],
  setup(props, { emit }) {
    const statusFilter = ref("active");
    const plans = ref([]);
    const summary = ref({ total: 0, active: 0, done: 0, leaf_done: 0, leaf_total: 0, overall_pct: 0 });
    const newTitle = ref("");
    const newDesc = ref("");
    const newDue = ref("");
    const msDrafts = ref({});
    const taskDrafts = ref({});
    const subDrafts = ref({});
    const editPlanId = ref(null);
    const editPlanForm = ref({ title: "", description: "", due_at: "" });
    const editMsId = ref(null);
    const editMsTitle = ref("");

    async function load() {
      try {
        const res = await apiGet(`/api/plans?status=${encodeURIComponent(statusFilter.value)}`);
        plans.value = res.items || [];
        summary.value = res.summary || summary.value;
      } catch (err) {
        emit("toast", err.message || "加载研究计划失败");
      }
    }

    watch([() => props.refreshTick, statusFilter], load, { immediate: true });

    async function runMutation(fn, okMsg = "") {
      try {
        await fn();
        await load();
        emit("changed");
        if (okMsg) emit("toast", okMsg);
      } catch (err) {
        emit("toast", err?.message || "操作失败，请重试");
      }
    }

    async function createPlan() {
      if (!newTitle.value.trim()) return;
      await runMutation(async () => {
        await apiPost("/api/plans", { title: newTitle.value.trim(), description: newDesc.value.trim(), due_at: newDue.value.trim() });
        newTitle.value = ""; newDesc.value = ""; newDue.value = "";
      }, "已新建计划并创建第一阶段");
    }

    function startEditPlan(p) {
      editPlanId.value = p.id;
      editPlanForm.value = { title: p.title, description: p.description || "", due_at: (p.due_at || "").slice(0, 10) };
    }
    async function saveEditPlan(pid) {
      if (!editPlanForm.value.title.trim()) return;
      await runMutation(async () => {
        await apiPatch(`/api/plans/${pid}`, {
          title: editPlanForm.value.title.trim(),
          description: editPlanForm.value.description.trim(),
          due_at: editPlanForm.value.due_at.trim(),
        });
        editPlanId.value = null;
      }, "已更新计划信息");
    }

    function startEditMs(ms) { editMsId.value = ms.id; editMsTitle.value = ms.title; }
    async function saveEditMs(msId) {
      if (!editMsTitle.value.trim()) return;
      await runMutation(async () => {
        await apiPatch(`/api/plans/milestones/${msId}`, { title: editMsTitle.value.trim() });
        editMsId.value = null;
      }, "已更新阶段名称");
    }

    const setPlanStatus = (plan, st, msg = "") => runMutation(() => apiPatch(`/api/plans/${plan.id}`, { status: st }), msg);
    const deletePlan = (planId) => {
      if (!window.confirm(t("confirm_del_plan"))) return;
      return runMutation(() => apiDelete(`/api/plans/${planId}`), "已删除计划");
    };

    async function addMilestone(planId) {
      const t = (msDrafts.value[planId] || "").trim();
      if (!t) return;
      await runMutation(async () => {
        await apiPost(`/api/plans/${planId}/milestones`, { title: t });
        msDrafts.value[planId] = "";
      });
    }

    async function addTask(planId, milestoneId) {
      const key = `${planId}:${milestoneId}`;
      const t = (taskDrafts.value[key] || "").trim();
      if (!t) return;
      await runMutation(async () => {
        await apiPost("/api/tasks", { title: t, plan_id: planId, milestone_id: milestoneId, category: "研究计划" });
        taskDrafts.value[key] = "";
      });
    }

    async function addSubtask(parentId) {
      const t = (subDrafts.value[parentId] || "").trim();
      if (!t) return;
      await runMutation(async () => {
        await apiPost("/api/tasks", { title: t, parent_id: parentId, category: "子任务" });
        subDrafts.value[parentId] = "";
      });
    }

    const toggleTask = (t) => runMutation(() => apiPatch(`/api/tasks/${t.id}`, { status: t.status === "done" ? "todo" : "done" }));

    return {
      statusFilter, plans, summary, newTitle, newDesc, newDue, msDrafts, taskDrafts, subDrafts,
      editPlanId, editPlanForm, editMsId, editMsTitle,
      createPlan, startEditPlan, saveEditPlan, startEditMs, saveEditMs,
      setPlanStatus, deletePlan, addMilestone, addTask, addSubtask, toggleTask,
    };
  },
  template: `
    <section class="stack">
      <div class="card stack">
        <div class="between">
          <div class="row">
            <h2>研究与学习计划</h2>
            <span class="pill pill-info num">{{ summary.active }} 个进行中 · {{ summary.leaf_done }}/{{ summary.leaf_total }} 项完成 ({{ summary.overall_pct }}%)</span>
          </div>
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: statusFilter === 'active' }" @click="statusFilter = 'active'">进行中</button>
            <button type="button" class="seg-btn" :class="{ active: statusFilter === 'paused' }" @click="statusFilter = 'paused'">已暂停</button>
            <button type="button" class="seg-btn" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">已完成</button>
            <button type="button" class="seg-btn" :class="{ active: statusFilter === 'archived' }" @click="statusFilter = 'archived'">归档</button>
            <button type="button" class="seg-btn" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">全部</button>
          </div>
        </div>
        <div class="row">
          <input class="input" style="flex:1;min-width:190px;" v-model="newTitle" placeholder="新计划名称（如：论文撰写 / 课题实验 / 读书计划）…" @keydown.enter="createPlan" />
          <input class="input" style="flex:1;min-width:160px;" v-model="newDesc" placeholder="一句话目标（可选）" />
          <input class="input" style="width:150px;" type="date" v-model="newDue" aria-label="截止日期" />
          <button type="button" class="btn btn-primary" @click="createPlan">+ 新建计划</button>
        </div>
      </div>

      <div v-if="!plans.length" class="card"><div class="empty-box"><span>当前分类下暂无计划，在上方创建一个大目标并拆成阶段与子任务。</span></div></div>

      <div v-for="p in plans" :key="p.id" class="card stack">
        <div v-if="editPlanId === p.id" class="note-box">
          <div class="row">
            <input class="input" style="flex:1;" v-model="editPlanForm.title" placeholder="计划标题" />
            <input class="input" style="width:150px;" type="date" v-model="editPlanForm.due_at" />
          </div>
          <input class="input" v-model="editPlanForm.description" placeholder="一句话说明…" />
          <div class="row" style="justify-content:flex-end;">
            <button type="button" class="btn btn-ghost btn-sm" @click="editPlanId = null">取消</button>
            <button type="button" class="btn btn-primary btn-sm" @click="saveEditPlan(p.id)">保存</button>
          </div>
        </div>
        <div v-else class="between">
          <div>
            <h3>{{ p.title }}</h3>
            <div class="muted">{{ p.description || '按里程碑与子任务自动核算完成率' }} <span v-if="p.due_at" class="num">· 截止 {{ p.due_at }}</span></div>
          </div>
          <div class="row">
            <span class="pill pill-info num">{{ p.pct }}% ({{ p.leaf_done }}/{{ p.leaf_total }})</span>
            <button type="button" class="btn btn-secondary btn-sm" @click="startEditPlan(p)">编辑</button>
            <button v-if="p.status === 'active'" type="button" class="btn btn-ghost btn-sm" @click="setPlanStatus(p, 'paused', '已暂停该计划')">暂停</button>
            <button v-else-if="p.status === 'paused'" type="button" class="btn btn-secondary btn-sm" @click="setPlanStatus(p, 'active', '已恢复进行')">恢复</button>
            <button v-if="p.status !== 'done'" type="button" class="btn btn-secondary btn-sm" @click="setPlanStatus(p, 'done', '已标为完成')">标为完成</button>
            <button v-if="p.status !== 'archived'" type="button" class="btn btn-ghost btn-sm" @click="setPlanStatus(p, 'archived', '已归档')">归档</button>
            <button type="button" class="btn btn-ghost btn-sm" @click="deletePlan(p.id)">删除</button>
          </div>
        </div>
        <div class="prog-track"><div class="prog-fill" :style="{ width: p.pct + '%' }"></div></div>
        <div class="muted">下一步：<strong>{{ p.next_step ? p.next_step.title : '所有任务已完成 ✓' }}</strong></div>

        <div v-for="ms in p.milestones" :key="ms.id" class="ms-box">
          <div class="between">
            <div v-if="editMsId === ms.id" class="row" style="flex:1;">
              <input class="input" style="max-width:260px;padding:5px 9px;" v-model="editMsTitle" @keydown.enter="saveEditMs(ms.id)" />
              <button type="button" class="btn btn-primary btn-sm" @click="saveEditMs(ms.id)">保存</button>
              <button type="button" class="btn btn-ghost btn-sm" @click="editMsId = null">取消</button>
            </div>
            <div v-else class="row">
              <strong>{{ ms.title }}</strong>
              <button type="button" class="btn btn-ghost btn-sm" style="padding:2px 6px;" @click="startEditMs(ms)">改名</button>
            </div>
            <span class="muted num">{{ ms.done_count }} / {{ ms.total_count }} ({{ ms.pct }}%)</span>
          </div>
          <div v-for="t in ms.tasks" :key="t.id" class="stack" style="gap:6px;">
            <div class="task-item" :class="{ done: t.status === 'done' }">
              <input type="checkbox" class="task-check" :checked="t.status === 'done'" @change="toggleTask(t)" :aria-label="'切换任务完成状态：' + t.title" />
              <div class="task-main"><div class="task-title">{{ t.title }}</div></div>
              <input class="input" style="width:170px;padding:5px 9px;font-size:12.5px;" v-model="subDrafts[t.id]" placeholder="+ 子任务回车" @keydown.enter="addSubtask(t.id)" />
            </div>
            <div v-if="t.subtasks?.length" class="subtask-list">
              <div v-for="s in t.subtasks" :key="s.id" class="task-item" :class="{ done: s.status === 'done' }" style="padding:7px 11px;">
                <input type="checkbox" class="task-check" :checked="s.status === 'done'" @change="toggleTask(s)" :aria-label="'切换子任务完成状态：' + s.title" />
                <div class="task-main"><div class="task-title" style="font-size:13.5px;">{{ s.title }}</div></div>
              </div>
            </div>
          </div>
          <div class="row">
            <input class="input" style="flex:1;" v-model="taskDrafts[p.id + ':' + ms.id]" placeholder="给本阶段新增一条任务，回车确认…" @keydown.enter="addTask(p.id, ms.id)" />
            <button type="button" class="btn btn-secondary btn-sm" @click="addTask(p.id, ms.id)">+ 任务</button>
          </div>
        </div>

        <div v-if="p.ungrouped_tasks?.length" class="ms-box">
          <div class="between"><strong>未分组任务</strong><span class="muted num">{{ p.ungrouped_tasks.length }} 项</span></div>
          <div v-for="t in p.ungrouped_tasks" :key="t.id" class="stack" style="gap:6px;">
            <div class="task-item" :class="{ done: t.status === 'done' }">
              <input type="checkbox" class="task-check" :checked="t.status === 'done'" @change="toggleTask(t)" aria-label="切换任务完成状态" />
              <div class="task-main"><div class="task-title">{{ t.title }}</div></div>
              <input class="input" style="width:170px;padding:5px 9px;font-size:12.5px;" v-model="subDrafts[t.id]" placeholder="+ 子任务回车" @keydown.enter="addSubtask(t.id)" />
            </div>
            <div v-if="t.subtasks?.length" class="subtask-list">
              <div v-for="s in t.subtasks" :key="s.id" class="task-item" :class="{ done: s.status === 'done' }" style="padding:7px 11px;">
                <input type="checkbox" class="task-check" :checked="s.status === 'done'" @change="toggleTask(s)" aria-label="切换子任务完成状态" />
                <div class="task-main"><div class="task-title" style="font-size:13.5px;">{{ s.title }}</div></div>
              </div>
            </div>
          </div>
        </div>

        <div class="row">
          <input class="input" style="max-width:260px;" v-model="msDrafts[p.id]" placeholder="新增阶段里程碑（如：第二阶段）…" @keydown.enter="addMilestone(p.id)" />
          <button type="button" class="btn btn-ghost btn-sm" @click="addMilestone(p.id)">+ 里程碑</button>
        </div>
      </div>
    </section>
  `,
};
