/* FilesMountsView — Whitelisted Local Directories & Read-Only External project-kit Project Mounts */
import { apiDelete, apiPost } from "../lib/api.js?v=1.0.0";

const { ref } = window.Vue;

export default {
  props: { mounts: { type: Array, default: () => [] } },
  emits: ["changed", "toast"],
  setup(_, { emit }) {
    const label = ref("");
    const path = ref("");
    const kind = ref("files");

    async function addMount() {
      if (!label.value.trim() || !path.value.trim()) return;
      try {
        await apiPost("/api/mounts", { label: label.value.trim(), path: path.value.trim(), kind: kind.value });
        label.value = ""; path.value = "";
        emit("changed");
        emit("toast", "已添加常用文件夹");
      } catch (err) {
        emit("toast", err.message || "添加文件夹失败");
      }
    }

    async function openMount(id) {
      try {
        await apiPost(`/api/mounts/${id}/open`, {});
      } catch (err) {
        emit("toast", err.message || "打开目录失败");
      }
    }

    async function removeMount(id) {
      try {
        await apiDelete(`/api/mounts/${id}`);
        emit("changed");
        emit("toast", "已取消关联（本地文件不受影响）");
      } catch (err) {
        emit("toast", err.message || "取消关联失败");
      }
    }

    return { label, path, kind, addMount, openMount, removeMount };
  },
  template: `
    <section class="stack">
      <div class="card stack">
        <h2>本机文件与关联目录</h2>
        <div class="muted">把常用的资料文件夹或研究目录添加到这里，即可快速检索文件并查看进度，不会改动本机任何文件。</div>
        <div class="row">
          <input class="input" style="width:160px;" v-model="label" placeholder="名称（如：文献库）" />
          <input class="input" style="flex:1;min-width:240px;" v-model="path" placeholder="本机完整目录路径（如：~/Documents/Papers 或 C:\\Research\\Papers）" @keydown.enter="addMount" />
          <select class="select" v-model="kind" aria-label="目录类型">
            <option value="files">常用资料文件夹</option>
            <option value="project_kit">研究项目目录</option>
          </select>
          <button type="button" class="btn btn-primary" @click="addMount">+ 添加文件夹</button>
        </div>
      </div>

      <div class="card stack">
        <div v-if="!mounts.length" class="empty-box">暂未添加常用文件夹。添加后可直接在顶部搜索框快速定位本机资料。</div>
        <div v-for="m in mounts" :key="m.id" class="plan-card">
          <div class="between">
            <div class="row">
              <strong>{{ m.label }}</strong>
              <span class="pill" :class="m.kind === 'project_kit' ? 'pill-info' : ''">{{ m.kind === 'project_kit' ? '研究项目' : '资料文件夹' }}</span>
              <span v-if="!m.exists" class="pill pill-danger">目录不存在</span>
            </div>
            <div class="row">
              <button type="button" class="btn btn-secondary btn-sm" @click="openMount(m.id)">打开文件夹 ↗</button>
              <button type="button" class="btn btn-ghost btn-sm" @click="removeMount(m.id)">取消关联</button>
            </div>
          </div>
          <div class="muted num">{{ m.path }}</div>
          <div v-if="m.kind === 'project_kit' && m.exists" class="muted">
            状态：{{ m.status_line }} · 进度 {{ m.pct }}%（待办 {{ m.open_tasks }} / 已完 {{ m.done_tasks }}）
          </div>
        </div>
      </div>
    </section>
  `,
};
