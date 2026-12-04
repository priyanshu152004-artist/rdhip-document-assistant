import * as pdfjsLib from "/static/pdfjs/pdf.min.mjs";
pdfjsLib.GlobalWorkerOptions.workerSrc = "/static/pdfjs/pdf.worker.min.mjs";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const state = { token: null, user: null, conv: null, busy: false, pdfCache: new Map(), viewer: null, docsTimer: null };

function loadToken() { try { return sessionStorage.getItem("rag_token"); } catch { return null; } }
function saveToken(t) { try { t ? sessionStorage.setItem("rag_token", t) : sessionStorage.removeItem("rag_token"); } catch {} }

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (state.token) headers.Authorization = `Bearer ${state.token}`;
  if (opts.json !== undefined) { headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(opts.json); }
  const res = await fetch(path, { ...opts, headers });
  if (res.status === 401 && path !== "/api/login") { logout(); throw new Error("Your session has ended. Please log in again."); }
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try { msg = (await res.json()).error || msg; } catch {}
    throw new Error(msg);
  }
  return res;
}

/* ------------------------------------------------------------------ login */
async function showLogin() {
  $("#app-view").classList.add("hidden");
  $("#login-view").classList.remove("hidden");
  try {
    const users = await (await fetch("/api/demo-users")).json();
    $("#demo-users").innerHTML = users.length ? `<div class="muted small">Demo users (dev mode)</div>` +
      users.map((u) => `<button type="button" data-u="${esc(u.username)}" data-p="${esc(u.password)}"><b>${esc(u.username)}</b><span class="muted">${esc(u.role)}</span></button>`).join("") : "";
    $$("#demo-users button").forEach((b) => b.onclick = () => { $("#login-form").username.value = b.dataset.u; $("#login-form").password.value = b.dataset.p; $("#login-form").requestSubmit(); });
  } catch {}
}

$("#login-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  $("#login-error").textContent = "";
  const f = e.target;
  try {
    const data = await (await api("/api/login", { method: "POST", json: { username: f.username.value, password: f.password.value } })).json();
    state.token = data.token; saveToken(data.token);
    await startApp();
  } catch (err) { $("#login-error").textContent = err.message; }
});

function logout() {
  state.token = null; state.user = null; state.conv = null; saveToken(null);
  state.pdfCache.clear();
  clearInterval(state.docsTimer);
  $("#messages").querySelectorAll(".msg").forEach((m) => m.remove());
  $("#empty-state").classList.remove("hidden");
  closeViewer();
  showLogin();
}
$("#logout").onclick = logout;

async function startApp() {
  const me = await (await api("/api/me")).json();
  state.user = me.user;
  $("#login-view").classList.add("hidden");
  $("#app-view").classList.remove("hidden");
  const u = me.user;
  $("#user-badge").textContent = u.display_name;
  $("#user-badge").title = `${u.username} · ${u.role}${u.packages.length ? " · packages " + u.packages.join(", ") : " · all packages"}`;
  $("#model-badge").textContent = me.llm ? `Model: ${me.llm}` : "No LLM key: extractive answers";
  $("#model-badge").title = `Embeddings: ${me.embedder}`;
  $("#as-on").max = me.today;
  $$(".admin-only").forEach((el) => el.classList.toggle("hidden", u.role !== "admin"));
  switchTab("chat");
  loadConversations();
}

/* ------------------------------------------------------------------- tabs */
function switchTab(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".tabpane").forEach((p) => p.classList.toggle("hidden", p.id !== `tab-${name}`));
  clearInterval(state.docsTimer);
  if (name === "docs") loadDocs();
  if (name === "admin") loadAdmin();
}
$$(".tab").forEach((t) => t.onclick = () => switchTab(t.dataset.tab));

/* ----------------------------------------------------------- conversations */
async function loadConversations() {
  const list = await (await api("/api/conversations")).json();
  $("#conv-list").innerHTML = list.length ? list.map((c) => `<li class="${c.id === state.conv ? "active" : ""}">
      <button class="conv-open" data-id="${c.id}" title="${esc(c.title)}">${esc(c.title || "Chat " + c.id)}</button>
      <button class="conv-del" data-id="${c.id}" title="Delete this chat" aria-label="Delete chat: ${esc(c.title)}">🗑</button>
    </li>`).join("") : `<li class="conv-empty muted small">No chats yet.</li>`;
  $$("#conv-list .conv-open").forEach((b) => b.onclick = () => openConversation(+b.dataset.id));
  $$("#conv-list .conv-del").forEach((b) => b.onclick = (e) => { e.stopPropagation(); confirmDelete(b.closest("li"), +b.dataset.id); });
}

