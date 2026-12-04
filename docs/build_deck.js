// Builds docs/RDHIP_Document_Assistant.pptx  (node docs/build_deck.js)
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

const THEME = {
  name: "RDHIP Asphalt",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1D2320", lt1: "FFFFFF", dk2: "1F5F4A", lt2: "EEF1EC",
    accent1: "1F5F4A", accent2: "D99000", accent3: "A52A2A", accent4: "23457A",
    accent5: "66706A", accent6: "7FB39F", hlink: "23457A", folHlink: "66706A",
  },
};
const HEX = THEME.colors;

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

  // ---------------------------------------------------------------- layouts
  pres.defineSlideMaster({
    title: "DARK_TITLE",
    background: { color: C.text2 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.6, fontSize: 44, bold: true, color: C.background1, valign: "bottom", margin: 0 }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.8, w: 11.7, h: 1.2, fontSize: 20, color: "D7E6DE", valign: "top", margin: 0 }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "CONTENT",
    background: { color: C.background1 },
    margin: [0.5, 0.6, 0.6, 0.6],
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.1, h: 0.85, fontSize: 34, bold: true, color: C.text2, valign: "middle", margin: 0 }, text: "" } },
      { text: { text: "RDHIP Document Assistant · Assignment 3", options: { x: 0.6, y: 7.0, w: 8, h: 0.3, fontSize: 10, color: C.accent5, margin: 0 } } },
    ],
    slideNumber: { x: 12.2, y: 7.0, w: 0.5, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
  });

  const I = {
    pdf: await icon(fa.FaFilePdf, HEX.lt1), quote: await icon(fa.FaQuoteRight, HEX.lt1), lock: await icon(fa.FaLock, HEX.lt1),
    gavel: await icon(fa.FaGavel, HEX.lt1), sync: await icon(fa.FaSyncAlt, HEX.lt1), ban: await icon(fa.FaBan, HEX.lt1),
    comments: await icon(fa.FaComments, HEX.lt1), chart: await icon(fa.FaChartBar, HEX.lt1), check: await icon(fa.FaCheck, HEX.lt1),
  };
  const iconCircle = (slide, img, x, y, d, fill) => {
    slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, objectName: "icon circle" });
    const p = d * 0.25;
    slide.addImage({ data: img, x: x + p, y: y + p, w: d - 2 * p, h: d - 2 * p, altText: "icon" });
  };
  const card = (slide, x, y, w, h, fill = C.background2) =>
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill }, objectName: "card" });
  const shot = (slide, f, x, y, w, alt) => {
    const h = w * 1800 / 2880;
    slide.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: C.background1 }, line: { color: "C9CFCA", width: 0.75 },
      shadow: { type: "outer", color: "000000", opacity: 0.18, blur: 6, offset: 2, angle: 90 }, objectName: "screenshot frame" });
    slide.addImage({ path: SHOT(f), x, y, w, h, altText: alt });
    return h;
  };
  const txt = (slide, text, opts) => slide.addText(text, { isTextBox: true, margin: 0, color: C.text1, fontSize: 15, valign: "top", ...opts });

  // ---------------------------------------------------------------- 1 title
  pres.addSection({ title: "Introduction" });
  let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Introduction" });
  s.addText("Project document assistant with cited answers", { placeholder: "title" });
  s.addText([
    { text: "Assignment 3 · RAG chatbot for a road project — answers only from the documents, cites document and page, applies the latest amended rule, never leaks a restricted document", options: { breakLine: true } },
    { text: "Live: rdhip-document-assistant.onrender.com · Code: github.com/priyanshu152004-artist/rdhip-document-assistant", options: { fontSize: 15, color: "F2C14E" } },
  ], { placeholder: "body" });
  [["4 / 4", "variants built"], ["62", "automated tests"], ["32 / 32", "eval pages hit in top 5"]].forEach(([v, k], i) => {
    txt(s, v, { x: 0.8 + i * 3.2, y: 5.5, w: 3, h: 0.7, fontSize: 36, bold: true, color: "F2C14E", fontFace: "Cambria" });
    txt(s, k, { x: 0.8 + i * 3.2, y: 6.2, w: 3, h: 0.4, fontSize: 14, color: "D7E6DE" });
  });
  s.addNotes("Introduce the assignment: a chatbot over a road project's contract, specification, quality manual, circulars and minutes. Three headline numbers: all four variants, 62 tests, 32 of 32 evaluation pages retrieved.");

  // ---------------------------------------------------------------- 2 problem
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Introduction" });
  s.addText("Five things that make this hard", { placeholder: "title" });
  const hard = [
    [I.quote, C.accent1, "Cited answers", "Every statement cites [document, page]; citations come from retrieved passages, never model text"],
    [I.gavel, C.accent2, "Latest rule wins", "When a circular amends a clause, answer with the amended rule and cite both"],
    [I.lock, C.accent3, "Access control at retrieval", "Restricted minutes are filtered inside the search, before anything reaches the model"],
    [I.ban, C.accent4, "No guessing", "If the passages don't answer it, say so and show the closest passages"],
    [I.sync, C.accent5, "Replace a document", "A corrected upload replaces the old one; no answer may ever use the old text"],
  ];
  hard.forEach(([img, col, h, b], i) => {
    const y = 1.45 + i * 1.05;
    iconCircle(s, img, 0.7, y, 0.75, col);
    txt(s, h, { x: 1.7, y: y + 0.02, w: 4.2, h: 0.4, fontSize: 18, bold: true });
    txt(s, b, { x: 1.7, y: y + 0.4, w: 5.0, h: 0.6, fontSize: 13, color: C.accent5 });
  });
  shot(s, "02_amended_rule_and_followup.png", 7.0, 1.5, 5.7, "Chat answer applying an amended rule");
  txt(s, "Amended rule applied: SPEC 4.12.3 (98 %) superseded by CIR-01 (100 %) from 2024-07-01", { x: 7.0, y: 5.25, w: 5.7, h: 0.6, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("These are the five hard requirements. The screenshot shows the most important one: the answer states 100 per cent, cites the clause and the circular, and the amber card shows old to new.");

  // ---------------------------------------------------------------- 3 architecture
  pres.addSection({ title: "Design" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Architecture: one filtered store, checks after the model", { placeholder: "title" });
  s.addImage({ path: path.join(D, "architecture.png"), x: 0.6, y: 1.5, w: 12.1, h: 12.1 * 260 / 1800, altText: "Architecture diagram" });
  const steps = [
    ["1  Index", "pdfplumber text + word boxes; Tesseract OCR on image-only pages; tables kept whole; clause-aware chunks"],
    ["2  Retrieve", "Access + as-on filter in SQL → BM25 (FTS5) + vectors fused (RRF) → clause pin, amendments, table row, conflicts"],
    ["3  Generate", "Passages labelled [S1…Sn] with AMENDED / MATCHED ROW / CONFLICT notes; tokens streamed over SSE"],
    ["4  Verify", "Unknown labels removed, sentences with numbers not in their cited passage dropped, latest-rule note enforced"],
  ];
  steps.forEach(([h, b], i) => {
    const x = 0.6 + i * 3.08;
    card(s, x, 3.65, 2.9, 2.9);
    txt(s, h, { x: x + 0.2, y: 3.85, w: 2.5, h: 0.45, fontSize: 18, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.2, y: 4.35, w: 2.5, h: 2.1, fontSize: 13 });
  });
  s.addNotes("Walk the flow: indexing in a background worker, retrieval with the access filter in the same SQL as both searches, generation with labelled passages, then server-side verification of what the model wrote.");

  // ---------------------------------------------------------------- 4 stack
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Stack and why", { placeholder: "title" });
  const stack = [
    ["Python · Starlette · Uvicorn", "Best PDF / OCR / embedding ecosystem; small async server with native streaming"],
    ["SQLite: FTS5 + vectors", "Keyword index, vectors and metadata in one file — so the access filter is ONE WHERE clause for every search path. ~3k chunks: brute-force cosine in ms. Scales to Postgres + pgvector with the same clause"],
    ["bge-small (local) embeddings", "No key needed, baked into the image; any /embeddings API can be swapped in"],
    ["Any OpenAI-compatible LLM", "Deployed with Groq openai/gpt-oss-120b; Gemini, OpenAI or local Ollama by setting 3 env vars; extractive fallback with no key"],
    ["Vanilla JS + PDF.js", "No build step; citation opens the PDF at the page with stored highlight boxes"],
    ["docker compose up · Render", "One command locally; live on Render free plan with the index built into the image"],
  ];
  stack.forEach(([h, b], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.6 + col * 6.15, y = 1.5 + row * 1.75;
    card(s, x, y, 5.95, 1.55);
    txt(s, h, { x: x + 0.25, y: y + 0.18, w: 5.45, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
    txt(s, b, { x: x + 0.25, y: y + 0.6, w: 5.45, h: 0.9, fontSize: 13 });
  });
  s.addNotes("The key choice is a single store: because FTS, vectors and metadata live together, access control is a single SQL condition shared by every search, so there is no second index that could leak.");

  // ---------------------------------------------------------------- 5 data model
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Design" });
  s.addText("Data model", { placeholder: "title" });
  const hdr = { bold: true, color: C.background1, fill: { color: C.text2 } };
  const rows = [
    [{ text: "Table", options: hdr }, { text: "Key columns", options: hdr }, { text: "Why it matters", options: hdr }],
    ["documents", "code, version, doc_type, issue / effective date, package (ALL | PKG-n), amends_code + amends_clause, status + reason, is_current", "Versioned family; status queue survives restarts; amendment links"],
    ["chunks", "doc_id, page_no, kind (text | table), clause_no, heading, text, table_json, boxes_json, embedding", "Page-level citations and highlight boxes; clause lookup"],
    ["chunks_fts", "FTS5 over text, heading, clause_no (Porter stemming)", "Exact words and clause numbers"],
    ["users · user_packages", "role (admin | engineer | head_office), packages", "Drives the retrieval scope"],
    ["conversations · messages", "standalone_query, as_on, payload_json, latency, tokens, cost, model", "Follow-ups; time and cost per answer"],
    ["feedback · audit_log", "rating ±1 + comment; uploads, re-index, user changes", "Admin feedback view; traceability"],
  ];
  s.addTable(rows, { x: 0.6, y: 1.5, w: 12.1, colW: [2.4, 6.0, 3.7], fontSize: 13, fontFace: "Calibri", color: C.text1,
    border: { type: "solid", pt: 0.5, color: "C9CFCA" }, fill: { color: C.background1 }, valign: "middle", margin: 0.08, rowH: 0.62 });
  s.addNotes("One row per uploaded version: a correction is version n+1 of the same code. Chunks carry the boxes used for highlighting and the clause number used for variant A.");

  // ---------------------------------------------------------------- 6 access
  pres.addSection({ title: "Hard requirements" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  s.addText("Access control happens inside the search", { placeholder: "title" });
  const scopeLines = [
    { text: "WHERE d.is_current = 1", options: { breakLine: true } },
    { text: "  AND d.status = 'ready'", options: { breakLine: true } },
    { text: "  AND d.effective_date <= :as_on", options: { breakLine: true } },
    { text: "  AND (d.package = 'ALL'", options: { breakLine: true } },
    { text: "       OR d.package IN (:user_packages))" },
  ];
  card(s, 0.6, 1.5, 5.7, 1.9, "1D2320");
  s.addText(scopeLines, { isTextBox: true, x: 0.85, y: 1.7, w: 5.3, h: 1.5, fontFace: "Courier New", fontSize: 13, color: "D7E6DE", margin: 0, valign: "top" });
  s.addText([
    { text: "Used by keyword search, vector scan, clause lookup and amendment lookups", options: { bullet: true, breakLine: true } },
    { text: "PDF and passage endpoints re-check and return 404, not 403", options: { bullet: true, breakLine: true } },
    { text: "Tests assert restricted text never appears in the model prompt", options: { bullet: true } },
  ], { isTextBox: true, x: 0.6, y: 3.65, w: 5.7, h: 1.9, fontSize: 15, color: C.text1, paraSpaceAfter: 8, margin: 0, valign: "top" });
  const h1 = shot(s, "09_restricted_and_not_found_pkg1.png", 6.7, 1.5, 6.0, "PKG-1 engineer gets not found");
  txt(s, "eng.pkg1 asks about fly ash in PKG-2 minutes → not found. eng.pkg2 gets the answer cited to MoM-07.", { x: 6.7, y: 1.6 + h1, w: 6.0, h: 0.6, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("The filter is not post-processing. The restricted chunks are never candidates, so the model cannot leak what it never receives.");

  // ---------------------------------------------------------------- 7 latest rule + replace
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  s.addText("Latest rule wins · replacing a document", { placeholder: "title" });
  const flow = [["SPEC 4.12.3", "98 % of MDD", C.accent5], ["CIR-01 · 2024-07-01", "100 % of MDD", C.accent2], ["Answer", "100 % — cites both, says what changed", C.text2]];
  flow.forEach(([h, b, col], i) => {
    const x = 0.6 + i * 2.15;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.55, w: 1.95, h: 1.5, rectRadius: 0.08, fill: { color: col }, line: { color: col }, objectName: "flow step" });
    txt(s, h, { x: x + 0.12, y: 1.68, w: 1.71, h: 0.5, fontSize: 14, bold: true, color: C.background1 });
    txt(s, b, { x: x + 0.12, y: 2.2, w: 1.71, h: 0.8, fontSize: 13, color: C.background1 });
  });
  s.addText([
    { text: "A retrieved clause pulls in the circulars that amend it; a retrieved circular pulls in its clause", options: { bullet: true, breakLine: true } },
    { text: "Several circulars on one clause apply in effective-date order — the latest wins", options: { bullet: true, breakLine: true } },
    { text: "If the model skips the circular, the server appends a cited note", options: { bullet: true } },
  ], { isTextBox: true, x: 0.6, y: 3.3, w: 6.3, h: 1.6, fontSize: 14, color: C.text1, paraSpaceAfter: 6, margin: 0, valign: "top" });
  card(s, 0.6, 5.05, 6.3, 1.7);
  txt(s, "Replace", { x: 0.85, y: 5.2, w: 5.8, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  txt(s, "Corrected upload = version n+1. Old version answers until the new one is ready, then ONE transaction deletes old chunks, keyword rows and vectors. A failed upload leaves the old version current.", { x: 0.85, y: 5.6, w: 5.8, h: 1.1, fontSize: 13 });
  shot(s, "03_citation_opens_pdf_highlight.png", 7.2, 1.55, 5.5, "Citation opens the PDF at the page with highlight");
  txt(s, "Every citation opens the PDF at its page with the passage highlighted.", { x: 7.2, y: 5.15, w: 5.5, h: 0.5, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("Amendment handling is done in code, not trusted to the model. Replacement is atomic, so there is never a moment where both or neither version is searchable.");

  // ---------------------------------------------------------------- 8 no guessing
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Hard requirements" });
  s.addText("No guessing: three gates on every answer", { placeholder: "title" });
  const gates = [
    ["Coverage gate", "IDF-weighted share of question terms in the best passage. Too low → the model is not even called; user sees “not found” + closest passages"],
    ["Citation gate", "Only labels of retrieved passages survive; invented “[Contract, p. 9]” style references are stripped. No valid citation → not found"],
    ["Number gate", "A sentence whose figures are not in the passage it cites is removed — “Rs 85 per car [S1]” is dropped even with a real citation"],
  ];
  gates.forEach(([h, b], i) => {
    const y = 1.5 + i * 1.75;
    iconCircle(s, [I.ban, I.quote, I.check][i], 0.6, y + 0.1, 0.8, [C.accent4, C.accent1, C.accent3][i]);
    txt(s, h, { x: 1.65, y, w: 4.9, h: 0.45, fontSize: 18, bold: true });
    txt(s, b, { x: 1.65, y: y + 0.45, w: 4.9, h: 1.2, fontSize: 13, color: C.text1 });
  });
  shot(s, "08_scanned_page_ocr.png", 6.9, 1.5, 5.8, "Answer from a scanned page with OCR highlight");
  txt(s, "Scanned page with no text layer: OCRed at indexing, answered and highlighted like any other page.", { x: 6.9, y: 5.3, w: 5.8, h: 0.6, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("The model is treated as untrusted. These gates are why a wrong but confident answer does not reach the engineer.");

  // ---------------------------------------------------------------- 9 variants
  pres.addSection({ title: "Variants and results" });
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  s.addText("All four variants implemented", { placeholder: "title" });
  const vars = [
    ["A · Clause word for word", "Clause number looked up and pinned first, even when both rankers miss it; shown verbatim", "04_variant_A_clause_verbatim.png"],
    ["B · Table row and column", "Rows scored, other layers excluded, asked column highlighted", "05_variant_B_table_row.png"],
    ["C · “As on” date", "Only documents and circulars in force on that date", "06_variant_C_as_on_date.png"],
    ["D · Same-rank disagreement", "Both shown with dates; bot does not choose", "07_variant_D_conflict.png"],
  ];
  vars.forEach(([h, b, f], i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = 0.6 + col * 6.15, y = 1.45 + row * 2.75;
    card(s, x, y, 5.95, 2.55);
    shot(s, f, x + 0.15, y + 0.15, 3.6, h);
    txt(s, h, { x: x + 3.95, y: y + 0.2, w: 1.85, h: 0.9, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: x + 3.95, y: y + 1.1, w: 1.85, h: 1.35, fontSize: 12 });
  });
  s.addNotes("The variant was not assigned when this was built, so all four are in and each has its own tests.");

  // ---------------------------------------------------------------- 10 evaluation
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  s.addText("Evaluation: 35 questions with expected page", { placeholder: "title" });
  [["100%", "expected page in top 5", "32 / 32"], ["100%", "answer cites that page", "32 / 32"], ["2 / 2", "“not found” when absent", ""], ["0", "restricted leaks", "1 / 1 safe"]].forEach(([v, k, sub], i) => {
    const y = 1.5 + i * 1.3;
    txt(s, v, { x: 0.6, y, w: 2.2, h: 0.75, fontSize: 40, bold: true, color: C.text2, fontFace: "Cambria" });
    txt(s, k, { x: 2.9, y: y + 0.1, w: 2.8, h: 0.4, fontSize: 15, bold: true });
    if (sub) txt(s, sub, { x: 2.9, y: y + 0.48, w: 2.8, h: 0.35, fontSize: 12, color: C.accent5 });
  });
  s.addChart(pres.charts.BAR, [{ name: "Questions", labels: ["Contract", "Specification", "Amended rule", "Table (B)", "Package minutes", "Clause (A)", "Scanned (OCR)", "No answer", "Other"],
    values: [7, 7, 5, 3, 3, 2, 2, 2, 4] }], {
    x: 6.0, y: 1.4, w: 6.7, h: 4.6, barDir: "bar", chartColors: [HEX.accent1], showValue: true, dataLabelPosition: "outEnd",
    dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk1, valAxisLabelColor: HEX.accent5, catAxisLabelFontSize: 12, valAxisHidden: true,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: false, catAxisOrientation: "maxMin",
    showTitle: true, title: "Questions per category — all passed", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  });
  txt(s, "Run: python eval/run_eval.py · sample corpus, local embeddings, extractive answers. Questions written against the sample set — re-run with the Rodic set and the panel's key.", { x: 0.6, y: 6.35, w: 12.1, h: 0.5, fontSize: 12, italic: true, color: C.accent5 });
  s.addNotes("Be candid: these questions were written against my own sample corpus, so they test the mechanics. The script reruns unchanged against the real documents.");

  // ---------------------------------------------------------------- 11 tests
  s = pres.addSlide({ masterName: "CONTENT", sectionTitle: "Variants and results" });
  s.addText("62 automated tests, security and robustness", { placeholder: "title" });
  s.addChart(pres.charts.BAR, [{ name: "Tests", labels: ["Answers, replace, follow-ups", "Variants A–D", "Chunking & OCR", "HTTP API security", "Access filter", "Amendment rule", "Config"],
    values: [19, 12, 8, 8, 7, 6, 2] }], {
    x: 0.6, y: 1.4, w: 6.0, h: 4.4, barDir: "bar", chartColors: [HEX.accent2], showValue: true, dataLabelPosition: "outEnd",
    dataLabelColor: HEX.dk1, dataLabelFontFace: "+mn-lt", dataLabelFontSize: 12, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk1, catAxisLabelFontSize: 12, valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    showLegend: false, catAxisOrientation: "maxMin", showTitle: true, title: "Tests by area (pytest, ~10 s)", titleFontFace: "+mn-lt", titleFontSize: 14, titleColor: HEX.dk1,
  });
  const robust = [
    ["Real server tests", "401 / forged token, other package's PDF and passage → 404, users can't read each other's chats"],
    ["LLM failure", "Bad key, quota or network → extractive answer with a visible note"],
    ["Indexing failure", "Status ‘failed’ with reason; replacement failure keeps old version"],
    ["Panel scenario script", "scripts/panel_scenario.py → 7 / 7 PASS against the running app"],
  ];
  robust.forEach(([h, b], i) => {
    const y = 1.45 + i * 1.2;
    card(s, 7.0, y, 5.7, 1.05);
    txt(s, h, { x: 7.2, y: y + 0.12, w: 5.3, h: 0.35, fontSize: 15, bold: true, color: C.text2 });
    txt(s, b, { x: 7.2, y: y + 0.48, w: 5.3, h: 0.5, fontSize: 12 });
  });
  s.addNotes("Tests run against the real sample PDFs including OCR. The API tests start a real server process and attack it over HTTP.");

  // ---------------------------------------------------------------- 12 close
  pres.addSection({ title: "Close" });
  s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: "Close" });
  s.addText("Assumptions and next steps", { placeholder: "title" });
  s.addText([
    { text: "Documents belong to ALL or one package; head office and admin see everything", options: { bullet: true, breakLine: true } },
    { text: "Circulars amend one named clause of one document; in force from their effective date", options: { bullet: true, breakLine: true } },
    { text: "Rank: contract > specification > quality manual > minutes/letters > plans/registers", options: { bullet: true, breakLine: true } },
    { text: "Next: load the Rodic set, rerun eval with the panel key, move to Postgres + pgvector beyond ~100k chunks", options: { bullet: true, breakLine: true } },
    { text: "Live: rdhip-document-assistant.onrender.com · demo users on the login page", options: { bullet: true } },
  ], { placeholder: "body", fontSize: 18, paraSpaceAfter: 8 });
  s.addNotes("Close on assumptions, all written in the README, and what I would do next. Offer to make a live change.");

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
