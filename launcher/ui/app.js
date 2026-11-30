// Atlas launcher screens. Plain JavaScript: hash routing, every dynamic text escaped, typed values kept across
// re-renders, nothing re-rendered while an input has focus, failed tasks never retried automatically.
"use strict";
const TOKEN = document.querySelector('meta[name="launcher-token"]').content;
const S = { status: null, task: null, view: "new", form: {}, error: "", busy: false, result: null };

const esc = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = (sel) => document.querySelector(sel);
const KIND = { condition: "Condition", related_condition: "Related condition", anatomy: "Body part" };

async function api(path, body) {
  const opt = { headers: { "X-Launcher-Token": TOKEN, "Content-Type": "application/json" } };
  if (body !== undefined) { opt.method = "POST"; opt.body = JSON.stringify(body); }
  const r = await fetch("/api/" + path, opt);
  const data = await r.json().catch(() => ({ error: "No answer from the launcher. Is it still running?" }));
  if (!r.ok) throw new Error(data.error || "The launcher refused the request.");
  return data;
}

async function run(name, body) {
  S.busy = true; S.error = ""; render();
  try {
    await api(name, body);
    for (;;) {
      await new Promise((res) => setTimeout(res, 700));
      const t = await api("task");
      if (t.state === "done") { S.busy = false; return t.result; }
      if (t.state === "failed") throw new Error(t.error);
    }
  } catch (e) {
    S.busy = false; S.error = e.message; render(); throw e;
  }
}

async function refresh() {
  try { S.status = await api("status"); S.error = S.error || ""; }
  catch (e) { S.error = e.message; }
  render();
}

function keep() {
  document.querySelectorAll("[data-f]").forEach((el) => { S.form[el.dataset.f] = el.value; });
}
function val(k, d) { return S.form[k] != null ? S.form[k] : (d == null ? "" : d); }

function statusLine(ok, text) {
  const cls = ok === true ? "success" : ok === false ? "danger" : "warning";
  return `<span class="cn-status cn-status--${cls}"><span class="cn-dot cn-dot--${cls}"></span>${esc(text)}</span>`;
}

function errorBox() {
  if (!S.error) return "";
  return `<div class="cn-callout cn-callout--warning" role="alert"><span>${esc(S.error)}</span></div>
    <details class="cn-details"><summary>Show technical log</summary><pre class="cn-log" id="log">Loading…</pre></details>`;
}

// ---- Connect ----------------------------------------------------------------------------------------------------
function viewConnect() {
  const st = S.status || { settings: {} };
  const s = st.settings || {};
  return `<div><p class="cn-eyebrow">Connect</p><h1 class="cn-h1">Connect the model and GitHub</h1>
    <p class="cn-lede">The launcher asks a language model to propose a new section, then opens one pull request on GitHub.
    Keys are kept in this computer's keychain and never shown again.</p></div>
    ${errorBox()}
    <section class="cn-card"><h2 class="cn-h2">Language model</h2>
      <div class="cn-field"><label class="cn-label" for="mu">Model server address</label>
        <input class="cn-input" id="mu" data-f="model_url" value="${esc(val("model_url", s.model_url))}" placeholder="e.g. http://localhost:1234/v1">
        <span class="cn-help">Any OpenAI-compatible server: a local model server on this computer, or a hosted one.</span></div>
      <div class="cn-field"><label class="cn-label" for="mn">Model name</label>
        <input class="cn-input" id="mn" data-f="model_name" value="${esc(val("model_name", s.model_name))}" placeholder="the model id as the server lists it"></div>
      <div class="cn-field"><label class="cn-label" for="mk">Model key (only if the server asks for one)</label>
        <input class="cn-input" id="mk" type="password" data-f="model_key" value="${esc(val("model_key"))}" placeholder="${st.model_key ? "saved" : "none"}"></div>
    </section>
    <section class="cn-card"><h2 class="cn-h2">GitHub</h2>
      <div class="cn-field"><label class="cn-label" for="rp">Repository</label>
        <input class="cn-input" id="rp" data-f="repo" value="${esc(val("repo", s.repo))}" placeholder="owner/name"></div>
      <div class="cn-field"><label class="cn-label" for="gk">GitHub key</label>
        <input class="cn-input" id="gk" type="password" data-f="github_key" value="${esc(val("github_key"))}" placeholder="${st.github_key ? "saved" : "paste the key here"}">
        <span class="cn-help">A fine-grained key for this repository only, with Contents and Pull requests set to Read and write.</span></div>
      <a class="cn-btn cn-btn--secondary" href="https://github.com/settings/personal-access-tokens/new" target="_blank" rel="noopener">Create a key on GitHub</a>
    </section>
    <div style="display:flex;gap:8px;flex-wrap:wrap">
      <button class="cn-btn cn-btn--primary" id="save" ${S.busy ? "disabled" : ""}>Save and check</button>
    </div>
    ${S.result && S.result.kind === "connections" ? `<section class="cn-card"><h2 class="cn-h2">Check</h2>
      <p>${statusLine(S.result.model === "ok", S.result.model === "ok" ? "Model answers" : S.result.model)}</p>
      <p>${statusLine(S.result.github === "ok", S.result.github === "ok" ? "GitHub repository reachable" : S.result.github)}</p></section>` : ""}`;
}