// Two-step delete inside the list item (no browser pop-up): 🗑 → "Delete? Yes / No"
function confirmDelete(li, id) {
  const title = $(".conv-open", li).textContent;
  li.classList.add("confirming");
  li.innerHTML = `<span class="conv-ask" title="${esc(title)}">Delete this chat?</span>
    <button class="conv-yes" aria-label="Yes, delete">Delete</button><button class="conv-no" aria-label="Cancel">Cancel</button>`;
  $(".conv-no", li).onclick = () => loadConversations();
  $(".conv-yes", li).onclick = async () => {
    try {
      await api(`/api/conversations/${id}`, { method: "DELETE" });
      if (state.conv === id) {
        state.conv = null;
        $("#messages").querySelectorAll(".msg").forEach((m) => m.remove());
        $("#empty-state").classList.remove("hidden");
        closeViewer();
      }
    } catch (err) { alertBox(err.message); }
    loadConversations();
  };
  $(".conv-yes", li).focus();
}

function alertBox(msg) {
  const el = document.createElement("div");
  el.className = "msg bot"; el.innerHTML = `<div class="block warn">${esc(msg)}</div>`;
  $("#messages").appendChild(el); scrollDown();
}

async function openConversation(id) {
  state.conv = id;
  const msgs = await (await api(`/api/conversations/${id}/messages`)).json();
  $("#messages").querySelectorAll(".msg").forEach((m) => m.remove());
  $("#empty-state").classList.toggle("hidden", msgs.length > 0);
  for (const m of msgs) {
    if (m.role === "user") addUserMsg(m.content, m.as_on);
    else { const el = addBotShell(); renderFinal(el, { ...m.payload, message_id: m.id }, { rating: m.rating, comment: m.comment }); }
  }
  loadConversations();
  scrollDown();
}

$("#new-chat").onclick = () => {
  state.conv = null;
  $("#messages").querySelectorAll(".msg").forEach((m) => m.remove());
  $("#empty-state").classList.remove("hidden");
  loadConversations();
  $("#question").focus();
};

/* ------------------------------------------------------------------- chat */
$$(".example").forEach((b) => b.onclick = () => { $("#question").value = b.textContent; $("#composer").requestSubmit(); });
$("#clear-ason").onclick = () => { $("#as-on").value = ""; };
$("#question").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); $("#composer").requestSubmit(); }
});

function scrollDown() { const m = $("#messages"); m.scrollTop = m.scrollHeight; }

function addUserMsg(text, asOn) {
  $("#empty-state").classList.add("hidden");
  const el = document.createElement("div");
  el.className = "msg user";
  el.innerHTML = esc(text) + (asOn ? `<span class="ason-tag">as on ${esc(asOn)}</span>` : "");
  $("#messages").appendChild(el);
  scrollDown();
}

function addBotShell() {
  const el = document.createElement("div");
  el.className = "msg bot";
  el.innerHTML = `<div class="status-line"><span class="dot"></span><span class="st">Searching the documents…</span></div><div class="streaming"></div>`;
  $("#messages").appendChild(el);
  return el;
}

$("#composer").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (state.busy) return;
  const q = $("#question").value.trim();
  if (!q) return;
  const asOn = $("#as-on").value || null;
  state.busy = true; $("#send").disabled = true;
  $("#question").value = "";
  addUserMsg(q, asOn);
  const el = addBotShell();
  scrollDown();
  try {
    const res = await api("/api/chat", { method: "POST", json: { message: q, conversation_id: state.conv, as_on: asOn } });
    const reader = res.body.getReader();
    const dec = new TextDecoder();
    let buf = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += dec.decode(value, { stream: true });
      let i;
      while ((i = buf.indexOf("\n\n")) >= 0) {
        const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
        const line = chunk.split("\n").find((l) => l.startsWith("data:"));
        if (line) handleEvent(el, JSON.parse(line.slice(5)));
      }
    }
  } catch (err) {
    el.innerHTML = `<div class="block warn">${esc(err.message)}</div>`;
  } finally {
    state.busy = false; $("#send").disabled = false;
    loadConversations();
  }
});

