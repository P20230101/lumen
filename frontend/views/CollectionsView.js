/* CollectionsView — Preprint-Aware Saved Literature Library + Markdown / Safe BibTeX / Citations Registry Export */
import { apiGet, apiPatch } from "../lib/api.js?v=1.0.0";

const { ref, computed, watch, onMounted } = window.Vue;
const PREPRINT_RE = /(?:arxiv|biorxiv|medrxiv|ssrn|researchsquare|psyarxiv|osf\.io|chemrxiv|techrxiv|socarxiv|eartharxiv|preprints\.org|zenodo|10\.48550\/|10\.1101\/|10\.21203\/rs\.|10\.31234\/|10\.31219\/|10\.31235\/|10\.31222\/|10\.36227\/|10\.20944\/|10\.5281\/zenodo)/i;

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

function escapeLatex(s) {
  return String(s || "").replace(/[\\&%_#${}]/g, (ch) => (ch === "\\" ? "\\textbackslash{}" : `\\${ch}`));
}

function makeCiteKey(a, idx, usedKeys) {
  const firstAuthor = String(a.authors || "ref").split(/\s+and\s+|;/i)[0].trim();
  const surname = firstAuthor.includes(",")
    ? firstAuthor.split(",")[0].trim().split(/\s+/).pop()
    : firstAuthor.split(/\s+/).pop();
  const authorSlug = (surname || "ref").toLowerCase().replace(/[^a-z0-9]/g, "") || "ref";
  const yr = (String(a.published_at || "").match(/\b(19|20)\d{2}\b/) || [""])[0] || "nd";
  const word = (String(a.title || "").toLowerCase().match(/[a-z]{4,}/) || ["paper"])[0];
  let base = `${authorSlug}${yr}${word}`;
  let key = base;
  let n = 2;
  while (usedKeys.has(key)) { key = `${base}_${n++}`; }
  usedKeys.add(key);
  return key;
}

export default {
  props: { refreshTick: { type: Number, default: 0 } },
  emits: ["changed", "navigate", "toast"],
  setup(props, { emit }) {
    const items = ref([]);
    const q = ref("");
    const loading = ref(true);
    const exportingJson = ref(false);
    const noteOpenId = ref(null);
    const noteDraft = ref("");

    async function load() {
      loading.value = true;
      try {
        const res = await apiGet("/api/feed/articles?only_saved=true&limit=500");
        items.value = res.items || [];
      } catch (err) {
        emit("toast", err.message || "加载收藏失败");
      } finally {
        loading.value = false;
      }
    }

    function safeHref(u) {
      return typeof u === "string" && /^https?:\/\//i.test(u.trim()) ? u.trim() : "";
    }
    function isPreprint(a) {
      let blob = `${a.doi || ""} ${a.url || ""} ${a.venue || ""} ${a.source || ""}`;
      try { blob = decodeURIComponent(blob); } catch (_) {}
      return PREPRINT_RE.test(blob);
    }

    const filtered = computed(() => {
      const tok = q.value.trim().toLowerCase();
      if (!tok) return items.value;
      return items.value.filter((a) =>
        `${a.title} ${a.authors} ${a.venue} ${a.doi} ${a.topic_name} ${a.note || ""}`.toLowerCase().includes(tok)
      );
    });

    function openNote(a) {
      if (noteOpenId.value === a.id) { noteOpenId.value = null; return; }
      noteOpenId.value = a.id;
      noteDraft.value = a.note || "";
    }

    async function saveNote(a) {
      try {
        await apiPatch(`/api/feed/articles/${a.id}`, { note: noteDraft.value });
        a.note = noteDraft.value.trim();
        noteOpenId.value = null;
        emit("toast", "精读笔记已保存");
      } catch (err) {
        emit("toast", err.message || "保存笔记失败");
      }
    }

    async function unsave(a) {
      try {
        await apiPatch(`/api/feed/articles/${a.id}`, { is_saved: false });
        items.value = items.value.filter((x) => x.id !== a.id);
        emit("changed");
        emit("toast", "已移出文献收藏");
      } catch (err) {
        emit("toast", err.message || "操作失败");
      }
    }

    async function copyMarkdown() {
      const md = filtered.value.map((a, i) =>
        `${i + 1}. **${a.title}**${isPreprint(a) ? " `[预印本]`" : ""} — ${a.authors || "Unknown"} (${a.venue || a.source}, ${a.published_at || "n.d."})${a.doi ? ` · DOI: \`${a.doi}\`` : ""}`
      ).join("\n");
      if (!md) { emit("toast", "当前列表为空"); return; }
      const ok = await copyText(md);
      emit("toast", ok ? `已复制 ${filtered.value.length} 篇文献 Markdown 清单` : "复制失败，请手动选中复制");
    }

    async function copyBibtex() {
      const usedKeys = new Set();
      let preCount = 0;
      const bib = filtered.value.map((a, i) => {
        const pre = isPreprint(a);
        if (pre) preCount += 1;
        const yr = (String(a.published_at || "").match(/\b(19|20)\d{2}\b/) || [""])[0];
        const key = makeCiteKey(a, i, usedKeys);
        const lines = [
          `  title={${escapeLatex(a.title)}}`,
          `  author={${escapeLatex(a.authors || "Unknown")}}`,
        ];
        if (pre) {
          lines.push(`  howpublished={${escapeLatex(a.venue || "Preprint")}}`);
          lines.push("  note={Preprint: verify formal peer-reviewed publication before citing}");
        } else {
          lines.push(`  journal={${escapeLatex(a.venue || a.source || "Unpublished")}}`);
        }
        if (yr) lines.push(`  year={${yr}}`);
        if (a.doi) lines.push(`  doi={${a.doi}}`);
        if (safeHref(a.url)) lines.push(`  url={${safeHref(a.url)}}`);
        return `@${pre ? "misc" : "article"}{${key},\n${lines.join(",\n")}\n}`;
      }).join("\n\n");
      if (!bib) { emit("toast", "当前列表为空"); return; }
      const ok = await copyText(bib);
      emit("toast", ok ? `已复制 ${filtered.value.length} 条 BibTeX（其中 ${preCount} 条预印本已标为 @misc）` : "复制失败");
    }

    async function exportRegistry() {
      exportingJson.value = true;
      try {
        const qs = q.value.trim() ? `?q=${encodeURIComponent(q.value.trim())}` : "";
        const res = await apiGet(`/api/workflow/export-citations${qs}`);
        const blob = new Blob([JSON.stringify(res.registry, null, 2)], { type: "application/json;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url; a.download = "citations_registry.json";
        document.body.appendChild(a); a.click(); document.body.removeChild(a);
        URL.revokeObjectURL(url);
        const s = res.summary || {};
        emit("toast", `已导出 ${s.exported || 0} 条引文核验表（标记 ${s.preprints_flagged || 0} 条预印本，跳过无 DOI/HTTPS 条目 ${s.skipped_without_credential || 0} 条）`);
      } catch (err) {
        emit("toast", err?.message || "导出引文核验表失败");
      } finally {
        exportingJson.value = false;
      }
    }

    function sourceLabel(src) {
      return src === "manual" ? "手动收藏" : src === "openalex" ? "OpenAlex" : src === "arxiv" ? "arXiv" : (src || "文献");
    }

    watch(() => props.refreshTick, load);
    onMounted(load);
    return { items, q, loading, exportingJson, noteOpenId, noteDraft, filtered, safeHref, isPreprint, sourceLabel, openNote, saveNote, unsave, copyMarkdown, copyBibtex, exportRegistry };
  },
  template: `
    <section class="stack">
      <div class="card stack" style="gap:12px;">
        <div class="between">
          <div>
            <h2>文献收藏</h2>
            <div class="muted num">已收藏 {{ filtered.length }} / {{ items.length }} 篇</div>
          </div>
          <div class="row">
            <button type="button" class="btn btn-secondary btn-sm" @click="copyMarkdown">复制 Markdown</button>
            <button type="button" class="btn btn-secondary btn-sm" :disabled="exportingJson" @click="exportRegistry">
              {{ exportingJson ? '导出中…' : '导出论文引文表 (JSON)' }}
            </button>
            <button type="button" class="btn btn-primary btn-sm" @click="copyBibtex">导出 BibTeX</button>
          </div>
        </div>
        <input class="input" v-model="q" placeholder="按题名、作者、期刊、DOI 或精读笔记筛选（导出时仅导出当前筛选结果）…" aria-label="筛选文献收藏" />
        <div v-if="loading" class="empty-box"><span>正在加载文献收藏…</span></div>
        <div v-else-if="!filtered.length" class="empty-box"><span>暂无收藏文献，去「科研动态」点一下「收藏」即可把值得精读的论文存入这里。</span></div>
        <div v-else class="stack" style="gap:10px;">
          <article v-for="a in filtered" :key="a.id" class="feed-card">
            <div class="between">
              <strong style="font-size:15px;line-height:1.45;">{{ a.title }}</strong>
              <div class="row" style="gap:6px;">
                <button type="button" class="btn btn-secondary btn-sm" @click="openNote(a)">{{ a.note ? '精读笔记 ✓' : '记笔记' }}</button>
                <a v-if="safeHref(a.url)" :href="safeHref(a.url)" target="_blank" rel="noopener noreferrer" class="btn btn-secondary btn-sm">原文 ↗</a>
                <button type="button" class="btn btn-ghost btn-sm" @click="unsave(a)">取消收藏</button>
              </div>
            </div>
            <div class="muted">{{ a.venue || sourceLabel(a.source) }} <span v-if="a.published_at" class="num">· {{ a.published_at }}</span> <span v-if="a.authors">· {{ a.authors }}</span></div>
            <div class="row" style="gap:6px;">
              <span v-if="isPreprint(a)" class="pill pill-warn">预印本（请核对正式发表版）</span>
              <span v-if="a.topic_name" class="pill pill-info">{{ a.topic_name }}</span>
              <span v-if="a.doi" class="pill num">DOI: {{ a.doi }}</span>
            </div>
            <div v-if="a.note && noteOpenId !== a.id" class="note-box" style="font-size:13px;"><strong>精读笔记：</strong>{{ a.note }}</div>
            <div v-if="noteOpenId === a.id" class="note-box">
              <textarea class="textarea" v-model="noteDraft" placeholder="记录这篇论文的核心结论、实验方法和启发…"></textarea>
              <div class="row" style="justify-content:flex-end;">
                <button type="button" class="btn btn-ghost btn-sm" @click="noteOpenId = null">取消</button>
                <button type="button" class="btn btn-primary btn-sm" @click="saveNote(a)">保存笔记</button>
              </div>
            </div>
          </article>
        </div>
      </div>
    </section>
  `,
};
