/**
 * api.js — all fetch helpers for Lens frontend
 */

const BASE = "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
  return res.json();
}

// ── Insights ──────────────────────────────────────────────────────────────────
export const fetchInsights = (params = {}) => {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v != null)
  ).toString();
  return request(`/api/insights${qs ? "?" + qs : ""}`);
};

export const fetchStats     = ()  => request("/api/insights/stats");
export const fetchPinned    = ()  => request("/api/insights/pinned");
export const fetchWeekly    = ()  => request("/api/insights/weekly");
export const fetchCompetitorSignals = () => request("/api/insights/competitors");

export const pinInsight = (id, pinned = true) =>
  request(`/api/insights/${id}/pin?pinned=${pinned}`, { method: "PATCH" });

export const unpinInsight = (id) =>
  request(`/api/insights/${id}/pin`, { method: "DELETE" });

// ── Briefs ────────────────────────────────────────────────────────────────────
export const fetchTodayBrief  = () => request("/api/brief/today");
export const fetchLatestBrief = () => request("/api/brief/latest");
export const generateBrief    = () => request("/api/brief/generate", { method: "POST" });

// ── Profile ───────────────────────────────────────────────────────────────────
export const fetchProfile   = ()       => request("/api/profile");
export const updateProfile  = (body)   => request("/api/profile", { method: "PUT", body: JSON.stringify(body) });

// ── Ask Lens ──────────────────────────────────────────────────────────────────
export const askLens = (question) =>
  request("/api/ask", { method: "POST", body: JSON.stringify({ question }) });

// ── Agent ─────────────────────────────────────────────────────────────────────
export const fetchStatus    = () => request("/api/status");
export const triggerCycle   = () => request("/api/trigger", { method: "POST" });

// ── SSE stream ────────────────────────────────────────────────────────────────
// ── SSE stream ────────────────────────────────────────────────────────────────
export function openStream(onInsight) {
  const es = new EventSource(`${BASE}/stream/live`);
  es.onmessage = (e) => {
    try {
      const parsed = JSON.parse(e.data);
      if (parsed.type === "insight" && parsed.data) {
        onInsight(parsed.data);
      }
      // "connected" and "heartbeat" events are intentionally ignored here
    } catch (_) {}
  };
  es.onerror = () => es.close();
  return es;
}