async function saveConnect() {
  keep();
  const body = { model_url: S.form.model_url || "", model_name: S.form.model_name || "", repo: S.form.repo || "",
                 github_key: S.form.github_key || "", model_key: S.form.model_key || "" };
  try {
    await run("settings", body);
    S.form.github_key = ""; S.form.model_key = "";
    const res = await run("check-connections", {});
    S.result = { kind: "connections", ...res };
  } catch (e) { /* shown */ }
  await refresh();
}

// ---- New section: step 1 Topic, step 5 First build -------------------------------------------------------------
function stepRow(n, title, note, state) {
  if (state === "done") return `<li class="cn-step"><svg class="cn-icon-done" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"></path></svg><span class="cn-step-text"><strong>${esc(title)}</strong><span class="cn-step-note"> · ${esc(note)}</span></span></li>`;
  if (state === "current") return `<li class="cn-step cn-card--current"><span class="cn-step-num">${n}</span><span class="cn-step-text"><strong>${esc(title)}</strong><span class="cn-step-note"> · ${esc(note)}</span></span></li>`;
  return `<li class="cn-step cn-step--todo"><span class="cn-ring"></span><span class="cn-step-text"><strong>${esc(title)}</strong> · ${esc(note)}</span></li>`;
}

function checksTable(p) {
  const rows = (p.checks || []).map((c) => {
    const ok = c.status === "exact" ? true : c.blocks ? false : null;
    return `<tr><td>${esc(c.item)}</td><td>${statusLine(ok, c.status)}</td><td>${esc(c.note)}</td></tr>`;
  }).join("");
  return `<div class="cn-table-wrap"><table class="cn-table"><thead><tr><th>Item</th><th>Check</th><th>What it means</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}

function proposalForm(p) {
  const f = (k, label, v, help) => `<div class="cn-field"><label class="cn-label" for="p-${k}">${esc(label)}</label>
    <input class="cn-input" id="p-${k}" data-f="p.${k}" value="${esc(val("p." + k, v))}">${help ? `<span class="cn-help">${esc(help)}</span>` : ""}</div>`;
  const related = (p.related || []).map((r, i) => `<tr><td><input class="cn-input" data-f="p.related.${i}.name" value="${esc(val(`p.related.${i}.name`, r.name))}" aria-label="Name"></td>
      <td><input class="cn-input" data-f="p.related.${i}.code" value="${esc(val(`p.related.${i}.code`, r.code))}" aria-label="Code"></td>
      <td>${esc(KIND[r.kind] || r.kind)}</td></tr>`).join("");
  return `<section class="cn-card"><h2 class="cn-h2">Review the proposal</h2>
      ${f("title", "Site title", p.title)}${f("tagline", "Tagline", p.tagline)}${f("subject", "Subject (short)", p.subject)}
      ${f("central.name", "Central record", p.central.name)}${f("central.code", "Its standard code", p.central.code, "MONDO, HP or UBERON; checked in the Ontology Lookup Service.")}
      ${f("trials_query", "ClinicalTrials.gov search", p.trials_query)}${f("paper_terms", "Paper title terms (comma-separated)", (p.paper_terms || []).join(", "))}
      ${f("urgent_care.text", "When to seek urgent care", p.urgent_care.text, "Plain words from a public-health page; leave empty only if the topic is not a medical condition.")}
      ${f("urgent_care.source_url", "Its source page", p.urgent_care.source_url)}
      <h3 class="cn-h3">Related records</h3>
      <div class="cn-table-wrap"><table class="cn-table"><thead><tr><th>Name</th><th>Code</th><th>Kind</th></tr></thead><tbody>${related}</tbody></table></div>
      <div><button class="cn-btn cn-btn--secondary" id="recheck" ${S.busy ? "disabled" : ""}>Check codes again</button></div>
    </section>
    <section class="cn-card"><h2 class="cn-h2">Checks</h2>${checksTable(p)}</section>`;
}

function editedProposal(p) {
  keep();
  const q = JSON.parse(JSON.stringify(p));
  const g = (k, d) => (S.form["p." + k] != null ? S.form["p." + k] : d);
  q.title = g("title", q.title); q.tagline = g("tagline", q.tagline); q.subject = g("subject", q.subject);
  q.central.name = g("central.name", q.central.name); q.central.code = g("central.code", q.central.code);
  q.trials_query = g("trials_query", q.trials_query);
  q.paper_terms = String(g("paper_terms", (q.paper_terms || []).join(", "))).split(",").map((t) => t.trim()).filter(Boolean);
  q.urgent_care.text = g("urgent_care.text", q.urgent_care.text); q.urgent_care.source_url = g("urgent_care.source_url", q.urgent_care.source_url);
  (q.related || []).forEach((r, i) => { r.name = g(`related.${i}.name`, r.name); r.code = g(`related.${i}.code`, r.code); });
  return q;
}

function viewNew() {
  const p = S.status && S.status.proposal;
  const built = S.result && S.result.kind === "build";
  const steps = `<ol class="cn-steps">
    ${stepRow(1, "Topic", p ? `${p.title}: ${p.ready ? "checks passed" : "checks need attention"}` : "name the topic; the model proposes the section", p && p.ready ? "done" : "current")}
    ${stepRow(2, "First build", built ? "pull request opened" : "one pull request; tick Ship it to switch the section on", built ? "done" : p && p.ready ? "current" : "todo")}
  </ol>`;
  const topic = `<section class="cn-card"><h2 class="cn-h2">Topic</h2>
      <div class="cn-field"><label class="cn-label" for="tp">Topic</label><input class="cn-input" id="tp" data-f="topic" value="${esc(val("topic"))}" placeholder="e.g. visceral fat"></div>
      <div class="cn-field"><label class="cn-label" for="cd">Standard code, if you know it</label><input class="cn-input" id="cd" data-f="code" value="${esc(val("code"))}" placeholder="e.g. UBERON:0035818"></div>
      <div class="cn-field"><label class="cn-label" for="sid">Section address</label><input class="cn-input" id="sid" data-f="section_id" value="${esc(val("section_id"))}" placeholder="e.g. visceral-fat (the part after the site address)"></div>
      <div><button class="cn-btn ${p ? "cn-btn--secondary" : "cn-btn--primary"}" id="propose" ${S.busy ? "disabled" : ""}>${S.busy ? "Working…" : p ? "Propose again" : "Propose the section"}</button></div>
    </section>`;
  const build = p ? `<section class="cn-card ${p.ready && !built ? "cn-card--decision" : ""}"><h2 class="cn-h2">First build</h2>
      ${built ? `<p>${statusLine(true, "Pull request opened")}: <a href="${esc(S.result.url)}" target="_blank" rel="noopener">${esc(S.result.url)}</a></p>
        <p class="cn-help">Tick Ship it on that page. The section goes live on the next deploy, and its nightly checks, drafts and backfill start the next night.</p>`
      : p.ready ? `<p>Creates the section's settings, its evidence fields, ${esc((p.related || []).filter((r) => r.code).length + 1)} starter records and switches it on in the hub, as one pull request.</p>
        <button class="cn-btn cn-btn--primary" id="build" ${S.busy ? "disabled" : ""}>Create the pull request</button>`
      : `<p>${statusLine(false, "Blocked")}: fix the checks marked in red above, then check the codes again.</p>`}
    </section>` : "";
  return `<div><p class="cn-eyebrow">New section</p><h1 class="cn-h1">Add a section to the hub</h1>
    <p class="cn-lede">Name a topic. The launcher proposes its settings and starter records, checks every standard code, and opens one pull request.</p></div>
    ${errorBox()}${steps}${topic}${p ? proposalForm(p) : ""}${build}`;
}

// ---- Sections (control page) -------------------------------------------------------------------------------------
function viewSections() {
  const c = S.status && S.status.control;
  if (!c) return `<div><p class="cn-eyebrow">Sections</p><h1 class="cn-h1">Sections</h1></div>${errorBox()}
    <section class="cn-card"><p>Connect GitHub first to see the sections. <a href="#connect">Connect</a></p></section>`;
  const rows = c.sections.map((s) => `<tr><td><strong>${esc(s.id)}</strong></td>
      <td>${statusLine(s.enabled ? true : null, s.enabled ? "On" : "Off")}</td>
      <td class="cn-num">${s.records == null ? "not read" : esc(s.records)}</td>
      <td>${s.reviews.length ? s.reviews.map((r) => `<a href="${esc(r.url)}" target="_blank" rel="noopener">#${esc(r.number)}</a>`).join(" ") : "none"}</td></tr>`).join("");
  const n = c.nightly;
  return `<div><p class="cn-eyebrow">Sections</p><h1 class="cn-h1">Sections</h1>
    <p class="cn-lede">Every section of the hub, its records and the reviews waiting for you.</p></div>${errorBox()}
    <div class="cn-grid">
      <section class="cn-card"><p class="cn-eyebrow">Live</p><p class="cn-h3">${esc(c.sections.filter((s) => s.enabled).length)} sections on</p></section>
      <section class="cn-card"><p class="cn-eyebrow">Last nightly run</p><p>${n ? `${statusLine(n.result === "success" ? true : n.result === "failure" ? false : null, n.result)} <a href="${esc(n.url)}" target="_blank" rel="noopener">${esc((n.when || "").replace("T", " ").slice(0, 16))} UTC</a>` : "none yet"}</p></section>
      <section class="cn-card"><p class="cn-eyebrow">Waiting for you</p><p class="cn-h3">${esc(c.sections.reduce((a, s) => a + s.reviews.length, 0))} reviews</p></section>
    </div>
    <div class="cn-table-wrap"><table class="cn-table"><thead><tr><th>Section</th><th>State</th><th>Records</th><th>Open reviews</th></tr></thead><tbody>${rows}</tbody></table></div>
    ${c.errors.length ? `<details class="cn-details"><summary>Some parts could not be read</summary><pre class="cn-log">${esc(c.errors.join("\n"))}</pre></details>` : ""}`;
}

// ---- shell ---------------------------------------------------------------------------------------------------------
function render() {
  keep();
  S.view = (location.hash || "#new").slice(1);
  if (!["new", "sections", "connect"].includes(S.view)) S.view = "new";
  document.querySelectorAll("[data-nav]").forEach((a) => { if (a.dataset.nav === S.view) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  const st = S.status;
  $("#nav-connect").textContent = st ? (st.github_key && st.settings.repo && st.settings.model_url ? "Done" : "To do") : "";
  $("#main").innerHTML = S.view === "connect" ? viewConnect() : S.view === "sections" ? viewSections() : viewNew();
  S.rendered = true;
  bind();
  if (S.error && $("#log")) api("log").then((l) => { if ($("#log")) $("#log").textContent = l.lines.join("\n"); }).catch(() => {});
}

function bind() {
  const on = (id, fn) => { const el = $("#" + id); if (el) el.addEventListener("click", fn); };
  on("save", saveConnect);
  on("propose", async () => { keep(); S.result = null; try { await run("propose", { topic: S.form.topic, code: S.form.code, section_id: S.form.section_id }); Object.keys(S.form).filter((k) => k.startsWith("p.")).forEach((k) => delete S.form[k]); } catch (e) { /* shown */ } refresh(); });
  on("recheck", async () => { const q = editedProposal(S.status.proposal); try { await run("check", { proposal: q }); } catch (e) { /* shown */ } refresh(); });
  on("build", async () => { try { const r = await run("build", {}); S.result = { kind: "build", ...r }; } catch (e) { /* shown */ } refresh(); });
}

window.addEventListener("hashchange", () => { S.error = ""; render(); });
refresh();
