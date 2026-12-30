/* TaskEditModal — Full Task Editing (Title, Category, Priority, Due, Reminder, Repeat & Notes) */
import { apiDelete, apiPatch } from "../lib/api.js?v=1.1.0";
import { t, catLabel } from "../lib/i18n.js?v=1.1.0";

const { ref, onMounted, onUnmounted } = window.Vue;
const PRESET_CATS = ["科研", "工作", "学习", "生活"];
const REPEAT_KEYS = [
  { id: "", key: "rep_none" },
  { id: "daily", key: "rep_daily" },
  { id: "weekly", key: "rep_weekly" },
  { id: "monthly", key: "rep_monthly" },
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
          title: title.value.trim(), category: category.value.trim() || "科研",
          priority: priority.value, due_at: dueAt.value.trim(),
          remind_at: remindAt.value.trim(), repeat_rule: repeatRule.value, note: note.value.trim(),
        });
        emit("saved"); emit("close");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally { saving.value = false; }
    }

    async function remove() {
      if (saving.value || !window.confirm(t("confirm_del_task"))) return;
      saving.value = true;
      try {
        await apiDelete(`/api/tasks/${props.task.id}`);
        emit("deleted"); emit("close");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally { saving.value = false; }
    }

    onMounted(() => { prevFocus = document.activeElement; modalEl.value?.focus(); });
    onUnmounted(() => { prevFocus?.focus?.(); });

    return { t, catLabel, PRESET_CATS, REPEAT_KEYS, title, category, priority, dueAt, remindAt, repeatRule, note, saving, modalEl, save, remove };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div ref="modalEl" class="modal-card stack" tabindex="-1" role="dialog" aria-modal="true" :aria-label="t('edit_task_title')">
        <div class="between">
          <h2>{{ t('edit_task_title') }}</h2>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">{{ t('cancel_btn') }}</button>
        </div>
        <label class="field-label">
          <span>{{ t('edit_title_lbl') }}</span>
          <input class="input" v-model="title" :placeholder="t('tasks_title_ph')" @keydown.enter="save" />
        </label>
        <div class="two-col">
          <label class="field-label">
            <span>{{ t('edit_cat_lbl') }}</span>
            <input class="input" v-model="category" />
            <div class="row" style="gap:5px;margin-top:2px;">
              <button v-for="c in PRESET_CATS" :key="c" type="button" class="btn btn-sm" :class="category === c ? 'btn-primary' : 'btn-secondary'" @click="category = c">{{ catLabel(c) }}</button>
            </div>
          </label>
          <label class="field-label">
            <span>{{ t('edit_prio_lbl') }}</span>
            <select class="select" v-model="priority">
              <option value="urgent">{{ t('prio_urgent') }}</option>
              <option value="high">{{ t('prio_high') }}</option>
              <option value="normal">{{ t('prio_normal') }}</option>
              <option value="low">{{ t('prio_low') }}</option>
            </select>
          </label>
        </div>
        <div class="two-col">
          <label class="field-label"><span>{{ t('edit_due_lbl') }}</span><input class="input" type="date" v-model="dueAt" /></label>
          <label class="field-label"><span>{{ t('edit_remind_lbl') }}</span><input class="input" v-model="remindAt" placeholder="2026-12-30 09:30" /></label>
        </div>
        <div class="field-label">
          <span>{{ t('edit_rep_lbl') }}</span>
          <div class="seg-bar" style="align-self:flex-start;">
            <button v-for="r in REPEAT_KEYS" :key="r.id" type="button" class="seg-btn" :class="{ active: repeatRule === r.id }" @click="repeatRule = r.id">{{ t(r.key) }}</button>
          </div>
        </div>
        <label class="field-label"><span>{{ t('edit_note_lbl') }}</span><textarea class="textarea" v-model="note"></textarea></label>
        <div class="between" style="padding-top:4px;">
          <button type="button" class="btn btn-danger-soft btn-sm" :disabled="saving" @click="remove">{{ t('edit_del_btn') }}</button>
          <div class="row">
            <button type="button" class="btn btn-secondary" @click="$emit('close')">{{ t('cancel_btn') }}</button>
            <button type="button" class="btn btn-primary" :disabled="saving || !title.trim()" @click="save">{{ saving ? t('saving_btn') : t('save_btn') }}</button>
          </div>
        </div>
      </div>
    </div>
  `,
};
