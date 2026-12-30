/* DataBackupModal — One-Click Lossless Backup Export & Safe Pre-Snapshot Restore */
import { apiGet, apiPost } from "../lib/api.js?v=1.1.0";
import { t, uiLocale } from "../lib/i18n.js?v=1.1.0";

const { ref, onMounted, onUnmounted } = window.Vue;

export default {
  emits: ["close", "restored", "toast"],
  setup(_, { emit }) {
    const stats = ref(null);
    const busy = ref(false);
    const fileInput = ref(null);
    const modalEl = ref(null);
    let prevFocus = null;

    async function loadStats() {
      try { stats.value = await apiGet("/api/backup/stats"); }
      catch (err) { emit("toast", err.message || t("toast_refresh_err")); }
    }

    async function exportBackup() {
      if (busy.value) return;
      busy.value = true;
      try {
        const data = await apiGet("/api/backup/export");
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        const day = new Date().toISOString().slice(0, 10).replace(/-/g, "");
        a.href = url; a.download = `lumen_backup_${day}.json`;
        document.body.appendChild(a); a.click(); a.remove();
        URL.revokeObjectURL(url);
        emit("toast", uiLocale.value === "en" ? "Lossless backup exported" : "备份文件已导出保存");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally { busy.value = false; }
    }

    function pickFile() { fileInput.value?.click(); }

    async function onFilePicked(ev) {
      const f = ev.target.files?.[0];
      ev.target.value = "";
      if (!f || !window.confirm(t("backup_confirm"))) return;
      busy.value = true;
      try {
        const parsed = JSON.parse(await f.text());
        if (!parsed || typeof parsed !== "object" || !parsed.data) throw new Error("Invalid backup JSON");
        await apiPost("/api/backup/import", { schema_version: Number(parsed.schema_version || 2), data: parsed.data });
        await loadStats(); emit("restored");
        emit("toast", uiLocale.value === "en" ? "Backup restored (pre-restore snapshot saved)" : "数据已完整恢复（已自动留存恢复前快照）");
      } catch (err) {
        emit("toast", err.message || t("toast_refresh_err"));
      } finally { busy.value = false; }
    }

    onMounted(() => { prevFocus = document.activeElement; modalEl.value?.focus(); loadStats(); });
    onUnmounted(() => { prevFocus?.focus?.(); });
    return { t, uiLocale, stats, busy, fileInput, modalEl, exportBackup, pickFile, onFilePicked };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div ref="modalEl" class="modal-card stack" tabindex="-1" role="dialog" aria-modal="true" :aria-label="t('backup_title')">
        <div class="between">
          <h2>{{ t('backup_title') }}</h2>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">{{ t('close_btn') }}</button>
        </div>
        <div class="muted">{{ t('backup_desc') }}</div>
        <div v-if="stats" class="stat-grid">
          <div class="stat-tile"><strong class="num">{{ stats.counts.tasks }}</strong><span class="muted">{{ t('home_tasks') }}</span></div>
          <div class="stat-tile"><strong class="num">{{ stats.counts.plans }}</strong><span class="muted">{{ t('home_plans') }}</span></div>
          <div class="stat-tile"><strong class="num">{{ stats.counts.saved_articles }}</strong><span class="muted">{{ t('nav_saved') }}</span></div>
        </div>
        <div v-if="stats" class="muted num" style="font-size:12.5px;">
          {{ uiLocale === 'en' ? ('Local SQLite: ' + stats.db_size_kb + ' KB · Safety snapshots: ' + stats.safety_snapshots) : ('当前本地数据体积约 ' + stats.db_size_kb + ' KB · 已自动留存 ' + stats.safety_snapshots + ' 份安全快照') }}
        </div>
        <div class="row" style="justify-content:flex-end;padding-top:4px;">
          <input ref="fileInput" type="file" accept=".json,application/json" style="display:none;" @change="onFilePicked" />
          <button type="button" class="btn btn-secondary" :disabled="busy" @click="pickFile">{{ t('backup_restore_btn') }}</button>
          <button type="button" class="btn btn-primary" :disabled="busy" @click="exportBackup">{{ busy ? t('saving_btn') : t('backup_export_btn') }}</button>
        </div>
      </div>
    </div>
  `,
};
