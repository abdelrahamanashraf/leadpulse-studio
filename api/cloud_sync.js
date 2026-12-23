import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { put, list, del } from "@vercel/blob";
import { metric } from "@vercel/functions";

const RAW_RACKS_URL = "https://raw.githubusercontent.com/abdelrahamanashraf/leadpulse-studio/main/public/data/racks_leads.json";
let cachedRacksMap = null;

export function makeRefId(key) {
  const s = String(key || "").trim();
  if (!s) return "";
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return "r_" + (h >>> 0).toString(36);
}

async function getRacksRefMap() {
  if (cachedRacksMap) return cachedRacksMap;
  let racks = [];
  try {
    const localPath = path.join(process.cwd(), "public", "data", "racks_leads.json");
    if (fs.existsSync(localPath)) {
      racks = JSON.parse(fs.readFileSync(localPath, "utf8"));
    } else {
      const r = await fetch(RAW_RACKS_URL);
      if (r.ok) racks = await r.json();
    }
  } catch {}
  const map = new Map();
  for (const rec of racks) {
    const key = rec.place_id || rec.business_name || "";
    if (!key) continue;
    const ref = makeRefId(key);
    map.set(ref, { key, business_name: rec.business_name || key, tier: rec.rack_tier || "" });
    map.set(key, { key, business_name: rec.business_name || key, tier: rec.rack_tier || "" });
  }
  cachedRacksMap = map;
  return map;
}

function getSecretPrefix() {
  const tok = process.env.BLOB_READ_WRITE_TOKEN || "local-dev";
  const hash = crypto.createHmac("sha256", tok).update("leadpulse-cloud-v6").digest("hex").slice(0, 22);
  return `lp-${hash}`;
}

function emptyState() {
  return {
    crm_main: {},
    crm_racks: {},
    views_main: {},
    views_racks: {},
    events: [],
    updated_at: null,
  };
}

function applyDelta(state, delta) {
  if (!delta || typeof delta !== "object") return state;

  if (delta.type === "crm_patch") {
    const target = delta.scope === "racks" ? state.crm_racks : state.crm_main;
    const key = String(delta.key || "").trim();
    if (key && delta.patch && typeof delta.patch === "object") {
      target[key] = Object.assign({}, target[key] || {}, delta.patch, {
        updated_at: delta.ts || new Date().toISOString(),
      });
    }
  } else if (delta.type === "crm_bulk") {
    if (delta.crm_main && typeof delta.crm_main === "object") {
      for (const [k, v] of Object.entries(delta.crm_main)) {
        if (k && v && typeof v === "object") {
          state.crm_main[k] = Object.assign({}, state.crm_main[k] || {}, v);
        }
      }
    }
    if (delta.crm_racks && typeof delta.crm_racks === "object") {
      for (const [k, v] of Object.entries(delta.crm_racks)) {
        if (k && v && typeof v === "object") {
          state.crm_racks[k] = Object.assign({}, state.crm_racks[k] || {}, v);
        }
      }
    }
  } else if (delta.type === "track_event") {
    const scope = delta.scope === "racks" ? "racks" : "main";
    const key = String(delta.key || "").trim();
    const ts = delta.ts || new Date().toISOString();
    const action = String(delta.action || "view");
    const businessName = String(delta.business_name || key || "Prospect");
    if (key) {
      const bucket = scope === "racks" ? state.views_racks : state.views_main;
      const cur = bucket[key] || { count: 0, pdf_clicks: 0, cta_clicks: 0, first_at: ts };
      if (action === "rack_pdf_download") {
        cur.pdf_clicks = (cur.pdf_clicks || 0) + 1;
      } else if (action === "demo_cta_click") {
        cur.cta_clicks = (cur.cta_clicks || 0) + 1;
      } else {
        cur.count = (cur.count || 0) + 1;
      }
      cur.last_at = ts;
      cur.last_action = action;
      cur.last_device = delta.device || "Web";
      cur.last_lang = delta.lang || "en";
      cur.business_name = businessName;
      bucket[key] = cur;
    }
    state.events.push({
      ts,
      scope,
      key,
      business_name: businessName,
      action,
      lang: delta.lang || "en",
      device: delta.device || "Web",
    });
  } else if (delta.type === "clear_events") {
    state.events = [];
    state.views_main = {};
    state.views_racks = {};
  }

  if (state.events.length > 160) {
    state.events = state.events.slice(-160);
  }
  state.updated_at = delta.ts || state.updated_at || new Date().toISOString();
  return state;
}

async function loadAndCompactState() {
  const prefix = `${getSecretPrefix()}/`;
  const { blobs } = await list({ prefix, limit: 200 });
  if (!blobs || blobs.length === 0) return emptyState();

  const bases = blobs.filter(b => b.pathname.includes("/base-")).sort((a, b) => a.pathname.localeCompare(b.pathname));
  const deltas = blobs.filter(b => b.pathname.includes("/d-")).sort((a, b) => a.pathname.localeCompare(b.pathname));

  let state = emptyState();
  let latestBaseTs = "";
  const latestBase = bases.length ? bases[bases.length - 1] : null;

  if (latestBase) {
    const m = latestBase.pathname.match(/\/base-(\d+)-/);
    if (m) latestBaseTs = m[1];
    const resp = await fetch(latestBase.url, { cache: "no-store" });
    if (resp.ok) {
      const parsed = await resp.json();
      state = Object.assign(emptyState(), parsed);
    }
  }

  const pendingDeltas = deltas.filter(d => {
    const m = d.pathname.match(/\/d-(\d+)-/);
    return !latestBaseTs || !m || m[1] >= latestBaseTs;
  });

  if (pendingDeltas.length > 0) {
    const payloads = await Promise.all(
      pendingDeltas.map(async b => {
        try {
          const r = await fetch(b.url, { cache: "no-store" });
          return r.ok ? await r.json() : null;
        } catch {
          return null;
        }
      })
    );
    for (const p of payloads) {
      if (p) applyDelta(state, p);
    }
  }

  // Compact when >= 8 delta files accumulate so reads always stay fast (~40ms)
  if (pendingDeltas.length >= 8 || bases.length > 1) {
    const nowMs = String(Date.now()).padStart(14, "0");
    const rand = crypto.randomBytes(3).toString("hex");
    await put(`${prefix}base-${nowMs}-${rand}.json`, JSON.stringify(state), {
      access: "public",
      addRandomSuffix: false,
      contentType: "application/json",
    });
    const toDelete = [
      ...bases.map(b => b.url),
      ...pendingDeltas.map(d => d.url),
    ];
    if (toDelete.length) {
      try { await del(toDelete); } catch {}
    }
  }

  return state;
}