function handleEvent(el, ev) {
  if (ev.type === "start") { state.conv = ev.conversation_id; }
  else if (ev.type === "status") {
    $(".st", el).textContent = ev.stage === "searching"
      ? (ev.standalone_query ? `Searching for: “${ev.standalone_query}”` : "Searching…")
      : `Found ${ev.passages} passages. Writing the answer…`;
  } else if (ev.type === "token") { $(".streaming", el).textContent += ev.text; scrollDown(); }
  else if (ev.type === "reset") { $(".streaming", el).textContent = ""; }
  else if (ev.type === "final") { renderFinal(el, ev.payload); scrollDown(); }
  else if (ev.type === "error") { el.innerHTML = `<div class="block warn">${esc(ev.error)}</div>`; }
}

function citeChip(label, card) {
  if (!card) return "";
  const pg = card.page_end && card.page_end !== card.page ? `pp. ${card.page}–${card.page_end}` : `p. ${card.page}`;
  const short = card.code + (card.version > 1 ? ` v${card.version}` : "");
  return `<button class="cite ${card.doc_type === "circular" ? "circ" : ""}" data-chunk="${card.chunk_id}" data-doc="${card.doc_id}" data-page="${card.page}" data-title="${esc(card.doc_title)}" title="${esc(card.doc_title)}, ${pg}">${esc(short)} · ${pg}</button>`;
}

function renderAnswerText(text, cites) {
  const paras = esc(text).split(/\n{2,}|\n/).filter((p) => p.trim());
  return paras.map((p) => {
    let html = p.replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/^[-•]\s+/, "• ");
    html = html.replace(/\[(S\d+)\]/g, (_, l) => citeChip(l, cites[l]));
    return `<p>${html}</p>`;
  }).join("");
}

