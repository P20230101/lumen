/* Lumen WorkflowGateInspector — Human-Friendly Plan Launcher & Interactive 5-Gate Progress Checker */
import { apiGet, apiPost } from "../lib/api.js?v=1.1.0";
import { t } from "../lib/i18n.js?v=1.1.0";
import { GROUP_SUBTRACKS, GROUP_DEFAULT_SUBTRACK, resolveWritingBase } from "../lib/writing_base_map.js?v=1.1.0";

const { ref, computed, watch, onMounted, onUnmounted } = window.Vue;
const STORAGE_SUBTRACK_KEY = "lumen_wf_subtrack_v1";

function safeGetStorage(key, fallback) {
  try { return window.localStorage?.getItem(key) || fallback; } catch (_) { return fallback; }
}
function safeSetStorage(key, val) {
  try { window.localStorage?.setItem(key, val); } catch (_) {}
}

function shellQuote(val, isPath = false) {
  let s = String(val || "");
  if (isPath) s = s.replace(/\\/g, "/");
  return '"' + s.replace(/["$`]/g, "") + '"';
}

async function copyText(text) {
  if (navigator.clipboard?.writeText) {
    try { await navigator.clipboard.writeText(text); return true; } catch (_) {}
  }
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.setAttribute("readonly", "");
  ta.style.position = "fixed";
  ta.style.opacity = "0";
  document.body.appendChild(ta);
  ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (_) {}
  document.body.removeChild(ta);
  return ok;
}

export default {
  name: "WorkflowGateInspector",
  props: {
    groupTrack: { type: String, default: "eng" },
    selectedSubtrack: { type: String, default: "" },
    workingTitle: { type: String, default: "" },
    mounts: { type: Array, default: () => [] },
    initialInspectPath: { type: String, default: "" },
  },
  emits: ["changed", "navigate", "toast", "select-group", "update:selectedSubtrack", "update:workingTitle", "consumed-inspect"],
  setup(props, { emit }) {
    const subtracks = ref([]);
    const tracksLoaded = ref(false);
    const allowedInit = GROUP_SUBTRACKS[props.groupTrack] || ["A1"];
    const initFromProp = props.selectedSubtrack && allowedInit.includes(props.selectedSubtrack) ? props.selectedSubtrack : "";
    const cachedCode = safeGetStorage(STORAGE_SUBTRACK_KEY, GROUP_DEFAULT_SUBTRACK[props.groupTrack] || allowedInit[0]);
    const selectedCode = ref(initFromProp || (allowedInit.includes(cachedCode) ? cachedCode : allowedInit[0]));
    const targetLang = ref("en");
    const dueAt = ref("");
    const engineReady = ref(false);
    const initScript = ref("");
    const inspectPath = ref(props.initialInspectPath || "");
    const inspecting = ref(false);
    const inspectResult = ref(null);
    const activeStageKey = ref("gate1");
    const creatingPlan = ref(false);
    let inspectSeq = 0;
    let isUnmounted = false;
    onUnmounted(() => { isUnmounted = true; });

    function syncSubtrackToGroup(grp) {
      if (!subtracks.value.length) {
        const list = GROUP_SUBTRACKS[grp] || ["A1"];
        if (!list.includes(selectedCode.value)) selectedCode.value = GROUP_DEFAULT_SUBTRACK[grp] || list[0];
        return;
      }
      const cur = subtracks.value.find((s) => s.code === selectedCode.value);
      if (cur && cur.group === grp) return;
      const first = subtracks.value.find((s) => s.group === grp);
      if (first) selectedCode.value = first.code;
    }

    watch(selectedCode, (v) => {
      safeSetStorage(STORAGE_SUBTRACK_KEY, v);
      if (v && v !== props.selectedSubtrack) emit("update:selectedSubtrack", v);
    });
    watch(() => props.selectedSubtrack, (v) => {
      if (v && v !== selectedCode.value) selectedCode.value = v;
    });
    watch(() => props.groupTrack, syncSubtrackToGroup);
    watch(() => props.initialInspectPath, (p) => {
      if (p && p.trim()) {
        const target = p.trim();
        emit("consumed-inspect");
        inspectPath.value = target;
        runInspect(target);
      }
    });

    onMounted(async () => {
      try {
        const res = await apiGet("/api/workflow/tracks");
        if (isUnmounted) return;
        subtracks.value = res.items || [];
        engineReady.value = Boolean(res.engine_ready);
        initScript.value = res.init_script || "";
        syncSubtrackToGroup(props.groupTrack);
        tracksLoaded.value = true;
      } catch (err) {
        if (!isUnmounted) emit("toast", err?.message || "加载细分学科列表失败");
      }
      if (!isUnmounted && props.initialInspectPath && props.initialInspectPath.trim()) {
        const target = props.initialInspectPath.trim();
        emit("consumed-inspect");
        if (inspectSeq === 0) runInspect(target);
      }
    });

    const activeSpec = computed(
      () => subtracks.value.find((s) => s.code === selectedCode.value) || subtracks.value[0] || null
    );
    const activeWritingCard = computed(() => resolveWritingBase(props.groupTrack, selectedCode.value));
    const activeStage = computed(() => {
      const list = inspectResult.value?.stages || [];
      return list.find((s) => s.stage === activeStageKey.value) || list.find((s) => !s.passed) || list[0] || null;
    });

    const cliInitCmd = computed(() => {
      const title = (props.workingTitle || "").trim() || "我的新研究课题";
      const script = initScript.value || "scripts/paper_gates/universal_paper_init.py";
      return `python -B ${shellQuote(script, true)} init --dir "./my-paper" --track ${selectedCode.value} --title ${shellQuote(title)} --lang zh --target-lang ${targetLang.value}`;
    });

    const onSelectSubtrack = (code) => {
      selectedCode.value = code;
      const spec = subtracks.value.find((s) => s.code === code);
      if (spec && spec.group !== props.groupTrack) emit("select-group", spec.group);
    };

    const copyInitCmd = async () => {
      const ok = await copyText(cliInitCmd.value);
      emit("toast", ok ? "已复制新建论文文件夹命令，把目标目录改成你的路径即可运行" : "复制失败");
    };

    const copyToolCmd = async (kind) => {
      const dir = (inspectPath.value || "").trim() || "./my-paper";
      const map = {
        cite: `python -B lumen_cli.py paper cite-audit --bib ${shellQuote(dir + "/references.bib", true)} --json`,
        fig: `python -B lumen_cli.py paper fig-audit --png ${shellQuote(dir + "/figures/fig01.png", true)} --ledger ${shellQuote(dir + "/ledger.json", true)} --write-sidecar --json`,
        sync: `python -B lumen_cli.py paper sync-check --ledger ${shellQuote(dir + "/ledger.json", true)} --doc ${shellQuote(dir + "/manuscript/main.md", true)} --json`,
        docx: `python -B lumen_cli.py paper publish-docx --tex ${shellQuote(dir + "/manuscript/main.tex", true)} --bib ${shellQuote(dir + "/references.bib", true)} --out ${shellQuote(dir + "/manuscript/paper.docx", true)} --lang ${targetLang.value} --json`,
      };
      const ok = await copyText(map[kind] || map.cite);
      emit("toast", ok ? "已复制无头出版/核验命令（支持 --json / --dry-run）" : "复制失败");
    };

    const bootstrapPlan = async () => {
      const title = (props.workingTitle || "").trim() || `${activeSpec.value?.name || "科研"}新论文`;
      creatingPlan.value = true;
      try {
        const res = await apiPost("/api/workflow/bootstrap-plan", {
          title, track_code: selectedCode.value, target_lang: targetLang.value, due_at: dueAt.value,
        });
        emit("changed");
        emit("toast", `已加入「研究计划」：${res.item?.title || title}（4 阶段 / ${res.item?.leaf_total || 0} 项可执行任务）`);
      } catch (err) {
        emit("toast", err?.message || "生成研究计划失败");
      } finally {
        creatingPlan.value = false;
      }
    };

    const runInspect = async (overridePath = "") => {
      const target = (overridePath || inspectPath.value || "").trim();
      if (!target) { emit("toast", "请先输入或点选一个本地论文文件夹"); return; }
      inspectPath.value = target;
      const reqId = ++inspectSeq;
      inspecting.value = true;
      try {
        const res = await apiPost("/api/workflow/inspect-dir", { path: target });
        if (isUnmounted || reqId !== inspectSeq) return;
        inspectResult.value = res;
        const firstFail = (res.stages || []).find((s) => !s.passed);
        activeStageKey.value = firstFail ? firstFail.stage : "gate4";
        emit("toast", res.all_passed ? "恭喜！5 关全部通过，可以准备投稿" : `检查完成：当前最高通过 ${res.highest_passed}`);
      } catch (err) {
        if (isUnmounted || reqId !== inspectSeq) return;
        inspectResult.value = null;
        emit("toast", err?.message || "论文文件夹检查失败");
      } finally {
        if (!isUnmounted && reqId === inspectSeq) inspecting.value = false;
      }
    };

    const copyFixPrompt = async () => {
      const st = activeStage.value;
      if (!st || st.passed || !st.violations?.length) return;
      const lines = st.violations.map((v, i) => `${i + 1}. ${v}`).join("\n");
      const prompt = `我的论文文件夹在「${inspectResult.value?.path || ""}」，目前卡在「${st.label}」，请逐条帮我核对并补齐以下缺口（绝不编造数字或文献）：\n${lines}`;
      const ok = await copyText(prompt);
      emit("toast", ok ? `已复制「${st.label}」修复指令，直接发给 AI 即可逐条闭环` : "复制失败");
    };

    return {
      subtracks, tracksLoaded, selectedCode, targetLang, dueAt, engineReady, activeSpec, activeWritingCard,
      inspectPath, inspecting, inspectResult, activeStageKey, activeStage, creatingPlan, t,
      onSelectSubtrack, copyInitCmd, copyToolCmd, bootstrapPlan, runInspect, copyFixPrompt,
    };
  },
  template: `
    <div class="wf-engine-grid">
      <div class="ms-box">
        <div class="between">
          <strong>把这套路线变成我的研究计划</strong>
          <span v-if="activeSpec" class="pill pill-info">{{ activeSpec.evidence_label }}</span>
        </div>
        <div class="row" style="gap:8px;">
          <input
            :value="workingTitle"
            @input="$emit('update:workingTitle', $event.target.value)"
            type="text"
            class="input"
            style="flex:1;min-width:180px;padding:7px 11px;font-size:13px;"
            placeholder="填入论文暂定题目（自动同步到每步 AI 指令）"
            aria-label="论文暂定题目"
          />
          <input type="date" class="input" style="width:142px;padding:6.5px 9px;font-size:12.5px;" v-model="dueAt" aria-label="目标完成日期" />
        </div>
        <div class="row" style="gap:8px;">
          <select class="select" style="flex:1;min-width:190px;padding:7px 10px;font-size:13px;" :value="selectedCode" @change="onSelectSubtrack($event.target.value)" aria-label="选择细分研究类型">
            <option v-for="s in subtracks" :key="s.code" :value="s.code">{{ s.name }}</option>
          </select>
          <select class="select" style="width:120px;padding:7px 9px;font-size:13px;" v-model="targetLang" aria-label="选择目标投稿语种">
            <option value="en">英文期刊</option>
            <option value="zh">中文期刊</option>
            <option value="de">德文期刊</option>
            <option value="fr">法文期刊</option>
          </select>
        </div>
        <div v-if="activeSpec" class="muted" style="font-size:12.5px;line-height:1.55;">
          参考规范：<strong>{{ activeSpec.guideline }}</strong> · 伦理：{{ activeSpec.ethics_label }} · 写作卡：<strong>{{ activeWritingCard.cardFile }}</strong> · 可免做：{{ activeSpec.na_allowed }}
        </div>
        <div class="row">
          <button type="button" class="btn btn-primary btn-sm" :disabled="creatingPlan || !tracksLoaded" @click="bootstrapPlan">
            {{ creatingPlan ? '正在生成…' : '一键生成 8 步研究计划' }}
          </button>
          <button type="button" class="btn btn-secondary btn-sm" @click="$emit('navigate', 'plans')">去「研究计划」查看</button>
          <button type="button" class="btn btn-ghost btn-sm" @click="copyInitCmd" title="复制用于在本地新建标准论文文件夹的终端命令">复制建文件夹命令</button>
        </div>
        <div class="row" style="gap:6px;flex-wrap:wrap;padding-top:4px;border-top:1px dashed var(--line);">
          <span class="muted" style="font-size:12px;">{{ t('pub_cli_label') }}</span>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:12px;" @click="copyToolCmd('cite')">{{ t('pub_cite') }}</button>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:12px;" @click="copyToolCmd('fig')">{{ t('pub_fig') }}</button>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:12px;" @click="copyToolCmd('sync')">{{ t('pub_sync') }}</button>
          <button type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:12px;" @click="copyToolCmd('docx')">{{ t('pub_docx') }}</button>
        </div>
      </div>

      <div class="ms-box">
        <div class="between">
          <strong>检查本地论文做到哪一关（只看不改文件）</strong>
          <span v-if="inspectResult" class="pill" :class="inspectResult.all_passed ? 'pill-pass' : 'pill-info'">{{ inspectResult.highest_passed }}</span>
        </div>
        <div class="row">
          <input
            v-model="inspectPath"
            type="text"
            class="input"
            style="flex:1;min-width:180px;padding:7px 11px;font-size:13px;"
            placeholder="粘贴本机论文文件夹路径，或点下方已关联目录…"
            aria-label="本地论文文件夹路径"
            @keydown.enter="runInspect()"
          />
          <button type="button" class="btn btn-primary btn-sm" :disabled="inspecting || !engineReady" @click="runInspect()">
            {{ inspecting ? '检查中…' : '开始检查' }}
          </button>
        </div>
        <div v-if="!engineReady" class="muted" style="font-size:12px;">提示：当前环境未检测到通用检查脚本，仍可正常使用全部路线与计划生成。</div>
        <div v-if="mounts.length" class="row" style="gap:6px;">
          <span class="muted" style="font-size:12px;">已关联目录：</span>
          <button v-for="m in mounts" :key="m.id" type="button" class="btn btn-ghost btn-sm" style="padding:3px 9px;font-size:12px;" @click="runInspect(m.path)">
            {{ m.label }}
          </button>
        </div>

        <div v-if="inspectResult" class="stack" style="gap:8px;margin-top:2px;">
          <div class="muted" style="font-size:12.5px;">
            <template v-if="inspectResult.detected?.initialized">
              已识别：<strong>{{ inspectResult.detected.title || '未命名课题' }}</strong> · {{ inspectResult.detected.track_name }} · 指标 {{ inspectResult.detected.metrics_count }} 项 · 引文 {{ inspectResult.detected.citations_count }} 篇
            </template>
            <template v-else>未检测到标准论文配置文件，可先点击左侧「复制建文件夹命令」初始化。</template>
          </div>
          <div class="row" style="gap:6px;">
            <button
              v-for="st in inspectResult.stages"
              :key="st.stage"
              type="button"
              class="wf-gate-tab"
              :class="{ pass: st.passed, fail: !st.passed, active: activeStage?.stage === st.stage }"
              @click="activeStageKey = st.stage"
            >
              {{ st.label.split(' · ')[0] }} {{ st.passed ? '通过' : '缺 ' + st.violation_count + ' 项' }}
            </button>
          </div>
          <div v-if="inspectResult.all_passed" class="wf-inspect-pass">
            5 关全部通过！各项材料、真值对账与合规声明已达标，可以准备人工提交。
          </div>
          <div v-else-if="activeStage && !activeStage.passed" class="wf-inspect-err">
            <div class="between" style="margin-bottom:4px;">
              <strong>{{ activeStage.label }}（共 {{ activeStage.violation_count }} 项待补齐）</strong>
              <button type="button" class="btn btn-secondary btn-sm" style="padding:3px 9px;font-size:12px;" @click="copyFixPrompt">复制本关修复指令</button>
            </div>
            <ul class="wf-detail-list" style="margin-top:4px;max-height:160px;overflow-y:auto;">
              <li v-for="(v, i) in activeStage.violations" :key="i">{{ v }}</li>
            </ul>
          </div>
          <div v-else-if="activeStage && activeStage.passed" class="wf-inspect-pass">
            「{{ activeStage.label }}」已全部达标，可点击右侧关卡继续检查后续阶段。
          </div>
        </div>
      </div>
    </div>
  `,
};
