/* DataBackupModal — One-Click Lossless Backup Export & Safe Pre-Snapshot Restore */
import { apiGet, apiPost } from "../lib/api.js?v=1.0.0";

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
      try {
        stats.value = await apiGet("/api/backup/stats");
      } catch (err) {
        emit("toast", err.message || "读取数据概览失败");
      }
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
        a.href = url;
        a.download = `Lumen_备份_${day}.json`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        emit("toast", "备份文件已导出保存");
      } catch (err) {
        emit("toast", err.message || "导出备份失败");
      } finally {
        busy.value = false;
      }
    }

    function pickFile() { fileInput.value?.click(); }

    async function onFilePicked(ev) {
      const f = ev.target.files?.[0];
      ev.target.value = "";
      if (!f) return;
      if (!window.confirm("从备份恢复将替换为备份文件里的记录（系统会先自动保留一份恢复前快照）。确定继续吗？")) return;
      busy.value = true;
      try {
        const parsed = JSON.parse(await f.text());
        if (!parsed || typeof parsed !== "object" || !parsed.data) throw new Error("备份文件格式不正确");
        await apiPost("/api/backup/import", {
          schema_version: Number(parsed.schema_version || 2),
          data: parsed.data,
        });
        await loadStats();
        emit("restored");
        emit("toast", "数据已完整恢复（已自动留存恢复前快照）");
      } catch (err) {
        emit("toast", err.message || "恢复失败，原数据未受影响");
      } finally {
        busy.value = false;
      }
    }

    onMounted(() => { prevFocus = document.activeElement; modalEl.value?.focus(); loadStats(); });
    onUnmounted(() => { prevFocus?.focus?.(); });

    return { stats, busy, fileInput, modalEl, exportBackup, pickFile, onFilePicked };
  },
  template: `
    <div class="modal-backdrop" @click.self="$emit('close')">
      <div ref="modalEl" class="modal-card stack" tabindex="-1" role="dialog" aria-modal="true" aria-label="数据备份与恢复">
        <div class="between">
          <h2>数据备份与迁移</h2>
          <button type="button" class="btn btn-ghost btn-sm" @click="$emit('close')">关闭</button>
        </div>

        <div class="muted">你的所有待办、研究计划、收藏文献、精读笔记与外观偏好都保存在本机，可随时一键导出备份或换电脑迁移。</div>

        <div v-if="stats" class="stat-grid">
          <div class="stat-tile"><strong class="num">{{ stats.counts.tasks }}</strong><span class="muted">条待办与子任务</span></div>
          <div class="stat-tile"><strong class="num">{{ stats.counts.plans }}</strong><span class="muted">个研究计划</span></div>
          <div class="stat-tile"><strong class="num">{{ stats.counts.saved_articles }}</strong><span class="muted">篇收藏文献</span></div>
        </div>

        <div v-if="stats" class="muted num" style="font-size:12.5px;">
          当前本地数据体积约 {{ stats.db_size_kb }} KB · 已自动留存 {{ stats.safety_snapshots }} 份安全快照
        </div>

        <div class="row" style="justify-content:flex-end;padding-top:4px;">
          <input ref="fileInput" type="file" accept=".json,application/json" style="display:none;" @change="onFilePicked" />
          <button type="button" class="btn btn-secondary" :disabled="busy" @click="pickFile">从备份文件恢复…</button>
          <button type="button" class="btn btn-primary" :disabled="busy" @click="exportBackup">{{ busy ? '处理中…' : '一键导出备份' }}</button>
        </div>
      </div>
    </div>
  `,
};
