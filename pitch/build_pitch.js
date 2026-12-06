// Builds pitch/FormSaathi_Investor_Pitch.pptx (10 slides + Lean Canvas appendix).
//   NODE_PATH=<dir with node_modules/pptxgenjs> node pitch/build_pitch.js
// Figures on the slides come from the committed result files (see docs/EVALUATION_REPORT.md).
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL_DIR;
const { applyTheme } = SKILL ? require(path.join(SKILL, "scripts/apply_theme.js")) : { applyTheme: async () => {} };

const THEME = {
  name: "FormSaathi", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: { dk1: "1B2A24", lt1: "FFFFFF", dk2: "0F3D2E", lt2: "EEF3F0", accent1: "1F6F4A", accent2: "F2A93B",
            accent3: "3A8FB7", accent4: "C8553D", accent5: "7A9E87", accent6: "6B726F", hlink: "1F6F4A", folHlink: "7A9E87" },
};
const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "FormSaathi investor pitch"; pres.author = "Masooma Ali, Seerat E Zahra, Huma Taj";
const C = pres.SchemeColor;

pres.defineSlideMaster({ title: "DARK", background: { color: C.text2 } });
pres.defineSlideMaster({
  title: "CONTENT", background: { color: C.background1 },
  objects: [{ placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.3, w: 9, h: 0.85, fontSize: 34, bold: true, color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } }],
  slideNumber: { x: 9.2, y: 5.25, w: 0.5, h: 0.25, fontSize: 10, color: C.accent6, align: "right" },
});

const T = (slide, text, o) => slide.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top" }, o));
const card = (slide, x, y, w, h, fill, name) => slide.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: fill }, line: { color: fill, width: 0 }, objectName: name });
const circle = (slide, x, y, d, fill, label, name) => {
  slide.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill, width: 0 }, objectName: name });
  T(slide, label, { x, y, w: d, h: d, align: "center", valign: "middle", fontSize: 14, bold: true, color: C.background1 });
};

// ---- 1. Title
{
  const s = pres.addSlide({ masterName: "DARK" });
  T(s, "FormSaathi", { x: 0.6, y: 1.2, w: 5.2, h: 1.0, fontSize: 54, bold: true, fontFace: THEME.headFontFace, color: C.background1, valign: "middle" });
  T(s, "Know what every HEC form field wants before you type it.", { x: 0.6, y: 2.3, w: 4.9, h: 1.0, fontSize: 22, color: C.background2 });
  T(s, "Investor pitch  |  AI-4009 Generative AI  |  Pure Product", { x: 0.6, y: 4.2, w: 5.4, h: 0.3, fontSize: 12, color: C.accent5 });
  T(s, "Masooma Ali  -  Seerat E Zahra  -  Huma Taj", { x: 0.6, y: 4.55, w: 5.4, h: 0.3, fontSize: 12, color: C.accent5 });
  card(s, 6.1, 1.0, 3.4, 3.6, C.background1, "Mock panel");
  T(s, "First Name", { x: 6.35, y: 1.2, w: 2.9, h: 0.3, fontSize: 14, bold: true });
  card(s, 6.35, 1.65, 1.1, 0.32, C.accent5, "Status pill");
  T(s, "Supported", { x: 6.35, y: 1.65, w: 1.1, h: 0.32, fontSize: 12, bold: true, align: "center", valign: "middle", color: C.text2 });
  T(s, "Enter it exactly as it appears on your CNIC, POC or passport.", { x: 6.35, y: 2.15, w: 2.9, h: 0.8, fontSize: 14 });
  card(s, 6.35, 3.15, 2.9, 0.4, C.background2, "Citation chip");
  T(s, "hec_portal_field_scan:p1:168", { x: 6.35, y: 3.15, w: 2.9, h: 0.4, fontSize: 11, align: "center", valign: "middle", color: C.accent1 });
  T(s, "English / Urdu", { x: 6.35, y: 3.8, w: 2.9, h: 0.3, fontSize: 12, color: C.accent6 });
  s.addNotes("FormSaathi explains each field of the HEC degree attestation form, right where the applicant is looking, with the source cited. About 30 seconds: say who we are and what it does.");
}

