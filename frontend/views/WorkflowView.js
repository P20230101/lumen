/* Lumen WorkflowView — Clean Human-First 0-to-Publish Roadmap (First-Screen S0-S7 + Progressive Disclosure) */
import {
  UNIVERSAL_TRACKS,
  DAY0_UNIVERSAL_PROMPT,
  UNIVERSAL_GUARDRAILS,
  S05_SOURCING_MATRIX,
  ROLLBACK_LEVELS,
  buildUniversalPhases,
} from "../lib/workflow_roadmap.js?v=1.1.0";
import {
  GROUP_SUBTRACKS,
  GROUP_DEFAULT_SUBTRACK,
  SUBTRACK_WRITING_MAP,
  resolveWritingBase,
} from "../lib/writing_base_map.js?v=1.1.0";
import WorkflowGateInspector from "../components/WorkflowGateInspector.js?v=1.0.0";

const { ref, computed, watch, onUnmounted } = window.Vue;
const ALL_STAGE_CODES = ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7"];
const STORAGE_TRACK_KEY = "lumen_wf_track_v1";
const STORAGE_SUBTRACK_KEY = "lumen_wf_subtrack_v1";
const STORAGE_TITLE_KEY = "lumen_wf_title_v1";

function safeGet(key, fallback) {
  try { return window.localStorage?.getItem(key) || fallback; } catch (_) { return fallback; }
}
function safeSet(key, val) {
  try { window.localStorage?.setItem(key, val); } catch (_) {}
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
  name: "WorkflowView",
  components: { WorkflowGateInspector },
  props: {
    mounts: { type: Array, default: () => [] },
    initialInspectPath: { type: String, default: "" },
  },
  emits: ["changed", "navigate", "toast", "clear-inspect"],
  setup(props, { emit }) {
    const savedTrack = safeGet(STORAGE_TRACK_KEY, "eng");
    const initTrack = UNIVERSAL_TRACKS.some((t) => t.id === savedTrack) ? savedTrack : "eng";
    const track = ref(initTrack);
    const allowedInit = GROUP_SUBTRACKS[initTrack] || ["A1"];
    const savedSub = safeGet(STORAGE_SUBTRACK_KEY, allowedInit[0]);
    const selectedSubtrack = ref(allowedInit.includes(savedSub) ? savedSub : allowedInit[0]);
    const workingTitle = ref(safeGet(STORAGE_TITLE_KEY, ""));
    const expandedIds = ref(new Set(["S0"]));
    const activeDrawer = ref(props.initialInspectPath ? "tools" : "");

    watch(track, (grp) => {
      safeSet(STORAGE_TRACK_KEY, grp);
      const list = GROUP_SUBTRACKS[grp] || ["A1"];
      if (!list.includes(selectedSubtrack.value)) {
        selectedSubtrack.value = GROUP_DEFAULT_SUBTRACK[grp] || list[0];
      }
    });
    watch(selectedSubtrack, (code) => {
      const spec = SUBTRACK_WRITING_MAP[code];
      if (!spec) return;
      safeSet(STORAGE_SUBTRACK_KEY, code);
      if (spec.group !== track.value) track.value = spec.group;
    });
    watch(workingTitle, (v) => safeSet(STORAGE_TITLE_KEY, v));
    watch(() => props.initialInspectPath, (p) => {
      if (p && p.trim()) activeDrawer.value = "tools";
    });
    onUnmounted(() => {
      if (props.initialInspectPath) emit("clear-inspect");
    });

    const activeTrackMeta = computed(() => UNIVERSAL_TRACKS.find((t) => t.id === track.value) || UNIVERSAL_TRACKS[0]);
    const groupSubtrackOptions = computed(() =>
      (GROUP_SUBTRACKS[track.value] || ["A1"]).map((code) => SUBTRACK_WRITING_MAP[code]).filter(Boolean)
    );
    const activeWritingBase = computed(() => resolveWritingBase(track.value, selectedSubtrack.value));
    const phases = computed(() => buildUniversalPhases(track.value, workingTitle.value, selectedSubtrack.value));
    const expandedCount = computed(() => expandedIds.value.size);
    const allExpanded = computed(() => expandedCount.value === ALL_STAGE_CODES.length);

    const isExpanded = (code) => expandedIds.value.has(code);
    const toggleStage = (code) => {
      const next = new Set(expandedIds.value);
      next.has(code) ? next.delete(code) : next.add(code);
      expandedIds.value = next;
    };
    const toggleAll = () => { expandedIds.value = allExpanded.value ? new Set() : new Set(ALL_STAGE_CODES); };
    const toggleDrawer = (name) => {
      activeDrawer.value = activeDrawer.value === name ? "" : name;
      if (activeDrawer.value !== "tools" && props.initialInspectPath) emit("clear-inspect");
    };

    const onCopy = async (text, label) => {
      if (!text) return;
      const ok = await copyText(text);
      emit("toast", ok ? `已复制「${label || "指令"}」，直接发给 AI 即可开始` : "复制失败，请手动选中复制");
    };

    const onRadioKeydown = (ev) => {
      const idx = UNIVERSAL_TRACKS.findIndex((t) => t.id === track.value);
      if (idx < 0) return;
      const nextIdx = (idx + 1) % UNIVERSAL_TRACKS.length;
      const prevIdx = (idx - 1 + UNIVERSAL_TRACKS.length) % UNIVERSAL_TRACKS.length;
      const map = { ArrowRight: nextIdx, ArrowDown: nextIdx, ArrowLeft: prevIdx, ArrowUp: prevIdx, Home: 0, End: UNIVERSAL_TRACKS.length - 1 };
      if (!(ev.key in map)) return;
      ev.preventDefault();
      const nextId = UNIVERSAL_TRACKS[map[ev.key]].id;
      track.value = nextId;
      document.getElementById(`lumen-wf-track-${nextId}`)?.focus();
    };

    return {
      UNIVERSAL_TRACKS, DAY0_UNIVERSAL_PROMPT, UNIVERSAL_GUARDRAILS, S05_SOURCING_MATRIX, ROLLBACK_LEVELS,
      track, selectedSubtrack, workingTitle, activeDrawer, activeTrackMeta, groupSubtrackOptions, activeWritingBase,
      phases, expandedCount, allExpanded,
      isExpanded, toggleStage, toggleAll, toggleDrawer, onCopy, onRadioKeydown,
    };
  },
  template: `
    <div class="stack">
      <div class="card wf-toolbar">
        <div class="between" style="gap:10px;">
          <div class="seg-bar" role="radiogroup" aria-label="选择你的学科方向" style="flex-wrap:wrap;">
            <button
              v-for="t in UNIVERSAL_TRACKS" :key="t.id" :id="'lumen-wf-track-' + t.id" type="button" role="radio"
              class="seg-btn" :class="{ active: track === t.id }" :aria-checked="track === t.id" :tabindex="track === t.id ? 0 : -1"
              @click="track = t.id" @keydown="onRadioKeydown"
            >{{ t.label }}</button>
          </div>
          <div class="row" style="gap:7px;">
            <button type="button" class="btn btn-sm" :class="activeDrawer === 'day0' ? 'btn-primary' : 'btn-secondary'" :aria-expanded="activeDrawer === 'day0'" @click="toggleDrawer('day0')">
              零基础怎么起步
            </button>
            <button type="button" class="btn btn-sm" :class="activeDrawer === 'tools' ? 'btn-primary' : 'btn-secondary'" :aria-expanded="activeDrawer === 'tools'" @click="toggleDrawer('tools')">
              建计划 / 查论文进度
            </button>
            <button type="button" class="btn btn-ghost btn-sm" @click="toggleAll">
              {{ allExpanded ? '收起全部' : '展开全部 (' + expandedCount + '/8)' }}
            </button>
          </div>
        </div>

        <div class="between wf-toolbar-sub">
          <div class="row" style="gap:8px;flex-wrap:wrap;">
            <span class="pill pill-info">{{ activeTrackMeta.label }}</span>
            <select
              v-if="groupSubtrackOptions.length > 1"
              class="select"
              style="padding:3px 9px;font-size:12.5px;height:28px;"
              v-model="selectedSubtrack"
              aria-label="选择当前学科细分赛道"
            >
              <option v-for="sub in groupSubtrackOptions" :key="sub.code" :value="sub.code">{{ sub.code }} · {{ sub.label }}</option>
            </select>
            <span v-else class="pill pill-pass">{{ activeWritingBase.subtrackCode }} · {{ activeWritingBase.subtrackLabel }}</span>
            <span class="muted" style="font-size:13px;">重点关注：{{ activeTrackMeta.hint }}</span>
            <span v-if="workingTitle.trim()" class="pill pill-pass">当前课题：{{ workingTitle.trim() }}</span>
          </div>
          <div class="row" style="gap:6px;">
            <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="activeDrawer === 'sourcing'" @click="toggleDrawer('sourcing')">
              {{ activeDrawer === 'sourcing' ? '收起找源与回滚指南' : '没数据去哪找 / 出错怎么退' }}
            </button>
          </div>
        </div>

        <div v-if="activeDrawer === 'day0'" class="wf-drawer stack" style="gap:10px;">
          <div class="between">
            <strong style="font-size:13.5px;color:var(--ink);">还没定题也不懂学术术语？把下面这段大白话复制发给 AI，先盘家底出 3 套方案再查撞车：</strong>
            <button type="button" class="btn btn-primary btn-sm" @click="onCopy(DAY0_UNIVERSAL_PROMPT, '零基础大白话起步口令')">
              一键复制起步口令
            </button>
          </div>
          <div class="wf-day0-quote">“{{ DAY0_UNIVERSAL_PROMPT }}”</div>
        </div>

        <div v-if="activeDrawer === 'tools'" class="wf-drawer">
          <workflow-gate-inspector
            :group-track="track"
            v-model:selected-subtrack="selectedSubtrack"
            v-model:working-title="workingTitle"
            :mounts="mounts"
            :initial-inspect-path="initialInspectPath"
            @consumed-inspect="$emit('clear-inspect')"
            @select-group="track = $event"
            @changed="$emit('changed')"
            @navigate="$emit('navigate', $event)"
            @toast="$emit('toast', $event)"
          ></workflow-gate-inspector>
        </div>

        <div v-if="activeDrawer === 'sourcing'" class="wf-drawer stack" style="gap:12px;">
          <div>
            <strong style="font-size:13.5px;">没数据 / 没设备去哪找？（立项前先落定主渠道与备选方案）</strong>
            <div class="wf-rail-grid" style="margin-top:8px;">
              <div v-for="item in S05_SOURCING_MATRIX" :key="item.scene" class="wf-rail-card">
                <div style="font-size:13px;font-weight:720;color:var(--ink);">{{ item.scene }}</div>
                <div class="muted" style="font-size:12.5px;margin-top:4px;"><strong>首选：</strong>{{ item.source }}</div>
                <div class="muted" style="font-size:12.5px;margin-top:3px;"><strong>备选：</strong>{{ item.fallback }}</div>
              </div>
            </div>
          </div>
          <div>
            <strong style="font-size:13.5px;">做到一半出错怎么退？（四级止损回滚）</strong>
            <div class="wf-rail-grid" style="margin-top:8px;">
              <div v-for="r in ROLLBACK_LEVELS" :key="r.lvl" class="wf-rail-card">
                <span class="pill" :class="r.cls" style="margin-bottom:6px;">{{ r.lvl }}</span>
                <div class="muted" style="font-size:12.5px;line-height:1.55;">{{ r.desc }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div id="lumen-wf-panel" role="region" :aria-labelledby="'lumen-wf-track-' + track" class="stack">
        <div v-for="ph in phases" :key="ph.key" class="card">
          <div style="margin-bottom:14px;">
            <h3>{{ ph.phase }}</h3>
            <p class="muted" style="margin:4px 0 0;">{{ ph.subtitle }}</p>
          </div>
          <div class="wf-flow-grid">
            <div v-for="c in ph.cards" :key="c.code" class="wf-step-card" :class="{ 'is-expanded': isExpanded(c.code) }">
              <button type="button" class="wf-step-trigger" :aria-expanded="isExpanded(c.code)" :aria-controls="'lumen-wf-detail-' + c.code" @click="toggleStage(c.code)">
                <div class="between" style="width:100%;margin-bottom:6px;gap:8px;">
                  <div class="row" style="gap:7px;flex-wrap:wrap;">
                    <span class="pill pill-info num">{{ c.code }}</span>
                    <span class="pill" :class="c.pillClass">{{ c.role }}</span>
                    <span v-if="c.code === 'S4' && c.writingBase" class="pill pill-pass">{{ c.writingBase.cardFile }}</span>
                  </div>
                  <span class="wf-toggle-hint">{{ isExpanded(c.code) ? '收起' : '看具体步骤' }}</span>
                </div>
                <div style="font-size:14.5px;font-weight:720;color:var(--ink);line-height:1.45;">{{ c.title }}</div>
                <p class="muted" style="margin:5px 0 0;font-size:13px;line-height:1.58;">{{ c.summary }}</p>
              </button>
              <div v-if="isExpanded(c.code)" :id="'lumen-wf-detail-' + c.code" class="wf-step-detail">
                <div class="wf-detail-block">
                  <div class="wf-detail-label">这一步具体怎么做</div>
                  <ol class="wf-detail-list"><li v-for="(s, idx) in c.steps" :key="idx">{{ s }}</li></ol>
                </div>
                <div class="wf-detail-callout"><strong>你要把关：</strong>{{ c.boss }}</div>
                <div class="wf-detail-block">
                  <div class="wf-detail-label" style="color:var(--tone-danger);">最容易踩的坑</div>
                  <ul class="wf-detail-list"><li v-for="(p, idx) in c.pitfalls" :key="idx">{{ p }}</li></ul>
                </div>
                <div v-if="c.code === 'S4' && c.writingBase" class="wf-detail-meta">
                  <div><strong>写作底座挂载：</strong>{{ c.writingBase.corePath }} · {{ c.writingBase.cardPath }} · {{ c.writingBase.journalSlotPattern }}</div>
                  <div><strong>写前骨架速查（{{ c.writingBase.subtrackCode }}）：</strong>{{ c.writingBase.skeletonHint }}</div>
                </div>
                <div class="wf-detail-meta">
                  <div><strong>本步必须拿到：</strong>{{ c.deliverable }}</div>
                  <div><strong>出错怎么退：</strong>{{ c.rollback }}</div>
                </div>
                <div class="between" style="padding-top:4px;gap:8px;flex-wrap:wrap;">
                  <span class="muted" style="font-size:12px;">复制指令发给 AI 即可按本步标准执行</span>
                  <div class="row" style="gap:7px;">
                    <button
                      v-if="c.code === 'S4' && c.skeletonPrompt"
                      type="button"
                      class="btn btn-secondary btn-sm"
                      @click="onCopy(c.skeletonPrompt, c.writingBase.subtrackCode + ' 写前骨架提示词')"
                    >复制本赛道写前骨架提示词</button>
                    <button type="button" class="btn btn-primary btn-sm" @click="onCopy(c.prompt, c.code + ' 阶段指令')">复制本步 AI 指令</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div class="card">
        <div style="margin-bottom:12px;">
          <h3>通用科研五条硬铁律</h3>
          <p class="muted" style="margin:4px 0 0;">跨 6 大学科共同遵守的底线，避免做到一半返工或投稿被直接秒拒</p>
        </div>
        <div class="wf-rail-grid">
          <div v-for="(g, i) in UNIVERSAL_GUARDRAILS" :key="i" class="wf-rail-card">
            <div style="font-size:13.5px;font-weight:720;color:var(--ink);margin-bottom:4px;">{{ g.title }}</div>
            <div class="muted" style="font-size:12.5px;line-height:1.55;">{{ g.desc }}</div>
          </div>
        </div>
      </div>
    </div>
  `,
};
