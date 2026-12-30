/* AppearanceModal — 6 Atmosphere Orbs + Light Morphology + 360° Interactive Light-Source Dial */
import { apiPost } from "../lib/api.js?v=1.1.0";
import { t } from "../lib/i18n.js?v=1.1.0";

const { ref, computed, onMounted, onUnmounted } = window.Vue;

const LIGHT_MODES = [
  { id: "mist", label: "柔雾" },
  { id: "aurora", label: "极光" },
  { id: "skylight", label: "天光" },
];

export default {
  props: {
    prefs: { type: Object, required: true },
    presets: { type: Array, default: () => [] },
  },
  emits: ["close", "saved"],
  setup(props, { emit }) {
    const draft = ref({ ...props.prefs });
    let committed = { ...props.prefs };
    const showTune = ref(true);
    const saving = ref(false);
    const modalEl = ref(null);
    let prevFocus = null;
    let dragging = false;

    const needleCoords = computed(() => {
      const deg = Number(draft.value.light_angle ?? 315);
      const rad = ((deg - 90) * Math.PI) / 180;
      return { x: 46 + Math.cos(rad) * 30, y: 46 + Math.sin(rad) * 30 };
    });

    function preview(patch) {
      draft.value = { ...draft.value, ...patch };
      emit("saved", draft.value);
    }

    const saveErr = ref("");
    async function saveNow(patch = {}) {
      preview(patch);
      saveErr.value = "";
      saving.value = true;
      try {
        const res = await apiPost("/api/prefs", draft.value);
        draft.value = { ...res.prefs };
        committed = { ...res.prefs };
        emit("saved", res.prefs);
        return true;
      } catch (err) {
        saveErr.value = err?.message || "保存外观设置失败，请重试";
        return false;
      } finally {
        saving.value = false;
      }
    }
    async function saveAndClose() {
      if (await saveNow({})) emit("close");
    }

    function pickPreset(p) {
      saveNow({
        atmosphere: p.id, atmosphere_enabled: true, light_mode: p.light_mode,
        atm_hue: p.atm_hue, atm_span: p.atm_span, atm_sat: p.atm_sat,
        atm_alpha: p.atm_alpha, light_angle: p.light_angle,
      });
    }

    function randomize() {
      const modes = ["mist", "aurora", "skylight"];
      preview({
        atmosphere: "custom", atmosphere_enabled: true,
        light_mode: modes[Math.floor(Math.random() * modes.length)],
        atm_hue: Math.floor(Math.random() * 360),
        atm_span: 18 + Math.floor(Math.random() * 34),
        atm_sat: 42 + Math.floor(Math.random() * 36),
        atm_alpha: 38 + Math.floor(Math.random() * 32),
        light_angle: Math.floor(Math.random() * 360),
      });
    }

    function resetPreset() {
      const cur = (props.presets || []).find((x) => x.id === draft.value.atmosphere) || (props.presets || [])[0];
      if (cur) pickPreset(cur);
    }

    function updateDialFromEvent(ev) {
      const svg = ev.currentTarget.closest("svg") || ev.currentTarget;
      const rect = svg.getBoundingClientRect();
      const dx = ev.clientX - (rect.left + rect.width / 2);
      const dy = ev.clientY - (rect.top + rect.height / 2);
      const deg = (Math.round((Math.atan2(dy, dx) * 180) / Math.PI) + 90 + 360) % 360;
      preview({ light_angle: deg, atmosphere: "custom", atmosphere_enabled: true });
    }
    function onDialDown(ev) {
      dragging = true;
      ev.currentTarget.setPointerCapture?.(ev.pointerId);
      updateDialFromEvent(ev);
    }
    function onDialMove(ev) { if (dragging) updateDialFromEvent(ev); }
    function onDialUp() { dragging = false; }

    function onDialKey(ev) {
      const cur = Number(draft.value.light_angle ?? 315);
      if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") { ev.preventDefault(); preview({ light_angle: (cur + 345) % 360, atmosphere: "custom", atmosphere_enabled: true }); }
      else if (ev.key === "ArrowRight" || ev.key === "ArrowUp") { ev.preventDefault(); preview({ light_angle: (cur + 15) % 360, atmosphere: "custom", atmosphere_enabled: true }); }
    }
    function cancelAndClose() {
      emit("saved", committed);
      emit("close");
    }

    onMounted(() => { prevFocus = document.activeElement; modalEl.value?.focus(); });
    onUnmounted(() => { emit("saved", committed); prevFocus?.focus?.(); });

    return {
      t, LIGHT_MODES, draft, showTune, saving, saveErr, modalEl, needleCoords,
      preview, saveNow, saveAndClose, cancelAndClose, pickPreset, randomize, resetPreset, onDialDown, onDialMove, onDialUp, onDialKey,
    };
  },
  template: `
    <div class="modal-backdrop" @click.self="cancelAndClose">
      <div ref="modalEl" class="modal-card stack" style="gap:10px;padding:15px 18px;" tabindex="-1" role="dialog" aria-modal="true" aria-label="外观与自定义氛围配色">
        <div class="between">
          <h2>{{ t('app_title') }}</h2>
          <button type="button" class="btn btn-secondary btn-sm" :disabled="saving" @click="saveAndClose">{{ t('done_btn') }}</button>
        </div>
        <div v-if="saveErr" class="pill pill-danger" role="alert">{{ saveErr }}</div>

        <div class="between">
          <span class="muted">{{ t('app_palette') }}</span>
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: !draft.atmosphere_enabled }" @click="saveNow({ atmosphere_enabled: false })">{{ t('app_solid') }}</button>
            <button type="button" class="seg-btn" :class="{ active: draft.atmosphere_enabled }" @click="saveNow({ atmosphere_enabled: true })">{{ t('app_atm') }}</button>
          </div>
        </div>

        <div class="between">
          <span class="muted">{{ t('app_mode') }}</span>
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: draft.theme_mode === 'light' }" @click="saveNow({ theme_mode: 'light' })">{{ t('app_light') }}</button>
            <button type="button" class="seg-btn" :class="{ active: draft.theme_mode === 'dark' }" @click="saveNow({ theme_mode: 'dark' })">{{ t('app_dark') }}</button>
            <button type="button" class="seg-btn" :class="{ active: draft.theme_mode === 'system' }" @click="saveNow({ theme_mode: 'system' })">{{ t('app_system') }}</button>
          </div>
        </div>

        <div class="stack" style="gap:8px;">
          <div class="between">
            <span class="muted">{{ t('app_presets') }}</span>
            <button type="button" class="btn btn-ghost btn-sm" :aria-expanded="showTune ? 'true' : 'false'" @click="showTune = !showTune">{{ showTune ? t('app_hide_tune') : t('app_show_tune') }}</button>
          </div>
          <div class="atm-dots">
            <button v-for="p in presets" :key="p.id" type="button" class="atm-orb" :class="{ active: draft.atmosphere_enabled && draft.atmosphere === p.id }" @click="pickPreset(p)">
              <span class="atm-orb-circle" :style="{ background: p.dot_grad || p.accent }"></span>
              <span>{{ p.label }}</span>
            </button>
          </div>
        </div>

        <div v-if="showTune" class="tune-panel">
          <div class="between">
            <div class="seg-bar">
              <button v-for="m in LIGHT_MODES" :key="m.id" type="button" class="seg-btn" :class="{ active: draft.light_mode === m.id }" @click="preview({ light_mode: m.id, atmosphere_enabled: true })">{{ m.label }}</button>
            </div>
            <div class="row" style="gap:6px;">
              <button type="button" class="btn btn-ghost btn-sm" @click="randomize">随机灵感</button>
              <button type="button" class="btn btn-ghost btn-sm" @click="resetPreset">重置</button>
              <button type="button" class="btn btn-primary btn-sm" :disabled="saving" @click="saveNow({})">保存修改</button>
            </div>
          </div>

          <div class="tune-grid">
            <div class="stack" style="gap:10px;">
              <label class="slider-row">
                <div class="between"><span>主色相</span><span class="num muted">{{ draft.atm_hue }}°</span></div>
                <input class="hue-slider" type="range" min="0" max="360" :value="draft.atm_hue" @input="preview({ atm_hue: Number($event.target.value), atmosphere: 'custom', atmosphere_enabled: true })" />
              </label>
              <div class="two-col" style="gap:10px;">
                <label class="slider-row">
                  <div class="between"><span>色彩跨度</span><span class="num muted">{{ draft.atm_span }}%</span></div>
                  <input type="range" min="8" max="70" :value="draft.atm_span" @input="preview({ atm_span: Number($event.target.value), atmosphere: 'custom', atmosphere_enabled: true })" />
                </label>
                <label class="slider-row">
                  <div class="between"><span>显色浓度</span><span class="num muted">{{ draft.atm_sat }}%</span></div>
                  <input type="range" min="15" max="95" :value="draft.atm_sat" @input="preview({ atm_sat: Number($event.target.value), atmosphere: 'custom', atmosphere_enabled: true })" />
                </label>
              </div>
              <label class="slider-row">
                <div class="between"><span>光影通透度</span><span class="num muted">{{ draft.atm_alpha }}%</span></div>
                <input type="range" min="15" max="90" :value="draft.atm_alpha" @input="preview({ atm_alpha: Number($event.target.value), atmosphere: 'custom', atmosphere_enabled: true })" />
              </label>
            </div>

            <div class="dial-box">
              <div class="between" style="width:100%;font-size:12px;"><span>光源方位</span><span class="num muted">{{ draft.light_angle }}°</span></div>
              <svg class="dial-svg" tabindex="0" viewBox="0 0 92 92" role="slider" aria-label="拖动或按方向键调整光源方位角" :aria-valuenow="draft.light_angle" aria-valuemin="0" aria-valuemax="360" @keydown="onDialKey" @pointerdown="onDialDown" @pointermove="onDialMove" @pointerup="onDialUp" @pointercancel="onDialUp">
                <circle cx="46" cy="46" r="39" fill="var(--bg-card)" stroke="var(--border-strong)" stroke-width="1.5" />
                <circle cx="46" cy="46" r="24" fill="none" stroke="var(--border)" stroke-dasharray="3 3" />
                <line x1="46" y1="46" :x2="needleCoords.x" :y2="needleCoords.y" stroke="var(--accent)" stroke-width="2.4" stroke-linecap="round" />
                <circle cx="46" cy="46" r="3.5" fill="var(--accent)" />
                <circle :cx="needleCoords.x" :cy="needleCoords.y" r="5.5" fill="var(--accent)" stroke="#fff" stroke-width="2" />
              </svg>
              <span class="muted" style="font-size:11px;">拖动圆盘调光向</span>
            </div>
          </div>
        </div>

        <div class="between">
          <span class="muted">待办小窗效果</span>
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: draft.mini_effect !== 'blur' }" @click="saveNow({ mini_effect: 'glass' })">玻璃</button>
            <button type="button" class="seg-btn" :class="{ active: draft.mini_effect === 'blur' }" @click="saveNow({ mini_effect: 'blur' })">模糊</button>
          </div>
        </div>
      </div>
    </div>
  `,
};
