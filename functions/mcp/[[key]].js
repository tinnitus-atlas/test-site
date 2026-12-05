// Hosted AI connector: the Model Context Protocol (MCP) over the web, read-only, for any AI app that supports
// connectors. Address: /mcp/<key> (or /mcp with "Authorization: Bearer <key>"). It answers from the site's own
// published data (the same files as /api/v1/), so it can never show anything that is not already public and approved.
// Keys: functions/_connector_keys.js holds SHA-256 hashes; a key that is not listed gets 401.
import KEYS from "../_connector_keys.js";

const SERVER = { name: "knowledge-graph", version: "1.0.0" };
const VERSIONS = ["2025-06-18", "2025-03-26", "2024-11-05"];
const MAX_TEXT = 120000;
const CACHE_MS = 10 * 60 * 1000;
const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
  "Access-Control-Allow-Headers": "Authorization, Content-Type, Accept, Mcp-Session-Id, MCP-Protocol-Version",
  "Access-Control-Expose-Headers": "Mcp-Session-Id",
};

const TOOLS = [
  { name: "list_sections", description: "List the sections (topics) of this atlas with their record counts.",
    inputSchema: { type: "object", properties: {} } },
  { name: "list_kinds", description: "List the kinds of records (for example intervention, trial, paper) and how many of each exist, optionally in one section.",
    inputSchema: { type: "object", properties: { section: { type: "string" } } } },
  { name: "search_records", description: "Search records by words in their name or summary, across all sections or in one. Optionally limit to one kind.",
    inputSchema: { type: "object", properties: { query: { type: "string" }, kind: { type: "string" }, section: { type: "string" },
      limit: { type: "integer", minimum: 1, maximum: 50 } }, required: ["query"] } },
  { name: "filter_records", description: "Find records by any field. 'where' maps a field path (dots for nested fields, for example facts.phase, evidence.subgroups, codes) to text the field must contain (case-insensitive; any list item counts), to \"=text\" for an exact value, or to \"*\" for 'has this field'. Combine with kind and section. Use it to compare across sections and to find records sharing a property.",
    inputSchema: { type: "object", properties: { where: { type: "object", additionalProperties: { type: "string" } }, kind: { type: "string" },
      section: { type: "string" }, limit: { type: "integer", minimum: 1, maximum: 100 } }, required: ["where"] } },
  { name: "get_record", description: "Get one record in full, with its sourced relationships, quotes, evidence and sources. Accepts the record id.",
    inputSchema: { type: "object", properties: { id: { type: "string" } }, required: ["id"] } },
  { name: "related_records", description: "List records linked to or from a record, with the relationship and its evidence level, including links into other sections.",
    inputSchema: { type: "object", properties: { id: { type: "string" } }, required: ["id"] } },
];

let cache = null;

async function sha256(text) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(d)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function keyFrom(request, params) {
  const p = params && params.key;
  const inPath = Array.isArray(p) ? p[0] : p;
  if (inPath) return inPath;
  const auth = request.headers.get("Authorization") || "";
  return auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
}

async function allowed(key, keys) {
  if (!key || key.length < 20 || key.length > 200) return false;
  const h = await sha256(key);
  return keys.some((k) => k && k.hash === h);
}

async function readJson(env, base, path) {
  const r = await env.ASSETS.fetch(new URL(path, base));
  return r.ok ? r.json() : null;
}

// Every section's records, tagged with the section; a single-topic site is one section, "main".
async function load(env, base, now = Date.now()) {
  if (cache && now - cache.at < CACHE_MS) return cache;
  const hub = await readJson(env, base, "/hub/sections.json");
  const sections = hub && Array.isArray(hub.sections)
    ? hub.sections.map((s) => ({ id: s.id, title: s.title, url: s.url, records: `/${s.id}/api/v1/records.json` }))
    : [{ id: "main", title: "", url: "/", records: "/api/v1/records.json" }];
  const records = [], byId = new Map(), out = [];
  let attribution = "";
  for (const s of sections) {
    const payload = await readJson(env, base, s.records);
    if (!payload) continue;
    attribution = attribution || payload.attribution || "";
    const list = payload.records || [];
    for (const r of list) {
      const rec = Object.assign({ section: s.id }, r);
      records.push(rec);
      if (!byId.has(rec.id)) byId.set(rec.id, rec);
    }
    out.push({ id: s.id, title: s.title || payload.title || s.id, url: s.url, records: list.length });
  }
  cache = { at: now, sections: out, records, byId, attribution };
  return cache;
}

function brief(r) {
  return { id: r.id, name: r.name, kind: r.kind, section: r.section, tldr: r.tldr, url: r.url, asOf: r.asOf };
}

function valuesAt(obj, path) {
  let cur = [obj];
  for (const part of path.split(".")) {
    const next = [];
    for (const c of cur) {
      if (c == null) continue;
      const v = Array.isArray(c) ? c.flatMap((x) => (x && typeof x === "object" ? [x[part]] : [])) : c[part];
      if (v === undefined) continue;
      if (Array.isArray(v)) next.push(...v); else next.push(v);
    }
    cur = next;
  }
  return cur.filter((v) => v !== undefined && v !== null && v !== "");
}

function matches(values, want) {
  if (want === "*") return values.length > 0;
  if (String(want).startsWith("=")) {
    const exact = String(want).slice(1).toLowerCase();
    return values.some((v) => typeof v !== "object" && String(v).toLowerCase() === exact);
  }
  const w = String(want).toLowerCase();
  return values.some((v) => (typeof v === "object" ? JSON.stringify(v) : String(v)).toLowerCase().includes(w));
}

function inScope(r, a) {
  return (!a.kind || r.kind === a.kind) && (!a.section || r.section === a.section);
}

