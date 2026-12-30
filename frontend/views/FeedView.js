/* FeedView — Research Topics, Latest Papers, Last-Seen Anchor, Inline Reading Notes & Delete */
import { apiDelete, apiGet, apiPatch, apiPost } from "../lib/api.js?v=1.1.0";
import { t, uiLocale } from "../lib/i18n.js?v=1.1.0";

const { ref, watch } = window.Vue;

export default {
  props: { refreshTick: { type: Number, default: 0 } },
  emits: ["changed", "toast"],
  setup(props, { emit }) {
    const tab = ref("feed");
    const onlyUnread = ref(false);
    const topicFilter = ref("");
    const q = ref("");
    const topics = ref([]);
    const articles = ref([]);
    const unreadCount = ref(0);
    const savedCount = ref(0);
    const lastSeenId = ref(0);
    const refreshing = ref(false);
    const noteOpenId = ref(null);
    const noteDraft = ref("");

    const topicName = ref("");
    const topicKw = ref("");
    const manualTitle = ref("");
    const manualDoi = ref("");

    async function load() {
      try {
        const qs = new URLSearchParams({
          only_unread: tab.value === "feed" && onlyUnread.value ? "true" : "false",
          only_saved: tab.value === "saved" ? "true" : "false",
          topic: topicFilter.value,
          q: q.value.trim(),
        });
        const [tRes, aRes] = await Promise.all([apiGet("/api/feed/topics"), apiGet(`/api/feed/articles?${qs}`)]);
        topics.value = tRes.items || [];
        articles.value = aRes.items || [];
        unreadCount.value = aRes.unread_count || 0;
        savedCount.value = aRes.saved_count || 0;
        lastSeenId.value = aRes.last_seen_id || 0;
      } catch (err) {
        emit("toast", err.message || "加载科研动态失败");
      }
    }

    watch([() => props.refreshTick, tab, onlyUnread, topicFilter], load, { immediate: true });

    async function addTopic() {
      if (!topicName.value.trim() || !topicKw.value.trim()) return;
      try {
        await apiPost("/api/feed/topics", { name: topicName.value.trim(), keywords: topicKw.value.trim() });
        topicName.value = ""; topicKw.value = "";
        await load(); emit("toast", "已添加研究方向订阅");
      } catch (err) {
        emit("toast", err.message || "添加研究方向失败");
      }
    }

    async function removeTopic(id) {
      try {
        await apiDelete(`/api/feed/topics/${id}`);
        await load();
      } catch (err) {
        emit("toast", err.message || "移除研究方向失败");
      }
    }

    async function refreshOnline() {
      if (refreshing.value) return;
      refreshing.value = true;
      emit("toast", "正在按你的研究方向检索最新论文…");
      try {
        const res = await apiPost("/api/feed/refresh", {});
        await load(); emit("changed");
        const errs = Array.isArray(res.errors) ? res.errors.filter(Boolean) : [];
        if (errs.length) {
          emit("toast", uiLocale.value === "en" ? `Added ${res.added} papers (${errs.length} upstream warning: ${errs[0]})` : `新增 ${res.added} 篇（部分源受限：${errs[0]}）`);
        } else {
          emit("toast", uiLocale.value === "en" ? `Refresh complete: +${res.added} deduplicated papers` : `更新完成：新增 ${res.added} 篇去重论文`);
        }
      } catch (err) {
        emit("toast", err.message || "更新失败");
      } finally {
        refreshing.value = false;
      }
    }

    async function addManual() {
      const title = manualTitle.value.trim();
      if (!title) return;
      if (title.length < 2) { emit("toast", "论文标题至少需要 2 个字符"); return; }
      try {
        await apiPost("/api/feed/articles", { title, doi: manualDoi.value.trim(), is_saved: true });
        manualTitle.value = ""; manualDoi.value = "";
        await load(); emit("changed"); emit("toast", "已加入文献收藏");
      } catch (err) {
        emit("toast", err.message || "手动收藏失败");
      }
    }

    async function patchArticle(a, body, msg = "") {
      try {
        await apiPatch(`/api/feed/articles/${a.id}`, body);
        await load(); emit("changed");
        if (msg) emit("toast", msg);
        return true;
      } catch (err) {
        emit("toast", err.message || "更新文献状态失败");
        return false;
      }
    }

    async function deleteArticle(id) {
      if (!window.confirm(t("confirm_del_article"))) return;
      try {
        await apiDelete(`/api/feed/articles/${id}`);
        if (noteOpenId.value === id) noteOpenId.value = null;
        await load(); emit("changed"); emit("toast", "已移除该文献记录");
      } catch (err) {
        emit("toast", err.message || "移除失败");
      }
    }

    function openNote(a) {
      if (noteOpenId.value === a.id) { noteOpenId.value = null; return; }
      noteOpenId.value = a.id;
      noteDraft.value = a.note || "";
    }
    async function saveNote(a) {
      const ok = await patchArticle(a, { note: noteDraft.value }, "精读笔记已保存");
      if (ok) noteOpenId.value = null;
    }

    function sourceLabel(src) {
      return src === "manual" ? "手动收藏" : src === "openalex" ? "OpenAlex" : src === "arxiv" ? "arXiv" : (src || "文献");
    }

    async function markAnchor(id) {
      try {
        await apiPost("/api/feed/anchor", { article_id: id });
        lastSeenId.value = id;
        emit("toast", "已记录「上次看到」位置");
      } catch (err) {
        emit("toast", err.message || "保存定位失败");
      }
    }

    function jumpToAnchor() {
      const el = document.getElementById(`feed-art-${lastSeenId.value}`);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
      else emit("toast", "上次看到的文章不在当前筛选列表中");
    }

    function safeHref(u) {
      return typeof u === "string" && /^https?:\/\//i.test(u.trim()) ? u.trim() : "";
    }

    return {
      tab, onlyUnread, topicFilter, q, topics, articles, unreadCount, savedCount, lastSeenId, refreshing,
      noteOpenId, noteDraft, topicName, topicKw, manualTitle, manualDoi,
      load, addTopic, removeTopic, refreshOnline, addManual, patchArticle, deleteArticle,
      openNote, saveNote, sourceLabel, markAnchor, jumpToAnchor, safeHref,
    };
  },
  template: `
    <section class="stack">
      <div class="card stack">
        <div class="between">
          <div class="seg-bar">
            <button type="button" class="seg-btn" :class="{ active: tab === 'feed' }" @click="tab = 'feed'">科研动态 (未读 {{ unreadCount }})</button>
            <button type="button" class="seg-btn" :class="{ active: tab === 'saved' }" @click="tab = 'saved'">文献收藏 ({{ savedCount }})</button>
          </div>
          <div class="row">
            <button v-if="lastSeenId" type="button" class="btn btn-secondary btn-sm" @click="jumpToAnchor">定位「上次看到」</button>
            <label v-if="tab === 'feed'" class="row" style="font-size:13px;cursor:pointer;">
              <input type="checkbox" v-model="onlyUnread" /> 只看未读
            </label>
            <button type="button" class="btn btn-primary btn-sm" :disabled="refreshing" @click="refreshOnline">{{ refreshing ? '检索中…' : '更新动态' }}</button>
          </div>
        </div>

        <div class="row">
          <input class="input" style="width:200px;" v-model="topicName" placeholder="方向名称（如：AI Agent）" />
          <input class="input" style="flex:1;min-width:180px;" v-model="topicKw" placeholder="英文/中文检索关键词（如：multi-agent workflow）" @keydown.enter="addTopic" />
          <button type="button" class="btn btn-secondary btn-sm" @click="addTopic">+ 订阅方向</button>
        </div>
        <div v-if="topics.length" class="row">
          <button type="button" class="btn btn-sm" :class="!topicFilter ? 'btn-primary' : 'btn-secondary'" @click="topicFilter = ''">全部方向</button>
          <span v-for="t in topics" :key="t.id" class="pill pill-info" style="gap:2px;padding:2px 4px 2px 6px;">
            <button type="button" class="btn btn-ghost btn-sm" style="padding:1px 4px;color:inherit;" :aria-pressed="topicFilter === t.name ? 'true' : 'false'" @click="topicFilter = topicFilter === t.name ? '' : t.name">{{ t.name }}：{{ t.keywords }}</button>
            <button type="button" class="btn btn-ghost btn-sm" style="padding:0 5px;color:inherit;" :aria-label="'移除订阅方向 ' + t.name" @click="removeTopic(t.id)">×</button>
          </span>
        </div>
      </div>

      <div class="card stack">
        <div class="between">
          <div class="row" style="flex:1;">
            <input class="input" style="flex:1;min-width:180px;" v-model="q" placeholder="搜索题名、作者、期刊、DOI 或精读笔记…" @keydown.enter="load" />
            <button type="button" class="btn btn-secondary btn-sm" @click="load">搜索</button>
          </div>
          <div class="row">
            <input class="input" style="width:200px;" v-model="manualTitle" placeholder="手动收藏：输入论文标题…" />
            <input class="input" style="width:150px;" v-model="manualDoi" placeholder="DOI（可选）" @keydown.enter="addManual" />
            <button type="button" class="btn btn-secondary btn-sm" @click="addManual">+ 收藏</button>
          </div>
        </div>

        <div v-if="!articles.length" class="empty-box"><span>暂无动态。添加研究方向关键词后点「更新动态」，或直接在右侧手动收藏论文。</span></div>
        <div v-else class="stack" style="gap:10px;">
          <div v-for="a in articles" :key="a.id" :id="'feed-art-' + a.id" class="feed-card" :class="{ read: a.is_read, anchor: a.id === lastSeenId }">
            <div class="between">
              <strong style="font-size:15px;line-height:1.45;">{{ a.title }}</strong>
              <div class="row">
                <button type="button" class="btn btn-ghost btn-sm" @click="markAnchor(a.id)">{{ a.id === lastSeenId ? '★ 上次看到' : '标为看到这' }}</button>
                <button type="button" class="btn btn-secondary btn-sm" @click="openNote(a)">{{ a.note ? '精读笔记 ✓' : '记笔记' }}</button>
                <button type="button" class="btn btn-secondary btn-sm" @click="patchArticle(a, { is_read: !a.is_read })">{{ a.is_read ? '标未读' : '标已读' }}</button>
                <button type="button" class="btn btn-sm" :class="a.is_saved ? 'btn-primary' : 'btn-secondary'" @click="patchArticle(a, { is_saved: !a.is_saved })">{{ a.is_saved ? '★ 已收藏' : '☆ 收藏' }}</button>
                <a v-if="safeHref(a.url)" :href="safeHref(a.url)" target="_blank" rel="noopener noreferrer" class="btn btn-ghost btn-sm">原文 ↗</a>
                <button type="button" class="btn btn-ghost btn-sm" @click="deleteArticle(a.id)">删除</button>
              </div>
            </div>
            <div class="muted">{{ a.authors || '未知作者' }} · {{ a.venue || sourceLabel(a.source) }} <span v-if="a.published_at" class="num">({{ a.published_at }})</span> <span v-if="a.doi" class="pill num">DOI: {{ a.doi }}</span></div>
            <div v-if="a.abstract" class="muted" style="font-size:13px;line-height:1.55;">{{ a.abstract }}</div>
            <div v-if="a.note && noteOpenId !== a.id" class="note-box" style="font-size:13px;"><strong>精读笔记：</strong>{{ a.note }}</div>
            <div v-if="noteOpenId === a.id" class="note-box">
              <textarea class="textarea" v-model="noteDraft" placeholder="写下核心结论、创新点、可借鉴方法或自己的想法…"></textarea>
              <div class="row" style="justify-content:flex-end;">
                <button type="button" class="btn btn-ghost btn-sm" @click="noteOpenId = null">取消</button>
                <button type="button" class="btn btn-primary btn-sm" @click="saveNote(a)">保存笔记</button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  `,
};
