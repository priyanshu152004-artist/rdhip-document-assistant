// Builds docs/RDHIP_Document_Assistant.pptx  (node docs/build_deck.js)
// Needs pptxgenjs, react, react-dom, react-icons and sharp; PPTX_SKILL points at the pptx skill folder (applyTheme).
const path = require("path");
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const D = __dirname;
const SHOT = (f) => path.join(D, "screenshots", f);
const OUT = path.join(D, "RDHIP_Document_Assistant.pptx");
const LIVE = "rdhip-document-assistant.onrender.com";
const REPO = "github.com/priyanshu152004-artist/rdhip-document-assistant";

const THEME = {
  name: "RDHIP Highway",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B2420", lt1: "FFFFFF", dk2: "14463A", lt2: "F1F4EF",
    accent1: "1F6B53", accent2: "E3A21A", accent3: "B4442F", accent4: "2D5B8C",
    accent5: "6B756F", accent6: "8CC2A8", hlink: "2D5B8C", folHlink: "6B756F",
  },
};
const HEX = THEME.colors;
const AMBER = HEX.accent2;

// ------------------------------------------------------------- artwork -----
async function png(svg, w, h) {
  const buf = await sharp(Buffer.from(svg)).resize(w, h).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

function bgSvg(variant) {
  // Deep green gradient, faint topographic contours, dot grid and one warm glow.
  const W = 1920, H = 1080;
  const gx = variant === "title" ? 1500 : 420, gy = variant === "title" ? 620 : 900;
  let contours = "";
  for (let i = 0; i < 18; i++) {
    const r = 120 + i * 70;
    contours += `<ellipse cx="${variant === "title" ? 1650 : 260}" cy="${variant === "title" ? 980 : 120}" rx="${r * 1.45}" ry="${r}" fill="none" stroke="#FFFFFF" stroke-opacity="${0.05 - i * 0.002}" stroke-width="1.6"/>`;
  }
  let dots = "";
  for (let x = 40; x < W; x += 48) for (let y = 40; y < H; y += 48) dots += `<circle cx="${x}" cy="${y}" r="1.3" fill="#FFFFFF" fill-opacity="0.045"/>`;
  return `<svg xmlns="http://www.w3.org/2000/svg" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">
    <defs>
      <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#18493B"/><stop offset="0.55" stop-color="#11362C"/><stop offset="1" stop-color="#0A211B"/></linearGradient>
      <radialGradient id="glow" cx="${gx / W}" cy="${gy / H}" r="0.45"><stop offset="0" stop-color="#${AMBER}" stop-opacity="0.20"/><stop offset="1" stop-color="#${AMBER}" stop-opacity="0"/></radialGradient>
    </defs>
    <rect width="${W}" height="${H}" fill="url(#bg)"/>
    ${dots}${contours}
    <rect width="${W}" height="${H}" fill="url(#glow)"/>
  </svg>`;
}

async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  const buf = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + buf.toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
  pres.title = "RDHIP Document Assistant";
  pres.author = "Full Stack Developer Case Study - Assignment 3";
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  const C = pres.SchemeColor;

  const BG_TITLE = await png(bgSvg("title"), 1920, 1080);
  const BG_CLOSE = await png(bgSvg("close"), 1920, 1080);

  // -------------------------------------------------------------- layouts --
  pres.defineSlideMaster({
    title: "HERO",
    background: { data: BG_TITLE },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.75, y: 1.45, w: 6.0, h: 2.1, fontSize: 40, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.75, y: 3.75, w: 5.5, h: 1.35, fontSize: 15, color: "CFE3D8", valign: "top", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CLOSE",
    background: { data: BG_CLOSE },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.75, y: 1.3, w: 6.0, h: 1.3, fontSize: 60, bold: true, color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: "F7F8F5" },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w: 12.1, h: 0.75, fontSize: 32, bold: true, color: C.text2, valign: "middle", align: "left", margin: 0 }, text: "" } },
      { text: { text: "RDHIP Document Assistant", options: { x: 0.6, y: 7.02, w: 6, h: 0.28, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.02, w: 0.5, h: 0.28, fontSize: 10, color: C.accent5, align: "right" },
  });

  // ------------------------------------------------------------ helpers ---
  const ic = {};
  const ICONS = {
    quote: fa.FaQuoteRight, gavel: fa.FaGavel, lock: fa.FaLock, ban: fa.FaBan, sync: fa.FaSyncAlt, check: fa.FaCheck,
    upload: fa.FaFileUpload, eye: fa.FaEye, cut: fa.FaCut, vector: fa.FaProjectDiagram, db: fa.FaDatabase,
    comment: fa.FaCommentDots, filter: fa.FaFilter, search: fa.FaSearch, cogs: fa.FaCogs, robot: fa.FaRobot,
    shield: fa.FaShieldAlt, python: fa.FaPython, js: fa.FaJsSquare, docker: fa.FaDocker, cloud: fa.FaCloud,
    road: fa.FaRoad, bolt: fa.FaBolt, table: fa.FaTable, calendar: fa.FaCalendarAlt, balance: fa.FaBalanceScale,
    flask: fa.FaFlask, github: fa.FaGithub, globe: fa.FaGlobe,
  };
  for (const [k, Comp] of Object.entries(ICONS)) ic[k] = await icon(Comp, HEX.lt1);

  let kickerNo = 0;
  const kicker = (slide, label) => {
    kickerNo += 1;
    slide.addText([
      { text: String(kickerNo).padStart(2, "0") + "  ", options: { color: AMBER, bold: true } },
      { text: label.toUpperCase(), options: { color: HEX.accent5, bold: true } },
    ], { isTextBox: true, x: 0.6, y: 0.3, w: 8, h: 0.32, fontSize: 11, charSpacing: 3, margin: 0, objectName: "kicker" });
  };
  const disc = (slide, img, x, y, d, fill) => {
    slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: "icon disc" });
    const p = d * 0.26;
    slide.addImage({ data: img, x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, altText: "icon" });
  };
  const card = (slide, x, y, w, h, fill = "FFFFFF") =>
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x, y, w, h, rectRadius: 0.1, fill: { color: fill }, line: { color: "E3E7E1", width: 0.75 },
      shadow: { type: "outer", color: "1B2420", opacity: 0.1, blur: 8, offset: 2, angle: 90 }, objectName: "card",
    });
  const txt = (slide, text, opts) => slide.addText(text, { isTextBox: true, margin: 0, color: C.text1, fontSize: 14, valign: "top", ...opts });
  // Screenshot inside a browser window frame
  const browserShot = (slide, file, x, y, w, alt) => {
    const bar = Math.max(0.24, w * 0.045);
    const ih = w * 1800 / 2880;
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x, y, w, h: ih + bar, rectRadius: 0.07, fill: { color: "2A3330" }, line: { color: "2A3330" },
      shadow: { type: "outer", color: "1B2420", opacity: 0.25, blur: 12, offset: 4, angle: 90 }, objectName: "browser frame",
    });
    ["E06C5B", "E3A21A", "5DB37E"].forEach((c, i) =>
      slide.addShape(pres.shapes.OVAL, { x: x + 0.12 + i * bar * 0.55, y: y + bar * 0.3, w: bar * 0.4, h: bar * 0.4, fill: { color: c }, line: { color: c }, objectName: "window dot" }));
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + w * 0.22, y: y + bar * 0.2, w: w * 0.56, h: bar * 0.6, rectRadius: 0.05, fill: { color: "3B4642" }, line: { color: "3B4642" }, objectName: "address bar" });
    txt(slide, LIVE, { x: x + w * 0.22, y: y + bar * 0.2, w: w * 0.56, h: bar * 0.6, fontSize: Math.max(7, Math.min(10, w * 1.5)), color: "C9D3CE", align: "center", valign: "middle" });
    slide.addImage({ path: SHOT(file), x, y: y + bar, w, h: ih, altText: alt });
    return ih + bar;
  };
  const caption = (slide, t, x, y, w) => txt(slide, t, { x, y, w, h: 0.5, fontSize: 11, italic: true, color: C.accent5 });

  // ================================================================ 1 HERO
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "HERO", sectionTitle: "Introduction" });
  txt(s, "FULL STACK CASE STUDY  ·  ASSIGNMENT 3", { x: 0.75, y: 1.82, w: 5.8, h: 0.35, fontSize: 12, bold: true, color: AMBER, charSpacing: 3 });
  s.addText([
    { text: "Ask the documents.", options: { breakLine: true } },
    { text: "Get the rule in force.", options: { color: AMBER } },
  ], { placeholder: "title" });
  s.addText("A RAG assistant for road-project engineers. Every answer cites the exact document and page, applies the latest circular, and never reveals a document you aren't cleared to see.", { placeholder: "body" });
  [["4 / 4", "variants built"], ["62", "automated tests"], ["32 / 32", "right page in top 5"]].forEach(([v, k], i) => {
    const x = 0.75 + i * 1.85;
    txt(s, v, { x, y: 5.35, w: 1.75, h: 0.6, fontSize: 28, bold: true, color: "FFFFFF", fontFace: "Cambria" });
    txt(s, k.toUpperCase(), { x, y: 5.95, w: 1.8, h: 0.5, fontSize: 9.5, bold: true, color: "8CC2A8", charSpacing: 1.5 });
  });
  s.addShape(pres.shapes.LINE, { x: 0.75, y: 5.2, w: 5.3, h: 0, line: { color: "8CC2A8", width: 0.75, transparency: 55 }, objectName: "divider" });
  txt(s, [{ text: "LIVE   ", options: { bold: true, color: AMBER, charSpacing: 2 } }, { text: LIVE, options: { color: "E9EDE8" } }],
    { x: 0.75, y: 6.6, w: 6.0, h: 0.3, fontSize: 12 });
  // product shot: browser window with floating tags
  const hx = 6.85, hy = 1.15, hw = 6.0;
  const hh = browserShot(s, "02_amended_rule_and_followup.png", hx, hy, hw, "The assistant applying an amended rule with citations");
  const tag = (x, y, w, fill, dotCol, t1, t2) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.52, rectRadius: 0.26, fill: { color: fill }, line: { color: fill },
      shadow: { type: "outer", color: "000000", opacity: 0.35, blur: 10, offset: 3, angle: 90 }, objectName: "floating tag" });
    s.addShape(pres.shapes.OVAL, { x: x + 0.17, y: y + 0.18, w: 0.16, h: 0.16, fill: { color: dotCol }, line: { color: dotCol }, objectName: "tag dot" });
    txt(s, [{ text: t1 + "  ", options: { bold: true } }, { text: t2 }], { x: x + 0.42, y, w: w - 0.5, h: 0.52, fontSize: 11, color: "1B2420", valign: "middle" });
  };
  tag(hx - 0.5, hy + 1.05, 2.15, "FFFFFF", HEX.accent1, "Latest rule", "applied");
  tag(hx - 0.5, hy + hh - 0.45, 2.45, "FFFFFF", HEX.accent4, "SPEC · p. 6", "clause 4.12.3");
  tag(hx + 2.4, hy + hh - 0.2, 2.6, "FFF4D6", AMBER, "CIR-01 · p. 1", "98 % → 100 %");
  s.addNotes("Engineers search thousands of PDF pages and often apply a clause that a later circular has changed. This assistant answers only from the documents, cites document and page, and applies the rule in force. The screenshot is the real app applying an amended rule. Headline numbers: all four variants, 62 tests, 32 of 32 evaluation pages retrieved. It is live on Render.");

  // ============================================================ 2 PROBLEM
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  kicker(s, "The problem");
  s.addText("Engineers apply clauses that a circular already changed", { placeholder: "title" });
  const hard = [
    [ic.quote, C.accent1, "Cited answers", "Every statement cites [document, page]"],
    [ic.gavel, C.accent2, "Latest rule wins", "Amended clause → amended rule, cite both"],
    [ic.lock, C.accent3, "Access at retrieval", "Restricted text never reaches the model"],
    [ic.ban, C.accent4, "No guessing", "Not in the documents → say so"],
    [ic.sync, C.accent5, "Replace a document", "Old text can never answer again"],
  ];
  hard.forEach(([img, col, h, b], i) => {
    const y = 1.65 + i * 1.03;
    card(s, 0.6, y, 5.9, 0.88);
    disc(s, img, 0.78, y + 0.14, 0.6, col);
    txt(s, h, { x: 1.6, y: y + 0.14, w: 4.7, h: 0.32, fontSize: 16, bold: true });
    txt(s, b, { x: 1.6, y: y + 0.48, w: 4.7, h: 0.3, fontSize: 12.5, color: C.accent5 });
  });
  const h2 = browserShot(s, "02_amended_rule_and_followup.png", 6.95, 1.65, 5.75, "Answer applying an amended rule");
  caption(s, "SPEC 4.12.3 said 98 %. Circular CIR-01 made it 100 % from 2024-07-01. The answer applies the new rule and cites both.", 6.95, 1.75 + h2, 5.75);
  s.addNotes("The five hard requirements. The screenshot shows the most important one: the answer states 100 per cent, cites the clause and the circular, and the amber card shows old to new.");

  // ======================================================= 3 ARCHITECTURE
  pres.addSection({ title: "Design" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  kicker(s, "Architecture");
  s.addText("Two pipelines, one filtered store", { placeholder: "title" });
  const lane = (label, sub, y, steps, color) => {
    txt(s, label, { x: 0.6, y, w: 2.0, h: 0.35, fontSize: 15, bold: true, color });
    txt(s, sub, { x: 0.6, y: y + 0.38, w: 2.0, h: 0.6, fontSize: 11, color: C.accent5 });
    const n = steps.length, x0 = 2.6, total = 10.1, gap = 0.06, w = (total - gap * (n - 1)) / n;
    steps.forEach(([img, h, b], i) => {
      const x = x0 + i * (w + gap);
      s.addShape(i === 0 ? pres.shapes.PENTAGON : pres.shapes.CHEVRON, {
        x, y, w, h: 0.62, fill: { color: i % 2 ? color : (color === HEX.accent1 ? "2C7D63" : "CE8F12") }, line: { color: "F7F8F5", width: 1 }, objectName: "pipeline step",
      });
      s.addImage({ data: img, x: x + w / 2 - 0.15, y: y + 0.16, w: 0.3, h: 0.3, altText: "icon" });
      txt(s, h, { x, y: y + 0.75, w, h: 0.32, fontSize: 13, bold: true, align: "center", color: C.text1 });
      txt(s, b, { x: x + 0.05, y: y + 1.08, w: w - 0.1, h: 0.75, fontSize: 10.5, align: "center", color: C.accent5 });
    });
  };
  lane("Indexing", "background worker, per upload", 1.7, [
    [ic.upload, "Upload", "type, dates, package, amends"],
    [ic.eye, "Extract + OCR", "text, word boxes; Tesseract on scans"],
    [ic.cut, "Chunk", "per clause; tables whole"],
    [ic.vector, "Embed", "local bge-small, no key"],
    [ic.db, "SQLite", "FTS5 + vectors, atomic swap"],
  ], HEX.accent1);
  lane("Answering", "per question, streamed", 4.15, [
    [ic.comment, "Rewrite", "follow-ups, Hindi"],
    [ic.filter, "Scope", "package + as-on in SQL"],
    [ic.search, "Hybrid search", "BM25 + vectors, RRF"],
    [ic.cogs, "Rules", "clause pin, amendments, table row, conflicts"],
    [ic.robot, "LLM", "gpt-oss-120b, any OpenAI API"],
    [ic.shield, "Verify", "citations mapped, numbers grounded"],
  ], HEX.accent2);
  s.addNotes("Top lane runs in the background when a PDF is uploaded. Bottom lane runs per question. The key point: the scope filter is in the same SQL as both searches, and the verify step treats the model's output as untrusted.");

  // =============================================================== 4 STACK
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  kicker(s, "Stack");
  s.addText("Chosen for one shared filter and a one-command start", { placeholder: "title" });
  const stack = [
    [ic.python, C.accent1, "Python · Starlette · Uvicorn", "Best PDF, OCR and embedding tools; small async server with native streaming"],
    [ic.db, C.accent4, "SQLite: FTS5 + vectors", "One file holds keyword index, vectors and metadata, so access control is ONE WHERE clause for every search"],
    [ic.vector, C.accent6, "Local embeddings", "bge-small baked into the image; any /embeddings API can be swapped in"],
    [ic.robot, C.accent2, "Any OpenAI-compatible LLM", "Live on Groq gpt-oss-120b; Gemini, OpenAI or Ollama via 3 env vars; works with no key"],
    [ic.js, C.accent3, "Vanilla JS + PDF.js", "No build step; a citation opens the PDF page with the passage highlighted"],
    [ic.docker, C.accent5, "Docker · Render", "docker compose up locally; live on Render with the index built into the image"],
  ];
  stack.forEach(([img, col, h, b], i) => {
    const c = i % 3, r = Math.floor(i / 3), x = 0.6 + c * 4.1, y = 1.7 + r * 2.55;
    card(s, x, y, 3.9, 2.3);
    disc(s, img, x + 0.25, y + 0.25, 0.7, col);
    txt(s, h, { x: x + 0.25, y: y + 1.07, w: 3.4, h: 0.38, fontSize: 15.5, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.25, y: y + 1.47, w: 3.45, h: 0.8, fontSize: 12 });
  });
  s.addNotes("The key choice is a single store: because FTS, vectors and metadata live together, access control is one SQL condition shared by every search, so there is no second index that could leak. Scales to Postgres + pgvector with the same clause.");

  // ========================================================== 5 DATA MODEL
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  kicker(s, "Data model");
  s.addText("Versioned documents, page-level chunks", { placeholder: "title" });
  const hdr = { bold: true, color: "FFFFFF", fill: { color: HEX.dk2 }, fontSize: 13 };
  const rowsData = [
    ["documents", "code, version, type, issue / effective date, package (ALL | PKG-n), amends_code + clause, status + reason, is_current", "Versioned family; queue survives restarts"],
    ["chunks", "page_no, kind (text | table), clause_no, heading, text, table_json, boxes_json, embedding", "Citations, highlights, clause lookup"],
    ["chunks_fts", "FTS5 over text, heading, clause_no (Porter)", "Exact words and clause numbers"],
    ["users · user_packages", "role (admin | engineer | head_office), packages", "Drives the retrieval scope"],
    ["conversations · messages", "standalone_query, as_on, payload, latency, tokens, cost, model", "Follow-ups; time and cost"],
    ["feedback · audit_log", "rating ±1 + comment; uploads, re-index, users", "Admin feedback; traceability"],
  ];
  const rows = [[{ text: "Table", options: hdr }, { text: "Key columns", options: hdr }, { text: "Why", options: hdr }]].concat(
    rowsData.map((r, i) => r.map((c, j) => ({ text: c, options: { fill: { color: i % 2 ? "FFFFFF" : "EEF2EC" }, bold: j === 0, color: j === 0 ? HEX.dk2 : HEX.dk1 } }))));
  s.addTable(rows, { x: 0.6, y: 1.7, w: 12.1, colW: [2.5, 6.4, 3.2], fontSize: 12.5, fontFace: "Calibri", color: C.text1,
    border: { type: "solid", pt: 0.5, color: "DDE3DB" }, valign: "middle", margin: 0.1, rowH: 0.7 });
  s.addNotes("One row per uploaded version: a correction is version n+1 of the same code. Chunks carry the boxes used for highlighting and the clause number used for variant A.");

  // ============================================================== 6 ACCESS
  pres.addSection({ title: "Hard requirements" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  kicker(s, "Access control");
  s.addText("The filter lives inside the search", { placeholder: "title" });
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.6, y: 1.7, w: 5.9, h: 2.25, rectRadius: 0.1, fill: { color: "17211D" }, line: { color: "17211D" }, objectName: "code card" });
  ["E06C5B", "E3A21A", "5DB37E"].forEach((c, i) => s.addShape(pres.shapes.OVAL, { x: 0.82 + i * 0.22, y: 1.86, w: 0.13, h: 0.13, fill: { color: c }, line: { color: c }, objectName: "window dot" }));
  s.addText([
    { text: "WHERE ", options: { color: "E3A21A", bold: true } }, { text: "d.is_current = 1", options: { breakLine: true } },
    { text: "  AND ", options: { color: "E3A21A", bold: true } }, { text: "d.status = 'ready'", options: { breakLine: true } },
    { text: "  AND ", options: { color: "E3A21A", bold: true } }, { text: "d.effective_date <= :as_on", options: { breakLine: true } },
    { text: "  AND ", options: { color: "E3A21A", bold: true } }, { text: "(d.package = 'ALL'", options: { breakLine: true } },
    { text: "       OR d.package IN (:user_packages))" },
  ], { isTextBox: true, x: 0.85, y: 2.15, w: 5.5, h: 1.7, fontFace: "Courier New", fontSize: 13, color: "D7E6DE", margin: 0, valign: "top" });
  [[ic.search, "Used by keyword search, vector scan, clause lookup and amendment lookups"],
   [ic.shield, "PDF and passage endpoints check again and answer 404, not 403"],
   [ic.flask, "Tests assert restricted text never appears in the model's prompt"]].forEach(([img, t], i) => {
    const y = 4.25 + i * 0.78;
    disc(s, img, 0.6, y, 0.5, C.accent3);
    txt(s, t, { x: 1.3, y: y + 0.08, w: 5.2, h: 0.5, fontSize: 13.5 });
  });
  const h6 = browserShot(s, "09_restricted_and_not_found_pkg1.png", 6.95, 1.7, 5.75, "PKG-1 engineer gets not found");
  caption(s, "eng.pkg1 asks about fly ash in PKG-2's minutes and gets \"not found\". eng.pkg2 gets the answer, cited to MoM-07.", 6.95, 1.8 + h6, 5.75);
  s.addNotes("The filter is not post-processing. The restricted chunks are never candidates, so the model cannot leak what it never receives.");

  // ====================================================== 7 LATEST RULE
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  kicker(s, "Latest rule wins");
  s.addText("Amendments are applied in code, not left to the model", { placeholder: "title" });
  const flow = [["SPEC 4.12.3", "98 % of MDD", "5E6A64"], ["CIR-01", "100 % of MDD from 2024-07-01", "C98A0E"], ["Answer", "100 %, cites both, says what changed", HEX.accent1]];
  flow.forEach(([h, b, col], i) => {
    const x = 0.6 + i * 2.08, w = 1.74;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.75, w, h: 1.35, rectRadius: 0.1, fill: { color: col }, line: { color: col }, objectName: "flow step" });
    txt(s, h, { x: x + 0.14, y: 1.88, w: w - 0.28, h: 0.5, fontSize: 12.5, bold: true, color: "FFFFFF" });
    txt(s, b, { x: x + 0.14, y: 2.38, w: w - 0.28, h: 0.68, fontSize: 11, color: "FFFFFF" });
    if (i < flow.length - 1) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + w + 0.04, y: 2.27, w: 0.26, h: 0.3, fill: { color: "9AA49F" }, line: { color: "9AA49F" }, objectName: "flow arrow" });
  });
  [["A clause pulls in its circulars; a circular pulls in its clause"],
   ["Several circulars: applied by effective date, latest wins"],
   ["Model skipped the circular? The server appends a cited note"]].forEach(([t], i) => {
    const y = 3.4 + i * 0.6;
    s.addShape(pres.shapes.OVAL, { x: 0.65, y: y + 0.08, w: 0.2, h: 0.2, fill: { color: AMBER }, line: { color: AMBER }, objectName: "bullet dot" });
    txt(s, t, { x: 1.05, y, w: 5.3, h: 0.45, fontSize: 13.5 });
  });
  card(s, 0.6, 5.3, 5.9, 1.45);
  disc(s, ic.sync, 0.8, 5.5, 0.55, C.accent4);
  txt(s, "Replacing a document", { x: 1.55, y: 5.45, w: 4.8, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
  txt(s, "The old version answers until the new one is ready. Then one transaction deletes every old chunk, keyword row and vector.", { x: 1.55, y: 5.82, w: 4.8, h: 0.85, fontSize: 12 });
  const h7 = browserShot(s, "03_citation_opens_pdf_highlight.png", 6.95, 1.75, 5.75, "Citation opens the PDF at the page with highlight");
  caption(s, "Every citation opens the PDF at its page with the passage highlighted.", 6.95, 1.85 + h7, 5.75);
  s.addNotes("Amendment handling is done in code, not trusted to the model. Replacement is atomic, so there is never a moment where both or neither version is searchable.");

  // ======================================================= 8 NO GUESSING
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  kicker(s, "No guessing");
  s.addText("Three gates between the model and the engineer", { placeholder: "title" });
  const gates = [
    [ic.ban, C.accent4, "Coverage gate", "Weak match → the model is not even called; the user sees \"not found\" and the closest passages", 5.9],
    [ic.quote, C.accent1, "Citation gate", "Only labels of retrieved passages survive; no valid citation → not found", 5.3],
    [ic.check, C.accent3, "Number gate", "A sentence whose figures aren't in its cited passage is removed", 4.7],
  ];
  gates.forEach(([img, col, h, b, w], i) => {
    const y = 1.75 + i * 1.6, x = 0.6 + (5.9 - w) / 2;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 1.35, rectRadius: 0.12, fill: { color: "FFFFFF" }, line: { color: "E3E7E1", width: 0.75 },
      shadow: { type: "outer", color: "1B2420", opacity: 0.1, blur: 8, offset: 2, angle: 90 }, objectName: "gate" });
    disc(s, img, x + 0.2, y + 0.3, 0.72, col);
    txt(s, h, { x: x + 1.1, y: y + 0.18, w: w - 1.3, h: 0.35, fontSize: 15.5, bold: true });
    txt(s, b, { x: x + 1.1, y: y + 0.55, w: w - 1.3, h: 0.75, fontSize: 12 });
  });
  const h8 = browserShot(s, "08_scanned_page_ocr.png", 6.95, 1.75, 5.75, "Answer from a scanned page with OCR highlight");
  caption(s, "A scanned page with no text layer: OCRed at indexing, then answered and highlighted like any other page.", 6.95, 1.85 + h8, 5.75);
  s.addNotes("The model is treated as untrusted. These gates are why a wrong but confident answer does not reach the engineer.");

  // ========================================================== 9 VARIANTS
  pres.addSection({ title: "Variants and results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  kicker(s, "Variants");
  s.addText("All four variants, each with its own tests", { placeholder: "title" });
  const vars = [
    ["A", "Clause word for word", "Pinned first even when both rankers miss it", "04_variant_A_clause_verbatim.png"],
    ["B", "Table row and column", "Other layers excluded; column highlighted", "05_variant_B_table_row.png"],
    ["C", "\"As on\" date", "Only documents and circulars in force then", "06_variant_C_as_on_date.png"],
    ["D", "Same-rank conflict", "Both shown with dates; no choice made", "07_variant_D_conflict.png"],
  ];
  vars.forEach(([letter, h, b, f], i) => {
    const c = i % 2, r = Math.floor(i / 2), x = 0.6 + c * 6.15, y = 1.65 + r * 2.68;
    card(s, x, y, 5.95, 2.48);
    browserShot(s, f, x + 0.18, y + 0.2, 3.25, h);
    s.addShape(pres.shapes.OVAL, { x: x + 3.65, y: y + 0.22, w: 0.62, h: 0.62, fill: { color: AMBER }, line: { color: AMBER }, objectName: "variant badge" });
    txt(s, letter, { x: x + 3.65, y: y + 0.22, w: 0.62, h: 0.62, fontSize: 22, bold: true, color: "FFFFFF", align: "center", valign: "middle", fontFace: "Cambria" });
    txt(s, h, { x: x + 3.65, y: y + 0.98, w: 2.15, h: 0.65, fontSize: 14, bold: true, color: C.text2 });
    txt(s, b, { x: x + 3.65, y: y + 1.62, w: 2.15, h: 0.75, fontSize: 11.5 });
  });
  s.addNotes("The variant was not assigned when this was built, so all four are in and each has its own tests.");

  // ======================================================== 10 EVALUATION
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  kicker(s, "Evaluation");
  s.addText("35 questions with the expected document and page", { placeholder: "title" });
  const ring = (x, label, sub) => {
    s.addChart(pres.charts.DOUGHNUT, [{ name: label, labels: ["hit", "miss"], values: [32, 0.0001] }], {
      x, y: 1.6, w: 2.6, h: 2.6, holeSize: 72, chartColors: [HEX.accent1, "E3E7E1"], showLegend: false, showValue: false,
      showPercent: false, showTitle: false, dataBorder: { pt: 0, color: "F7F8F5" },
    });
    txt(s, "100%", { x, y: 2.55, w: 2.6, h: 0.6, fontSize: 28, bold: true, color: C.text2, align: "center", fontFace: "Cambria" });
    txt(s, label, { x: x - 0.1, y: 4.25, w: 2.8, h: 0.35, fontSize: 14, bold: true, align: "center" });
    txt(s, sub, { x: x - 0.1, y: 4.6, w: 2.8, h: 0.3, fontSize: 11.5, color: C.accent5, align: "center" });
  };
  ring(0.6, "page in top 5", "32 / 32 answerable");
  ring(3.45, "answer cites it", "32 / 32 answerable");
  [["2 / 2", "\"not found\" when absent"], ["0", "restricted leaks (1 / 1 safe)"]].forEach(([v, k], i) => {
    const x = 0.6 + i * 2.85;
    card(s, x, 5.15, 2.6, 1.3);
    txt(s, v, { x: x + 0.2, y: 5.25, w: 2.2, h: 0.6, fontSize: 28, bold: true, color: AMBER, fontFace: "Cambria" });
    txt(s, k, { x: x + 0.2, y: 5.85, w: 2.3, h: 0.5, fontSize: 12 });
  });
  s.addChart(pres.charts.BAR, [{ name: "Questions", labels: ["Contract", "Specification", "Amended rule", "Table (B)", "Package minutes", "Clause (A)", "Scanned (OCR)", "No answer", "Other"],
    values: [7, 7, 5, 3, 3, 2, 2, 2, 4] }], {
    x: 6.6, y: 1.55, w: 6.1, h: 4.95, barDir: "bar", chartColors: [HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, catAxisOrientation: "maxMin", barGapWidthPct: 45,
    showTitle: true, title: "Questions per category, all passed", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  });
  caption(s, "python eval/run_eval.py · sample corpus, local search, extractive answers. Re-run with the Rodic set and the panel's key.", 0.6, 6.6, 12.1);
  s.addNotes("Be candid: these questions were written against my own sample corpus, so they test the mechanics. The script reruns unchanged against the real documents.");

  // ============================================================== 11 TESTS
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  kicker(s, "Quality");
  s.addText("62 automated tests, security and robustness", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Tests", labels: ["Answers, replace, follow-ups", "Variants A–D", "Chunking & OCR", "HTTP API security", "Access filter", "Amendment rule", "Config"],
    values: [19, 12, 8, 8, 7, 6, 2] }], {
    x: 0.6, y: 1.6, w: 6.0, h: 4.9, barDir: "bar", chartColors: [AMBER], showValue: true, dataLabelPosition: "outEnd",
    dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, catAxisOrientation: "maxMin", barGapWidthPct: 45,
    showTitle: true, title: "Tests by area (pytest, about 10 s)", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  });
  const robust = [
    [ic.shield, C.accent3, "Real server tests", "Forged token → 401; another package's PDF or passage → 404"],
    [ic.robot, C.accent4, "LLM failure", "Bad key, quota or network → extractive answer with a note"],
    [ic.sync, C.accent5, "Indexing failure", "Status 'failed' with a reason; old version stays current"],
    [ic.check, C.accent1, "Panel scenario script", "scripts/panel_scenario.py → 7 / 7 PASS on the live app"],
  ];
  robust.forEach(([img, col, h, b], i) => {
    const y = 1.65 + i * 1.22;
    card(s, 7.0, y, 5.7, 1.05);
    disc(s, img, 7.18, y + 0.2, 0.62, col);
    txt(s, h, { x: 8.0, y: y + 0.14, w: 4.55, h: 0.35, fontSize: 14.5, bold: true, color: C.text2 });
    txt(s, b, { x: 8.0, y: y + 0.5, w: 4.55, h: 0.5, fontSize: 12 });
  });
  s.addNotes("Tests run against the real sample PDFs including OCR. The API tests start a real server process and attack it over HTTP.");

  // ============================================================== 12 CLOSE
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "CLOSE", sectionTitle: "Close" });
  txt(s, "QUESTIONS AND THE LIVE CHANGE ARE WELCOME", { x: 0.75, y: 0.95, w: 6.0, h: 0.35, fontSize: 12, bold: true, color: AMBER, charSpacing: 3 });
  s.addText("Thank you", { placeholder: "title" });
  txt(s, "Cited answers, the latest rule, and access control applied inside the search.", { x: 0.75, y: 2.75, w: 5.6, h: 0.8, fontSize: 16, color: "CFE3D8" });
  [[ic.globe, "LIVE DEMO", LIVE, "demo users are on the login page"], [ic.github, "SOURCE CODE", REPO, "README, tests, evaluation, this deck"]].forEach(([img, h, v, sub], i) => {
    const y = 3.95 + i * 1.3;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.75, y, w: 6.2, h: 1.08, rectRadius: 0.12, fill: { color: "FFFFFF", transparency: 92 }, line: { color: "8CC2A8", width: 0.75, transparency: 55 }, objectName: "link card" });
    disc(s, img, 0.98, y + 0.22, 0.64, AMBER);
    txt(s, h, { x: 1.85, y: y + 0.14, w: 4.6, h: 0.28, fontSize: 10.5, bold: true, color: AMBER, charSpacing: 2 });
    txt(s, v, { x: 1.85, y: y + 0.4, w: 4.95, h: 0.32, fontSize: 12, bold: true, color: "FFFFFF" });
    txt(s, sub, { x: 1.85, y: y + 0.72, w: 4.6, h: 0.28, fontSize: 11, color: "A9C9B9" });
  });
  // right panel: assumptions and next steps
  const px = 7.25, pw = 5.35;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: px, y: 1.0, w: pw, h: 5.5, rectRadius: 0.15, fill: { color: "FFFFFF" }, line: { color: "FFFFFF" },
    shadow: { type: "outer", color: "000000", opacity: 0.35, blur: 14, offset: 4, angle: 90 }, objectName: "summary panel" });
  const section = (y, label, col, items) => {
    txt(s, label, { x: px + 0.4, y, w: pw - 0.8, h: 0.3, fontSize: 11, bold: true, color: col, charSpacing: 3 });
    items.forEach((t, j) => {
      const yy = y + 0.45 + j * 0.72;
      s.addShape(pres.shapes.OVAL, { x: px + 0.42, y: yy + 0.07, w: 0.16, h: 0.16, fill: { color: col }, line: { color: col }, objectName: "bullet dot" });
      txt(s, t, { x: px + 0.75, y: yy, w: pw - 1.15, h: 0.65, fontSize: 13 });
    });
  };
  section(1.35, "ASSUMPTIONS", HEX.accent1, [
    "Each document belongs to ALL or one package; head office and admin see everything",
    "A circular amends one named clause of one document, from its effective date",
    "Rank: contract > spec > quality manual > minutes / letters > plans",
  ]);
  s.addShape(pres.shapes.LINE, { x: px + 0.4, y: 4.0, w: pw - 0.8, h: 0, line: { color: "E3E7E1", width: 1 }, objectName: "divider" });
  section(4.25, "NEXT STEPS", AMBER, [
    "Load the Rodic set and rerun the evaluation with the panel's key",
    "Persistent disk on a paid plan; Postgres + pgvector beyond ~100k chunks",
  ]);
  s.addNotes("Close on the assumptions (all written in the README) and next steps. Give the live link and invite questions and the live change.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