function runTool(data, name, a) {
  a = a || {};
  if (name === "list_sections") return data.sections;
  if (name === "list_kinds") {
    const counts = {};
    for (const r of data.records) if (inScope(r, { section: a.section })) counts[r.kind] = (counts[r.kind] || 0) + 1;
    return counts;
  }
  if (name === "search_records") {
    const q = String(a.query || "").toLowerCase().trim();
    if (!q) throw new Error("query is required");
    const words = q.split(/\s+/);
    const limit = Math.min(Math.max(parseInt(a.limit || 10, 10) || 10, 1), 50);
    const scored = [];
    for (const r of data.records) {
      if (!inScope(r, a)) continue;
      const hay = `${r.name || ""} ${r.tldr || ""}`.toLowerCase();
      let score = words.reduce((n, w) => n + hay.split(w).length - 1, 0);
      if ((r.name || "").toLowerCase().includes(q)) score += 3;
      if (score) scored.push([score, r]);
    }
    scored.sort((x, y) => y[0] - x[0]);
    return scored.slice(0, limit).map(([, r]) => brief(r));
  }
  if (name === "filter_records") {
    const where = a.where && typeof a.where === "object" ? a.where : null;
    if (!where || !Object.keys(where).length) throw new Error("where needs at least one field");
    const limit = Math.min(Math.max(parseInt(a.limit || 25, 10) || 25, 1), 100);
    const out = [];
    let total = 0;
    for (const r of data.records) {
      if (!inScope(r, a)) continue;
      const found = {};
      let ok = true;
      for (const [path, want] of Object.entries(where)) {
        const vals = valuesAt(r, path);
        if (!matches(vals, want)) { ok = false; break; }
        found[path] = vals.slice(0, 5);
      }
      if (!ok) continue;
      total++;
      if (out.length < limit) out.push(Object.assign(brief(r), { matched: found }));
    }
    return { total, shown: out.length, records: out };
  }
  if (name === "get_record" || name === "related_records") {
    const r = data.byId.get(String(a.id || ""));
    if (!r) throw new Error(`No record with id ${a.id}`);
    if (name === "get_record") return r;
    const out = (r.relations || []).map((rel) => ({ direction: "outgoing", predicate: rel.predicate, id: rel.object,
      name: (data.byId.get(rel.object) || {}).name, section: (data.byId.get(rel.object) || {}).section,
      knowledgeLevel: rel.knowledgeLevel, quote: rel.quote }));
    for (const l of r.linkedFrom || []) {
      out.push({ direction: "incoming", predicate: l.predicate, id: l.id, name: (data.byId.get(l.id) || {}).name,
        section: (data.byId.get(l.id) || {}).section });
    }
    return out;
  }
  const e = new Error(`Unknown tool ${name}`);
  e.unknown = true;
  throw e;
}

async function handle(msg, env, base) {
  const id = msg && msg.id;
  const method = msg && msg.method;
  if (id === undefined || id === null) return null;               // a notification: no reply
  const ok = (result) => ({ jsonrpc: "2.0", id, result });
  const err = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });
  if (method === "initialize") {
    const asked = (msg.params || {}).protocolVersion;
    return ok({ protocolVersion: VERSIONS.includes(asked) ? asked : VERSIONS[0], capabilities: { tools: {} }, serverInfo: SERVER,
      instructions: "Open, cited knowledge graph across several topics. Read-only. Not medical advice. Cite each record's url and the attribution line. Use filter_records and related_records to find links across sections." });
  }
  if (method === "ping") return ok({});
  if (method === "tools/list") return ok({ tools: TOOLS });
  if (method === "tools/call") {
    const p = msg.params || {};
    let data;
    try { data = await load(env, base); } catch (e) { return ok({ content: [{ type: "text", text: "The atlas data could not be read. Try again in a minute." }], isError: true }); }
    try {
      const result = runTool(data, p.name, p.arguments);
      let text = JSON.stringify({ attribution: data.attribution, result }, null, 1);
      if (text.length > MAX_TEXT) text = text.slice(0, MAX_TEXT) + "\n… (cut: ask for fewer records)";
      return ok({ content: [{ type: "text", text }], isError: false });
    } catch (e) {
      if (e.unknown) return err(-32602, e.message);
      return ok({ content: [{ type: "text", text: e.message }], isError: true });
    }
  }
  return err(-32601, `Method not found: ${method}`);
}

function json(body, status, extra) {
  return new Response(body === null ? null : JSON.stringify(body), { status,
    headers: Object.assign({ "Content-Type": "application/json", "Cache-Control": "no-store" }, CORS, extra || {}) });
}

export async function onRequest(context, keys = KEYS) {
  const { request, env, params } = context;
  if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  if (!(await allowed(keyFrom(request, params), keys))) {
    return json({ error: "A valid access key is needed. Ask the site owner for one." }, 401);
  }
  if (request.method === "GET") return json({ error: "Use POST (MCP over HTTP). This connector does not stream." }, 405, { Allow: "POST, OPTIONS" });
  if (request.method !== "POST") return json({ error: "Method not allowed" }, 405, { Allow: "POST, OPTIONS" });
  let msg;
  try { msg = await request.json(); } catch (e) { return json({ jsonrpc: "2.0", id: null, error: { code: -32700, message: "Parse error" } }, 400); }
  const base = new URL(request.url).origin;
  if (Array.isArray(msg)) {
    const replies = (await Promise.all(msg.map((m) => handle(m, env, base)))).filter(Boolean);
    return replies.length ? json(replies, 200) : json(null, 202);
  }
  const reply = await handle(msg, env, base);
  return reply ? json(reply, 200) : json(null, 202);
}

export const _test = { runTool, valuesAt, sha256, load, reset: () => { cache = null; } };