// ---- 2. Problem
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("The rules are buried in PDFs", { placeholder: "title" });
  const stats = [["42", "form fields to fill in, across four steps"], ["15", "source documents: web pages and manuals"], ["100", "pages in the longest manual"]];
  stats.forEach(([n, label], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.5, 2.85, 2.1, C.background2, `Stat card ${i + 1}`);
    T(s, n, { x: x + 0.25, y: 1.6, w: 2.4, h: 1.1, fontSize: 60, bold: true, fontFace: THEME.headFontFace, color: C.accent1, valign: "middle" });
    T(s, label, { x: x + 0.25, y: 2.75, w: 2.4, h: 0.7, fontSize: 14 });
  });
  T(s, "Applicants guess. HEC's own manual warns that incorrect or unreadable uploads \"may result in objection and delay\" in attestation.", { x: 0.5, y: 3.95, w: 9, h: 0.9, fontSize: 18 });
  s.addNotes("Attestation matters for jobs and study abroad. The guidance exists, but it is spread over many long documents, so people guess at fields. A mismatch can mean an objection or delay, which the manual itself says.");
}

// ---- 3. Solution + demo
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("The answer, beside the field", { placeholder: "title" });
  s.addImage({ path: path.join(__dirname, "panel.png"), x: 0.5, y: 1.45, w: 4.1, h: 2.85, altText: "FormSaathi side panel on the live HEC form: First Name, Supported, Urdu explanation, citation chip", objectName: "Real panel" });
  T(s, "Real panel on the live HEC portal", { x: 0.5, y: 4.4, w: 4.1, h: 0.3, fontSize: 12, color: C.accent6 });
  const items = [["1", "Cited from HEC's own documents"], ["2", "English and Urdu"], ["3", "Says \"not documented\" instead of guessing"], ["4", "Never reads what you type, never submits"]];
  items.forEach(([n, text], i) => {
    const y = 1.5 + i * 0.85;
    circle(s, 5.1, y, 0.5, C.accent1, n, `Number ${n}`);
    T(s, text, { x: 5.8, y, w: 3.7, h: 0.5, fontSize: 16, valign: "middle" });
  });
  s.addNotes("Live demo: focus Profile Picture, then the Urdu toggle. Then a field we do not cover, which says not documented. Failure cases to show: a rate limit (the panel shows the HEC text with an AI busy notice) and the stale-cache bug we found in pilot testing and fixed.");
}

// ---- 4. How it works and results
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Grounded, then checked", { placeholder: "title" });
  const steps = ["Retrieve the closest manual passages", "Gate: stop if the match is weak", "Write from those passages only", "Validate every citation"];
  steps.forEach((t, i) => {
    const y = 1.4 + i * 0.85;
    card(s, 0.5, y, 4.1, 0.7, i % 2 ? C.background2 : C.background2, `Step ${i + 1}`);
    circle(s, 0.6, y + 0.1, 0.5, C.accent1, String(i + 1), `Step number ${i + 1}`);
    T(s, t, { x: 1.25, y, w: 3.25, h: 0.7, fontSize: 14, valign: "middle" });
  });
  s.addChart(pres.charts.BAR, [
    { name: "FormSaathi (retrieval + gate)", labels: ["Status accuracy", "Hallucination rate"], values: [89.2, 1.4] },
    { name: "Same model, no retrieval", labels: ["Status accuracy", "Hallucination rate"], values: [70.3, 10.8] },
  ], {
    x: 4.9, y: 1.3, w: 4.7, h: 3.2, barDir: "col", barGrouping: "clustered", chartColors: ["1F6F4A", "C8553D"],
    showTitle: true, title: "74 questions, percent", titleFontSize: 12, titleColor: "1B2A24",
    showValue: true, dataLabelFormatCode: "0.0", dataLabelFontSize: 12, dataLabelPosition: "outEnd",
    catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, valAxisMaxVal: 100, valAxisMinVal: 0, valGridLine: { color: "DDE5E0", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: true, legendPos: "b", legendFontSize: 11,
  });
  T(s, "Two independent raters: groundedness 1.86 out of 2.", { x: 4.9, y: 4.65, w: 4.7, h: 0.4, fontSize: 14, bold: true, color: C.accent1 });
  s.addNotes("Retrieval finds the passages, a confidence gate refuses weak matches, the model must answer from those passages, and any citation not in the retrieved set is rejected. On 74 questions this gives 89.2 percent status accuracy and 1.4 percent hallucination, against 70.3 and 10.8 percent for the same model with no retrieval. Two human raters scored groundedness 1.86 of 2. The test sets are small and we say so in the evaluation report.");
}