function renderFinal(el, p, fb = {}) {
  const cites = p.citations || {};
  let html = "";
  if (p.type === "chat") {
    html += `<div class="answer"><p>${esc(p.answer)}</p></div>`;
    if ((p.examples || []).length) {
      html += `<div class="examples left">${p.examples.map((q) => `<button class="example" data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>`;
    }
  } else if (p.type === "not_found") {
    html += `<div class="block notfound"><h4>Not found in the documents</h4>
      <div>I could not find an answer to this in the documents you are allowed to see${p.as_on ? ` (as on ${esc(p.as_on)})` : ""}. The closest passages are below.</div>
      <div class="closest">${(p.closest || []).map((c) => `<div class="passage">${citeChip(c.label, c)} ${esc(c.text.slice(0, 260))}${c.text.length > 260 ? "…" : ""}</div>`).join("") || '<div class="muted">No related passages.</div>'}</div></div>`;
  } else {
    html += `<div class="answer">${renderAnswerText(p.answer, cites)}</div>`;
    for (const a of p.amendments || []) {
      html += `<div class="block amend"><h4>Latest rule applied · clause ${esc(a.clause)} amended</h4>
        <div>${esc(a.target_title)}, clause ${esc(a.clause)} ${citeChip(a.clause_label, cites[a.clause_label])} was amended by ${esc(a.circular_code)} ${citeChip(a.circular_label, cites[a.circular_label])} with effect from <b>${esc(a.effective_date)}</b>.</div>
        ${a.old_text ? `<div class="change"><div class="old">${esc(a.old_text)}</div><div>→</div><div class="new">${esc(a.new_text)}</div></div>` : ""}</div>`;
    }
    for (const v of p.verbatim || []) {
      html += `<div class="block verbatim"><h4>Clause ${esc(v.clause)} · word for word</h4><div class="small muted">${esc(v.doc_title)} ${citeChip(v.label, cites[v.label])}</div><blockquote>${esc(v.text)}</blockquote></div>`;
    }
    for (const t of p.table_rows || []) {
      const colIdx = t.header.indexOf(t.column);
      html += `<div class="block table"><h4>Table row used</h4><div class="small muted">${esc(t.caption || "Table")} ${citeChip(t.label, cites[t.label])}</div>
        <div class="table-wrap"><table class="grid"><tr>${t.header.map((h, i) => `<th class="${i === colIdx ? "hl" : ""}">${esc(h)}</th>`).join("")}</tr>
        ${t.rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i === colIdx ? "hl" : ""}">${esc(c)}</td>`).join("")}</tr>`).join("")}</table></div></div>`;
    }
    for (const c of p.conflicts || []) {
      html += `<div class="block conflict"><h4>Documents disagree · not choosing between them</h4>
        <div class="conflict-grid">
          <div><b>${esc(c.a.value)}</b> ${esc(c.topic)}<div class="small muted">${esc(c.a.doc_title)} · dated ${esc(c.a.date)}</div>${citeChip(c.a.label, cites[c.a.label])}</div>
          <div><b>${esc(c.b.value)}</b> ${esc(c.topic)}<div class="small muted">${esc(c.b.doc_title)} · dated ${esc(c.b.date)}</div>${citeChip(c.b.label, cites[c.b.label])}</div>
        </div><div class="small" style="margin-top:6px">Both documents have the same rank and neither amends the other.</div></div>`;
    }
    if ((p.dropped_sentences || []).length) {
      html += `<div class="block warn">${p.dropped_sentences.length} sentence(s) from the model were removed because their figures do not appear in the passages they cite.</div>`;
    }
    if ((p.uncited_sentences || []).length) {
      html += `<div class="block warn">⚠ ${p.uncited_sentences.length} sentence(s) above have no citation and are not supported by a retrieved passage.</div>`;
    }
  }
  if (p.note) html += `<div class="block warn">${esc(p.note)}</div>`;
  const used = Object.values(cites);
  html += `<div class="msg-foot">
    ${p.as_on ? `<span>As on ${esc(p.as_on)}</span>` : ""}
    ${p.model ? `<span>${esc(p.model)}</span>` : ""}
    ${p.latency_ms != null ? `<span>${(p.latency_ms / 1000).toFixed(1)} s</span>` : ""}
    ${used.length ? `<details class="sources"><summary>${used.length} source(s)</summary><ol>${used.map((c) => `<li>${citeChip(c.label, c)} ${esc(c.doc_title)}${c.clause ? ", clause " + esc(c.clause) : ""}</li>`).join("")}</ol></details>` : ""}
    ${p.message_id ? `<span class="fb"><span>Helpful?</span><button data-r="1" class="${fb.rating === 1 ? "on" : ""}" aria-label="Thumbs up">👍</button><button data-r="-1" class="${fb.rating === -1 ? "on" : ""}" aria-label="Thumbs down">👎</button></span>` : ""}
  </div>`;
  el.innerHTML = html;
  $$(".cite", el).forEach((b) => b.onclick = () => openCitation(b.dataset));
  $$(".example[data-q]", el).forEach((b) => b.onclick = () => { $("#question").value = b.dataset.q; $("#composer").requestSubmit(); });
  $$(".fb button", el).forEach((b) => b.onclick = () => askFeedback(el, p.message_id, +b.dataset.r, fb.comment));
}

function askFeedback(el, mid, rating, prev) {
  $$(".fb button", el).forEach((b) => b.classList.toggle("on", +b.dataset.r === rating));
  const post = (comment) => api(`/api/messages/${mid}/feedback`, { method: "POST", json: { rating, comment } });
  post(prev || "").catch(() => {});                       // save the rating at once
  $(".fb-comment", el)?.remove();
  const box = document.createElement("form");
  box.className = "fb-comment";
  box.innerHTML = `<input placeholder="Add a comment (optional)" maxlength="1000"><button class="primary">Save comment</button>`;
  $("input", box).value = prev || "";
  box.onsubmit = async (e) => {
    e.preventDefault();
    try { await post($("input", box).value); box.innerHTML = `<span class="small">Thanks, feedback saved.</span>`; }
    catch (err) { box.innerHTML = `<span class="small error">${esc(err.message)}</span>`; }
  };
  $(".msg-foot", el).appendChild(box);
  $("input", box).focus();
}

/* ----------------------------------------------------------------- viewer */
async function getPdf(docId) {
  if (!state.pdfCache.has(docId)) {
    const task = pdfjsLib.getDocument({ url: `/api/documents/${docId}/file`, httpHeaders: { Authorization: `Bearer ${state.token}` } });
    state.pdfCache.set(docId, task.promise);
  }
  return state.pdfCache.get(docId);
}

async function openCitation(d) {
  let boxes = [], page = +d.page;
  try {
    const c = await (await api(`/api/chunks/${d.chunk}`)).json();
    boxes = c.boxes; page = c.page;
  } catch { /* superseded version: open the page without highlight */ }
  state.viewer = { docId: +d.doc, page, boxes, title: d.title };
  $("#viewer").classList.remove("hidden");
  $("#viewer-title").textContent = d.title;
  await renderPage();
}

