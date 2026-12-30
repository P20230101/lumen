/* TaskEditModal — Full Task Editing (Title, Category, Priority, Due, Reminder, Repeat & Notes) */
import { apiDelete, apiPatch } from "../lib/api.js?v=1.0.0";

const { ref, onMounted, onUnmounted } = window.Vue;
const PRESET_CATS = ["科研", "工作", "学习", "生活"];
const REPEAT_OPTS = [
  { id: "", label: "不重复" },
  { id: "daily", label: "每天" },
  { id: "weekly", label: "每周" },
  { id: "monthly", label: "每月" },
];

export default {
  props: { task: { type: Object, required: true } },
  emits: ["close", "saved", "deleted", "toast"],
  setup(props, { emit }) {
    const title = ref(props.task.title || "");
    const category = ref(props.task.category || "科研");
    const priority = ref(props.task.priority || "normal");
    const dueAt = ref((props.task.due_at || "").slice(0, 10));
    const remindAt = ref(props.task.remind_at || "");
    const repeatRule = ref(props.task.repeat_rule || "");
    const note = ref(props.task.note || "");
    const saving = ref(false);
    const modalEl = ref(null);
    let prevFocus = null;

    async function save() {
      if (!title.value.trim() || saving.value) return;
      saving.value = true;
      try {
        await apiPatch(`/api/tasks/${props.task.id}`, {
          title: title.value.trim(),
          category: category.value.trim() || "科研",
          priority: priority.value,
          due_at: dueAt.value.trim(),
          remind_at: remindAt.value.trim(),
          repeat_rule: repeatRule.value,
          note: note.value.trim(),
        });
        emit("saved");
        emit("toast", "已更新待办内容");
        emit("close");
      } catch (err) {
        emit("toast", err.message || "保存失败，请重试");
      } finally {
        saving.value = false;
      }
    }

    async function remove() {
      if (saving.value) return;
      saving.value = true;
      try {
        await apiDelete(`/api/tasks/${props.task.id}`);
        emit("deleted");
        emit("toast", "已删除该待办");
        emit("close");
      } catch (err) {
        emit("toast", err.message || "删除失败");
      } finally {
        saving.value = false;
      }
    }

    onMounted(() => { prevFocus = document.activeElement; modalEl.value?.focus(); });
    onUnmounted(() => { prevFocus?.focus?.(); });

    return { PRESET_CATS, REPEAT_OPTS, title, category, priority, dueAt, remindAt, repeatRule, note, saving, modalEl, save, remove };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div ref="modalEl" class="modal-card stack" tabindex="-1" role="dialog" aria-modal="true" aria-label="编辑待办">
        <div class="between">
          <h2>编辑待办</h2>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">取消</button>
        </div>

        <label class="field-label">
          <span>待办标题</span>
          <input class="input" v-model="title" placeholder="输入待办标题…" @keydown.enter="save" />
        </label>

        <div class="two-col">
          <label class="field-label">
            <span>分类</span>
            <input class="input" v-model="category" placeholder="科研 / 工作 / 学习 / 生活" />
            <div class="row" style="gap:5px;margin-top:2px;">
              <button v-for="c in PRESET_CATS" :key="c" type="button" class="btn btn-sm" :class="category === c ? 'btn-primary' : 'btn-secondary'" @click="category = c">{{ c }}</button>
            </div>
          </label>
          <label class="field-label">
            <span>优先级</span>
            <select class="select" v-model="priority">
              <option value="urgent">紧急</option>
              <option value="high">高</option>
              <option value="normal">普通</option>
              <option value="low">低</option>
            </select>
            <span class="muted" style="font-size:12px;margin-top:2px;">高优先级会自动排到清单最前面</span>
          </label>
        </div>

        <div class="two-col">
          <label class="field-label">
            <span>截止日期</span>
            <input class="input" type="date" v-model="dueAt" />
          </label>
          <label class="field-label">
            <span>提醒时间（可选）</span>
            <input class="input" v-model="remindAt" placeholder="如 2026-12-30 09:30" />
          </label>
        </div>

        <div class="field-label">
          <span>重复周期</span>
          <div class="seg-bar" style="align-self:flex-start;">
            <button v-for="r in REPEAT_OPTS" :key="r.id" type="button" class="seg-btn" :class="{ active: repeatRule === r.id }" @click="repeatRule = r.id">{{ r.label }}</button>
          </div>
          <span class="muted" style="font-size:12px;">勾选完成后，会自动生成下一周期的待办</span>
        </div>

        <label class="field-label">
          <span>备注</span>
          <textarea class="textarea" v-model="note" placeholder="补充细节、参考链接或执行要点…"></textarea>
        </label>

        <div class="between" style="padding-top:4px;">
          <button type="button" class="btn btn-danger-soft btn-sm" :disabled="saving" @click="remove">删除此条</button>
          <div class="row">
            <button type="button" class="btn btn-secondary" @click="$emit('close')">取消</button>
            <button type="button" class="btn btn-primary" :disabled="saving || !title.trim()" @click="save">{{ saving ? '保存中…' : '保存修改' }}</button>
          </div>
        </div>
      </div>
    </div>
  `,
};