// ---- 5. Market
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Who needs it", { placeholder: "title" });
  const segs = [["Graduates", "Applying for jobs, scholarships or study abroad that need an attested degree."], ["Overseas Pakistanis", "Dual nationals face extra choices: nationality, courier and regional centre."], ["Service centres and university offices", "Staff who help many applicants and answer the same field questions again and again."]];
  segs.forEach(([h, d], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.45, 2.85, 2.6, C.background2, `Segment ${i + 1}`);
    circle(s, x + 0.25, 1.65, 0.55, C.accent1, String(i + 1), `Segment number ${i + 1}`);
    T(s, h, { x: x + 0.25, y: 2.4, w: 2.4, h: 0.55, fontSize: 18, bold: true, color: C.text2 });
    T(s, d, { x: x + 0.25, y: 3.0, w: 2.4, h: 0.95, fontSize: 14 });
  });
  T(s, "Market size: to be sourced from HEC attestation statistics before presenting; we have not estimated it.", { x: 0.5, y: 4.35, w: 9, h: 0.5, fontSize: 14, color: C.accent6 });
  s.addNotes("Be explicit that the market figure still has to come from HEC statistics. We start with the applicant, and the intermediaries who serve many applicants are the paying segment.");
}

// ---- 6. Business model
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("How we make money", { placeholder: "title" });
  const cols = [["Applicants", "Free", "The extension and the companion site cost the user nothing. This is how we grow and build trust.", C.accent1],
                ["Institutions", "Licence", "Universities, career offices and attestation service centres pay per year for support tools, usage reports and a branded panel.", C.accent3],
                ["HEC portal", "Integration", "A supported API so explanations ship inside the official portal, with HEC reviewing the wording.", C.accent2]];
  cols.forEach(([who, tag, d, col], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.45, 2.85, 2.9, C.background2, `Model ${i + 1}`);
    card(s, x + 0.25, 1.65, 1.5, 0.38, col, `Tag ${i + 1}`);
    T(s, tag, { x: x + 0.25, y: 1.65, w: 1.5, h: 0.38, fontSize: 13, bold: true, align: "center", valign: "middle", color: i === 2 ? C.text2 : C.background1 });
    T(s, who, { x: x + 0.25, y: 2.2, w: 2.4, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
    T(s, d, { x: x + 0.25, y: 2.7, w: 2.4, h: 1.5, fontSize: 14 });
  });
  T(s, "Proposed model; prices are not set and have not been tested with customers.", { x: 0.5, y: 4.55, w: 9, h: 0.35, fontSize: 14, color: C.accent6 });
  s.addNotes("This is a proposal, not validated. The first step is pilots with a university office and a service centre to learn what they would pay for.");
}

// ---- 7. Running costs
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Running costs are small", { placeholder: "title" });
  const stats = [["$0.0009", "per answer written by the model (mean over 143 requests)"], ["$0", "for answers served from the cache: about half of pilot requests"], ["$0.04", "per applicant at most: 42 fields, none cached"], ["$390", "for 10,000 applicants, same worst case"]];
  stats.forEach(([n, label], i) => {
    const x = 0.5 + (i % 2) * 4.6, y = 1.4 + Math.floor(i / 2) * 1.55;
    card(s, x, y, 4.4, 1.4, C.background2, `Cost card ${i + 1}`);
    T(s, n, { x: x + 0.2, y: y + 0.1, w: 2.2, h: 1.2, fontSize: 30, bold: true, fontFace: THEME.headFontFace, color: C.accent1, valign: "middle" });
    T(s, label, { x: x + 2.5, y: y + 0.1, w: 1.8, h: 1.2, fontSize: 13, valign: "middle" });
  });
  T(s, "Not counted: always-on hosting (an estimate of $10 to $20 a month) and the paid model tier we need beyond the free 15 requests per minute.", { x: 0.5, y: 4.6, w: 9, h: 0.6, fontSize: 13, color: C.accent6 });
  s.addNotes("Cost per request comes from our own request log: development and pilot traffic, not production load. The worst case assumes no caching. Hosting is an estimate. The free model tier limits us to 15 requests per minute, which is a real constraint we hit during testing.");
}

