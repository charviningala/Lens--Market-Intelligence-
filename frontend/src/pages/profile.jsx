import { useState, useEffect } from "react";
import { fetchProfile, updateProfile, fetchStatus, triggerCycle, fetchStats } from "../lib/api";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { SOURCE_LABELS, SOURCE_COLORS } from "../lib/utils";

export default function Profile({ addToast }) {
  const [profile, setProfile] = useState(null);
  const [status, setStatus]   = useState(null);
  const [stats, setStats]     = useState(null);
  const [saving, setSaving]   = useState(false);
  const [triggering, setTrig] = useState(false);

  const [topic, setTopic]       = useState("");
  const [keywords, setKeywords] = useState("");
  const [competitors, setComps] = useState("");

  useEffect(() => {
    Promise.all([fetchProfile(), fetchStatus(), fetchStats()])
      .then(([p, s, st]) => {
        setProfile(p);
        setStatus(s);
        setStats(st);
        setTopic(p.topic || "");
        setKeywords((p.keywords || []).join(", "));
        setComps((p.competitors || []).join(", "));
      })
      .catch(console.error);
  }, []);

  async function handleSave() {
    setSaving(true);
    try {
      const updated = await updateProfile({
        topic,
        keywords: keywords.split(",").map((k) => k.trim()).filter(Boolean),
        competitors: competitors.split(",").map((c) => c.trim()).filter(Boolean),
      });
      setProfile(updated);
      addToast("Profile saved");
    } catch (_) {
      addToast("Save failed");
    }
    setSaving(false);
  }

  async function handleTrigger() {
    setTrig(true);
    try {
      await triggerCycle();
      addToast("Collection cycle started");
    } catch (_) {
      addToast("Trigger failed");
    }
    setTimeout(() => setTrig(false), 2000);
  }

  const sourceData = stats
    ? Object.entries(stats.by_source || {}).map(([k, v]) => ({
        name: SOURCE_LABELS[k] || k,
        key: k,
        count: v,
      }))
    : [];

  return (
    <div style={{ 
      maxHeight: "calc(100vh - 100px)", // Adjust based on your header height
      overflowY: "scroll",
      padding: "0 20px 20px 20px",
      // Custom scrollbar
      scrollbarWidth: "thin",
      scrollbarColor: "var(--teal) transparent",
    }}>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Profile &amp; Settings</h1>
          <p className="page-subtitle">Configure your intelligence profile and agent settings</p>
        </div>
      </div>

      {/* Source balance */}
      {sourceData.length > 0 && (
        <div className="card">
          <div className="card-header">
            <span className="card-title">Today's Source Balance</span>
          </div>
          <div className="chart-wrapper" style={{ paddingBottom: 16 }}>
            <p className="section-hint" style={{ padding: 0, marginBottom: 12, fontSize: 12, color: "var(--text-muted)" }}>
              Check whether any source dominates or goes silent
            </p>
            <ResponsiveContainer width="100%" height={120}>
              <BarChart data={sourceData} layout="vertical" barCategoryGap="20%">
                <XAxis type="number" hide />
                <YAxis
                  type="category"
                  dataKey="name"
                  tick={{ fill: "var(--text-primary)", fontSize: 13, fontWeight: 500 }}
                  axisLine={false}
                  tickLine={false}
                  width={120}
                />
                <Tooltip
                  contentStyle={{ background: "#5b80cb", border: "1px solid #1e2d45", borderRadius: 6, fontSize: 12 }}
                  cursor={{ fill: "rgba(255,255,255,0.03)" }}
                />
                <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                  {sourceData.map((entry) => (
                    <Cell key={entry.key} fill={SOURCE_COLORS[entry.key] || "var(--teal)"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Agent status */}
      <div className="card">
        <div className="card-header">
          <span className="card-title">Agent Status</span>
          <button
            className="btn btn-primary btn-sm"
            onClick={handleTrigger}
            disabled={triggering}
          >
            {triggering && <span className="spinner" style={{ width: 14, height: 14 }} />}
            {triggering ? "Running..." : "Run now"}
          </button>
        </div>
        <div style={{ padding: "14px 20px", display: "flex", alignItems: "center", gap: 10 }}>
          <span className={`pulse-dot${status?.running ? "" : " idle"}`} />
          <span style={{ fontSize: 13, color: "var(--text-secondary)" }}>
            {status?.running ? "Scheduler running" : "Scheduler stopped"}
          </span>
          {status?.jobs?.[0]?.next_run && (
            <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 4 }}>
              — next run {new Date(status.jobs[0].next_run).toLocaleTimeString()}
            </span>
          )}
        </div>
      </div>

      {/* Intelligence profile */}
      <div className="card">
        <div className="card-header">
          <span className="card-title">Intelligence Profile</span>
        </div>
        <div style={{ padding: "20px 24px" }}>
          <div className="profile-form">
            <div className="form-field">
              <label className="form-label">Topic</label>
              <input
                className="form-input"
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                placeholder="e.g. AI agents and LLM infrastructure"
              />
            </div>

            <div className="form-field">
              <label className="form-label">Keywords</label>
              <input
                className="form-input"
                value={keywords}
                onChange={(e) => setKeywords(e.target.value)}
                placeholder="e.g. LLM, RAG, fine-tuning, agents"
              />
              <span className="form-hint">Comma-separated</span>
            </div>

            <div className="form-field">
              <label className="form-label">Competitors</label>
              <input
                className="form-input"
                value={competitors}
                onChange={(e) => setComps(e.target.value)}
                placeholder="e.g. OpenAI, Anthropic, Mistral"
              />
              <span className="form-hint">Comma-separated — used in Competitor Radar</span>
            </div>

            <button
              className="btn btn-primary"
              onClick={handleSave}
              disabled={saving}
              style={{ alignSelf: "flex-start" }}
            >
              {saving ? "Saving..." : "Save profile"}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}