async function writeDelta(delta) {
  const prefix = `${getSecretPrefix()}/`;
  const nowMs = String(Date.now()).padStart(14, "0");
  const rand = crypto.randomBytes(4).toString("hex");
  delta.ts = delta.ts || new Date().toISOString();
  await put(`${prefix}d-${nowMs}-${rand}.json`, JSON.stringify(delta), {
    access: "public",
    addRandomSuffix: false,
    contentType: "application/json",
  });
}

function detectDevice(ua) {
  const s = String(ua || "").toLowerCase();
  if (/iphone|ipad|ipod/.test(s)) return "iPhone / iOS";
  if (/android/.test(s)) return "Android";
  if (/macintosh|mac os/.test(s)) return "Mac";
  if (/windows/.test(s)) return "Windows";
  return "Web";
}

function parseBody(req) {
  if (!req.body) return {};
  if (typeof req.body === "object" && !Buffer.isBuffer(req.body)) return req.body;
  try {
    return JSON.parse(Buffer.isBuffer(req.body) ? req.body.toString("utf8") : String(req.body));
  } catch {
    return {};
  }
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("Cache-Control", "no-store, max-age=0");

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  if (!process.env.BLOB_READ_WRITE_TOKEN) {
    return res.status(503).json({ ok: false, error: "BLOB_READ_WRITE_TOKEN not configured" });
  }

  const urlObj = new URL(req.url || "/api/cloud_sync", "https://leadpulse-studio.vercel.app");
  const pathname = urlObj.pathname;

  try {
    // 1. Public Link-Open & PDF-Download Tracking Beacon (/api/track)
    if (pathname.endsWith("/track")) {
      const body = req.method === "POST" ? parseBody(req) : Object.fromEntries(urlObj.searchParams.entries());
      if (body.preview_admin === "1" || body.preview_admin === true) {
        return res.status(200).json({ ok: true, skipped: "admin_preview" });
      }
      const scope = body.scope === "racks" ? "racks" : "main";
      let key = String(body.key || body.ref || "").trim();
      let businessName = String(body.business_name || "").trim();

      if (scope === "racks" && key) {
        const racksMap = await getRacksRefMap();
        const resolved = racksMap.get(key);
        if (resolved) {
          key = resolved.key;
          businessName = businessName || resolved.business_name;
        }
      }
      if (!key && !businessName) {
        return res.status(200).json({ ok: true, skipped: "no_ref" });
      }

      const action = String(body.action || (scope === "racks" ? "rack_view" : "demo_view"));
      await writeDelta({
        type: "track_event",
        scope,
        key: key || businessName,
        business_name: businessName || key,
        action,
        lang: String(body.lang || "en"),
        device: detectDevice(req.headers["user-agent"]),
      });
      metric("leadpulse.link_view", 1, { scope, action, outcome: "success" });
      return res.status(200).json({ ok: true });
    }

    // 2. Cloud CRM Read (/api/cloud_sync GET)
    if (req.method === "GET") {
      const state = await loadAndCompactState();
      const eventsDesc = [...(state.events || [])].reverse();
      metric("leadpulse.crm_sync", 1, { op: "read", outcome: "success" });
      return res.status(200).json({
        ok: true,
        crm_main: state.crm_main || {},
        crm_racks: state.crm_racks || {},
        views_main: state.views_main || {},
        views_racks: state.views_racks || {},
        events: eventsDesc,
        updated_at: state.updated_at,
      });
    }

    // 3. Cloud CRM Write (/api/cloud_sync POST)
    if (req.method === "POST") {
      const body = parseBody(req);
      if (body.type === "crm_bulk") {
        await writeDelta({
          type: "crm_bulk",
          crm_main: body.crm_main || {},
          crm_racks: body.crm_racks || {},
        });
      } else if (body.type === "clear_events") {
        await writeDelta({ type: "clear_events" });
      } else {
        const scope = body.scope === "racks" ? "racks" : "main";
        const key = String(body.key || body.place_id || body.business_name || "").trim();
        if (!key) return res.status(400).json({ ok: false, error: "Missing key" });
        await writeDelta({
          type: "crm_patch",
          scope,
          key,
          patch: body.patch || {},
        });
      }
      metric("leadpulse.crm_sync", 1, { op: "write", outcome: "success" });
      return res.status(200).json({ ok: true });
    }

    return res.status(405).json({ ok: false, error: "Method not allowed" });
  } catch (err) {
    metric("leadpulse.crm_sync", 1, { op: "handler", outcome: "error" });
    return res.status(500).json({ ok: false, error: String(err?.message || err) });
  }
}