// ---- 8. Competition
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Where we sit", { placeholder: "title" });
  const head = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: "0F3D2E" }, align: "center", fontSize: 13 } });
  const cell = (t, o = {}) => ({ text: t, options: Object.assign({ align: "center", fontSize: 14 }, o) });
  const yes = cell("Yes", { color: "1F6F4A", bold: true }), no = cell("No", { color: "6B726F" });
  const rows = [
    [head("Option"), head("At the field"), head("Cites HEC sources"), head("Urdu"), head("Free")],
    [cell("HEC manuals and helpline", { align: "left" }), no, cell("Is the source", { color: "6B726F" }), cell("Partly", { color: "6B726F" }), yes],
    [cell("Agents and typing centres", { align: "left" }), cell("Human", { color: "6B726F" }), no, yes, no],
    [cell("General chatbots", { align: "left" }), no, no, yes, cell("Varies", { color: "6B726F" })],
    [cell("FormSaathi", { align: "left", bold: true, color: "0F3D2E" }), yes, yes, yes, yes],
  ];
  s.addTable(rows, { x: 0.5, y: 1.4, w: 9, colW: [3.0, 1.5, 1.9, 1.3, 1.3], rowH: 0.52, border: { type: "solid", color: "DDE5E0", pt: 1 }, fill: { color: "FFFFFF" }, color: "1B2A24", valign: "middle" });
  T(s, "A general model with no retrieval invented an answer for about 1 field in 9 in our test (10.8%). Qualitative comparison by the team.", { x: 0.5, y: 4.3, w: 9, h: 0.7, fontSize: 14, color: C.accent6 });
  s.addNotes("Competition is mostly existing habits: read the manual, call the helpline, or pay someone. General chatbots answer fluently but are not tied to HEC's documents; our baseline shows the same model with no retrieval made things up 10.8 percent of the time. The table is our own qualitative judgement.");
}

// ---- 9. Team
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("The team", { placeholder: "title" });
  const team = [["Masooma Ali", "23i-0623", "Chrome extension, rule compiler"], ["Seerat E Zahra", "23i-0640", "Document ingestion, retrieval, evaluation"], ["Huma Taj", "23i-0743", "Backend, deployment and CI, companion site"]];
  team.forEach(([n, id, role], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.45, 2.85, 2.5, C.background2, `Member ${i + 1}`);
    circle(s, x + 0.25, 1.65, 0.75, C.accent1, n.split(" ").map((w) => w[0]).slice(0, 2).join(""), `Initials ${i + 1}`);
    T(s, n, { x: x + 0.25, y: 2.55, w: 2.4, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
    T(s, id, { x: x + 0.25, y: 2.95, w: 2.4, h: 0.3, fontSize: 12, color: C.accent6 });
    T(s, role, { x: x + 0.25, y: 3.3, w: 2.4, h: 0.6, fontSize: 14 });
  });
  T(s, "FAST-NUCES. All three built, tested and evaluated the system, and each presents and answers questions on their part.", { x: 0.5, y: 4.3, w: 9, h: 0.7, fontSize: 14 });
  s.addNotes("Roles follow the repository's folder ownership. Each member explains their own code in the viva.");
}