async function renderPage() {
  const v = state.viewer;
  const wrap = $("#page-wrap");
  wrap.innerHTML = `<div class="muted" style="padding:30px">Loading page…</div>`;
  try {
    const pdf = await getPdf(v.docId);
    v.pages = pdf.numPages;
    v.page = Math.min(Math.max(1, v.page), pdf.numPages);
    const page = await pdf.getPage(v.page);
    const avail = $("#viewer-body").clientWidth - 28;
    const base = page.getViewport({ scale: 1 });
    const scale = Math.max(0.5, avail / base.width);
    const vp = page.getViewport({ scale });
    const ratio = window.devicePixelRatio || 1;
    const canvas = document.createElement("canvas");
    canvas.width = vp.width * ratio; canvas.height = vp.height * ratio;
    canvas.style.width = `${vp.width}px`; canvas.style.height = `${vp.height}px`;
    wrap.innerHTML = ""; wrap.style.width = `${vp.width}px`;
    wrap.appendChild(canvas);
    await page.render({ canvas, canvasContext: canvas.getContext("2d"), viewport: vp, transform: ratio !== 1 ? [ratio, 0, 0, ratio, 0, 0] : null }).promise;
    let first = null;
    for (const [pg, x0, top, x1, bottom] of v.boxes) {
      if (pg !== v.page) continue;
      const b = document.createElement("div");
      b.className = "hl-box";
      Object.assign(b.style, { left: `${(x0 - 2) * scale}px`, top: `${(top - 2) * scale}px`, width: `${(x1 - x0 + 4) * scale}px`, height: `${(bottom - top + 4) * scale}px` });
      wrap.appendChild(b);
      first = first || b;
    }
    $("#viewer-page").textContent = `Page ${v.page} of ${v.pages}`;
    if (first) first.scrollIntoView({ block: "center", behavior: "smooth" });
  } catch (err) {
    wrap.innerHTML = `<div class="error" style="padding:20px">Could not open the document: ${esc(err.message)}</div>`;
  }
}
function closeViewer() { $("#viewer").classList.add("hidden"); state.viewer = null; }
$("#viewer-close").onclick = closeViewer;
$("#pg-prev").onclick = () => { if (state.viewer && state.viewer.page > 1) { state.viewer.page--; renderPage(); } };
$("#pg-next").onclick = () => { if (state.viewer && state.viewer.page < (state.viewer.pages || 1)) { state.viewer.page++; renderPage(); } };
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && state.viewer) closeViewer(); });

/* -------------------------------------------------------------- documents */
const TYPE_LABEL = { contract: "Contract", specification: "Specification", quality_manual: "Quality manual", circular: "Circular", minutes: "Minutes", letter: "Letter", plan: "Plan", register: "Register", other: "Other" };

async function loadDocs() {
  const docs = await (await api("/api/documents")).json();
  const admin = state.user.role === "admin";
  const busy = docs.some((d) => d.status === "queued" || d.status === "processing");
  $("#docs-summary").textContent = `${docs.filter((d) => d.status === "ready").length} ready${busy ? " · indexing…" : ""}`;
  $("#docs-table").innerHTML = `<tr><th>Code</th><th>Title</th><th>Type</th><th>Package</th><th>Issued</th><th>Effective</th><th>Amends</th><th>Status</th><th>Pages</th>${admin ? "<th></th>" : ""}</tr>` +
    docs.map((d) => `<tr>
      <td><b>${esc(d.code)}</b>${d.version > 1 ? ` <span class="badge">v${d.version}</span>` : ""}</td>
      <td>${esc(d.title)}</td><td>${TYPE_LABEL[d.doc_type] || esc(d.doc_type)}</td><td>${esc(d.package)}</td>
      <td>${esc(d.issue_date)}</td><td>${esc(d.effective_date)}</td>
      <td>${d.amends_code ? `${esc(d.amends_code)} cl. ${esc(d.amends_clause)}` : ""}</td>
      <td><span class="status ${d.status}">${d.status}</span>${d.status_reason ? `<div class="small muted">${esc(d.status_reason)}</div>` : ""}</td>
      <td>${d.page_count ?? ""}${d.ocr_pages ? ` <span class="small muted">(${d.ocr_pages} OCR)</span>` : ""}</td>
      ${admin ? `<td>${d.status !== "superseded" ? `<button class="ghost small" data-reindex="${d.id}">Re-index</button>` : ""}</td>` : ""}
    </tr>`).join("");
  $$("[data-reindex]").forEach((b) => b.onclick = async () => { await api(`/api/documents/${b.dataset.reindex}/reindex`, { method: "POST" }); loadDocs(); });
  clearInterval(state.docsTimer);
  if (busy) state.docsTimer = setInterval(loadDocs, 2500);
}

const docType = $("#doc-type");
const syncCirc = () => $$(".circ-only").forEach((el) => el.classList.toggle("hidden", docType.value !== "circular"));
docType.onchange = syncCirc; syncCirc();

$("#upload-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const msg = $("#upload-msg");
  msg.textContent = "Uploading…"; msg.className = "small";
  try {
    const fd = new FormData(e.target);
    const r = await (await api("/api/documents", { method: "POST", body: fd })).json();
    msg.textContent = `Queued for indexing (id ${r.id}).`;
    e.target.reset(); syncCirc();
    state.pdfCache.clear();
    loadDocs();
  } catch (err) { msg.textContent = err.message; msg.className = "small error"; }
});

/* ------------------------------------------------------------------ admin */
async function loadAdmin() {
  const [fb, m, users] = await Promise.all([
    api("/api/admin/feedback").then((r) => r.json()),
    api("/api/admin/metrics").then((r) => r.json()),
    api("/api/admin/users").then((r) => r.json()),
  ]);
  const s = m.summary;
  $("#stats").innerHTML = [
    ["Answers", s.n || 0], ["Average time", s.avg_ms ? `${(s.avg_ms / 1000).toFixed(1)} s` : "–"],
    ["Total cost", `$${(s.cost || 0).toFixed(4)}`], ["Tokens (in / out)", `${s.pt || 0} / ${s.ct || 0}`],
    ["Feedback 👍 / 👎", `${m.feedback.up || 0} / ${m.feedback.down || 0}`],
  ].map(([k, v]) => `<div class="stat"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");
  $("#fb-table").innerHTML = `<tr><th>When</th><th>User</th><th>Rating</th><th>Comment</th><th>Question</th><th>Answer</th></tr>` +
    (fb.map((f) => `<tr><td class="small">${esc(f.created_at)}</td><td>${esc(f.username)}</td><td>${f.rating > 0 ? "👍" : "👎"}</td><td>${esc(f.comment)}</td><td>${esc(f.question)}</td><td class="small">${esc((f.answer || "").replace(/\[S\d+\]/g, "").slice(0, 220))}</td></tr>`).join("") || `<tr><td colspan="6" class="muted">No feedback yet.</td></tr>`);
  $("#metrics-table").innerHTML = `<tr><th>When</th><th>User</th><th>Question</th><th>Model</th><th>Time</th><th>Tokens in/out</th><th>Cost (USD)</th></tr>` +
    (m.answers.map((a) => `<tr><td class="small">${esc(a.created_at)}</td><td>${esc(a.username)}</td><td>${esc(a.question)}</td><td class="small">${esc(a.model || "")}</td><td>${a.latency_ms != null ? (a.latency_ms / 1000).toFixed(2) + " s" : ""}</td><td>${a.prompt_tokens || 0} / ${a.completion_tokens || 0}</td><td>${(a.cost_usd || 0).toFixed(5)}</td></tr>`).join("") || `<tr><td colspan="7" class="muted">No answers yet.</td></tr>`);
  $("#users-table").innerHTML = `<tr><th>Username</th><th>Name</th><th>Role</th><th>Packages</th></tr>` +
    users.map((u) => `<tr><td>${esc(u.username)}</td><td>${esc(u.display_name)}</td><td>${esc(u.role)}</td><td>${esc(u.packages || (u.role === "engineer" ? "none" : "all"))}</td></tr>`).join("");
}

$("#user-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/api/admin/users", { method: "POST", json: Object.fromEntries(new FormData(f)) });
    $("#user-msg").textContent = "User added."; f.reset(); loadAdmin();
  } catch (err) { $("#user-msg").textContent = err.message; }
});

/* ------------------------------------------------------------------- boot */
state.token = loadToken();
if (state.token) startApp().catch(() => showLogin()); else showLogin();