// ---- 10. Ask
{
  const s = pres.addSlide({ masterName: "DARK" });
  T(s, "The ask", { x: 0.6, y: 0.4, w: 8.8, h: 0.8, fontSize: 34, bold: true, fontFace: THEME.headFontFace, color: C.background1, valign: "middle" });
  T(s, "US$10,000 over 12 months", { x: 0.6, y: 1.25, w: 8.8, h: 0.6, fontSize: 28, bold: true, color: C.accent2, valign: "middle" });
  const uses = [["30%", "Always-on hosting and a paid model tier, so answers never wait on a rate limit"], ["30%", "Test sets of 100+ per component and verification of every portal step"], ["25%", "Chrome Web Store release, Urdu review, and pilots with two institutions"], ["15%", "Written permission and review from HEC for the source material"]];
  uses.forEach(([p, t], i) => {
    const y = 2.1 + i * 0.7;
    T(s, p, { x: 0.6, y, w: 1.0, h: 0.55, fontSize: 24, bold: true, color: C.accent2, valign: "middle" });
    T(s, t, { x: 1.7, y, w: 7.7, h: 0.55, fontSize: 16, color: C.background1, valign: "middle" });
  });
  T(s, "Illustrative figures: the team sets the amount and split before presenting.", { x: 0.6, y: 5.0, w: 8.8, h: 0.3, fontSize: 12, color: C.accent5 });
  s.addNotes("The amount and split are illustrative; confirm them as a team. What matters is what the money buys: reliability, trust through bigger evaluations, distribution, and HEC's blessing.");
}

// ---- 11. Appendix: Lean Canvas
{
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText("Appendix: Lean Canvas", { placeholder: "title" });
  const box = (x, y, w, h, title, body) => {
    card(s, x, y, w, h, C.background2, `Canvas ${title}`);
    T(s, title, { x: x + 0.1, y: y + 0.07, w: w - 0.2, h: 0.22, fontSize: 10, bold: true, color: C.accent1 });
    T(s, body, { x: x + 0.1, y: y + 0.32, w: w - 0.2, h: h - 0.38, fontSize: 10 });
  };
  const g = 0.05, x0 = 0.5, y0 = 1.25;
  const W = [1.7, 1.65, 1.65, 1.9, 1.9];
  const X = W.map((_, i) => x0 + W.slice(0, i).reduce((a, b) => a + b, 0) + i * g);
  box(X[0], y0, W[0], 2.7, "PROBLEM", "Rules are buried in long PDFs\nApplicants guess at fields\nErrors cause objections and delay\n\nAlternatives: manuals, helpline, agents");
  box(X[1], y0, W[1], 1.3, "SOLUTION", "Panel beside the field on the live form\nCited answers, English and Urdu\nRefuses to guess");
  box(X[1], y0 + 1.35, W[1], 1.35, "KEY METRICS", "Status accuracy 89%\nHallucination 1.4%\nCache hit rate\nRejections (to measure)");
  box(X[2], y0, W[2], 2.7, "UNIQUE VALUE", "The HEC form explained at the field, with the source, in Urdu.\n\nA guide that says so when it does not know.");
  box(X[3], y0, W[3], 1.3, "UNFAIR ADVANTAGE", "Indexed HEC corpus\nField-level knowledge of 42 fields\nEvaluation harness");
  box(X[3], y0 + 1.35, W[3], 1.35, "CHANNELS", "Chrome Web Store\nUniversity offices\nWord of mouth\nHEC link");
  box(X[4], y0, W[4], 2.7, "CUSTOMERS", "Graduates needing attestation\nOverseas Pakistanis\nService centres\nUniversity offices\n\nEarly adopters: first-time applicants");
  box(X[0], y0 + 2.75, 4.5, 1.1, "COST STRUCTURE", "Model: $0.0009 per answer; $0 when cached\nHosting (estimate $10 to $20 a month), database\nUpkeep when HEC changes its portal");
  box(X[0] + 4.55, y0 + 2.75, 4.4, 1.1, "REVENUE STREAMS", "Free for applicants\nInstitution licences (to validate)\nHEC integration or partnership (to validate)");
  s.addNotes("Appendix slide required by the assignment: the updated Lean Canvas. Figures come from the evaluation report; revenue streams and costs marked as estimates or to validate are not yet tested.");
}

(async () => {
  const out = path.join(__dirname, "FormSaathi_Investor_Pitch.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("wrote", out);
})();
