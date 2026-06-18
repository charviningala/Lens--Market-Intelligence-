import { useState, useEffect } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from "recharts";
import { useInsights } from "../hooks/useInsights";
import SignalItem from "../components/SignalItem";
import { fetchStats, triggerCycle } from "../lib/api";
import { SOURCE_LABELS } from "../lib/utils";

const PRIORITY_FILTERS = ["all", "high", "medium", "low"];

const SOURCE_COLORS = {
  devto:  "#0c353d",
  github: "#104e37",
  hn:     "#7c5519",
  news:   "#7b1225",
  rss:    "#341e76",
};
const CHART_SOURCE_LABELS = {
  devto:  "Dev.to",
  github: "GitHub",
  hn:     "HN",
  rss:    "RSS",
  news:   "NewsAPI",
};

function ComparisonBadge({ today, yesterday }) {
  if (!yesterday || yesterday === 0) return null;
  const diff = today - yesterday;
  const pct  = Math.round((diff / yesterday) * 100);
  const up   = diff >= 0;
  return (
    <span className={`stat-delta ${up ? "delta-up" : "delta-down"}`}>
      {up ? "+" : ""}{pct}% vs yesterday
    </span>
  );
}

export default function Dashboard({ addToast }) {
  const { insights, loading, newIds } = useInsights();
  const [stats, setStats]   = useState(null);
  const [filter, setFilter] = useState("all");
  const [triggering, setTrig] = useState(false);

  useEffect(() => {
    const load = () => fetchStats().then(setStats).catch(console.error);
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, []);

  // refresh stats whenever insight count changes
  useEffect(() => {
    if (insights.length > 0) {
      fetchStats().then(setStats).catch(console.error);
    }
  }, [insights.length]);

  const filtered = filter === "all"
    ? insights
    : insights.filter((s) => {
        if (filter === "high")   return s.priority <= 3;
        if (filter === "medium") return s.priority >= 4 && s.priority <= 6;
        if (filter === "low")    return s.priority > 6;
        return true;
      });

  const chartData = stats?.by_source
    ? Object.entries(stats.by_source).map(([k, v]) => ({
        name: CHART_SOURCE_LABELS[k] || k,
        key: k,
        count: v,
      }))
    : [];

  // priority split bars
  const totalSigs = stats ? (stats.total_today || 1) : 1;
  const highCount   = stats ? (stats.critical_today || 0) : 0;
  const mediumCount = stats
    ? Object.entries(stats.by_priority || {})
        .filter(([k]) => Number(k) >= 4 && Number(k) <= 6)
        .reduce((a, [, v]) => a + v, 0)
    : 0;
  const lowCount = stats
    ? Object.entries(stats.by_priority || {})
        .filter(([k]) => Number(k) > 6)
        .reduce((a, [, v]) => a + v, 0)
    : 0;

  async function handleTrigger() {
    setTrig(true);
    try {
      await triggerCycle();
      addToast("Collection cycle started — new signals arriving shortly");
    } catch (_) {
      addToast("Failed to trigger cycle");
    }
    setTimeout(() => setTrig(false), 2000);
  }

  return (
    <>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Live Intelligence Feed</h1>
          <p className="page-subtitle">Real-time signals from Dev.to, GitHub, Hacker News, RSS and NewsAPI</p>
        </div>
        <button
          className="btn btn-primary btn-sm"
          onClick={handleTrigger}
          disabled={triggering}
        >
          {triggering && <span className="spinner" style={{ width: 14, height: 14 }} />}
          {triggering ? "Running..." : "Collect Now"}
        </button>
      </div>

      {/* Stat cards */}
      <div className="stat-grid">
        <div className="stat-card">
          <span className="stat-label">Total Today</span>
          <div className="stat-value teal">
            {stats?.total_today ?? "—"}
            {stats && (
              <ComparisonBadge
                today={stats.total_today}
                yesterday={stats.total_yesterday}
              />
            )}
          </div>
          <span className="stat-sub">signals collected</span>
        </div>

        <div className="stat-card">
          <span className="stat-label">High Priority</span>
          <div className="stat-value red">
            {stats?.critical_today ?? "—"}
            {stats && (
              <ComparisonBadge
                today={stats.critical_today}
                yesterday={stats.critical_yesterday}
              />
            )}
          </div>
          <span className="stat-sub">need attention</span>
        </div>

        <div className="stat-card">
          <span className="stat-label">Medium</span>
          <span className="stat-value amber">{mediumCount || "—"}</span>
          <span className="stat-sub">worth reading</span>
        </div>

        <div className="stat-card">
          <span className="stat-label">Low Signal</span>
          <span className="stat-value green">{lowCount || "—"}</span>
          <span className="stat-sub">background noise</span>
        </div>
      </div>

      {/* Two-column: feed + sidebar */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 280px", gap: 16 }}>

        {/* Signal feed card */}
        <div className="card" style={{ minHeight: 400 }}>
          <div className="card-header">
            <span className="card-title">Signal Stream</span>
            <div className="tabs">
              {PRIORITY_FILTERS.map((f) => (
                <button
                  key={f}
                  className={`tab${filter === f ? " active" : ""}`}
                  onClick={() => setFilter(f)}
                >
                  {f.charAt(0).toUpperCase() + f.slice(1)}
                </button>
              ))}
            </div>
          </div>
          <div className="card-body feed-container">
            {loading ? (
              <div className="empty-state">
                <div className="spinner" style={{ width: 28, height: 28 }} />
                <p className="empty-title">Loading signals...</p>
              </div>
            ) : filtered.length === 0 ? (
              <div className="empty-state">
                <p className="empty-title">No signals yet</p>
                <p className="empty-sub">Click "Collect Now" or wait for the next scheduled cycle</p>
              </div>
            ) : (
              filtered.map((s) => (
                <SignalItem
                  key={s.id}
                  signal={s}
                  isNew={newIds?.has(s.id) || false}
                  onPinToggle={(id, pinned) =>
                    addToast(pinned ? "Signal pinned" : "Signal unpinned")
                  }
                />
              ))
            )}
          </div>
        </div>

        {/* Right column */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>

          {/* Source breakdown */}
          <div className="card">
            <div className="card-header">
              <span className="card-title">By Source</span>
            </div>
            <div className="chart-wrapper">
              {chartData.length > 0 ? (
                <ResponsiveContainer width="100%" height={160}>
                  <BarChart data={chartData} barSize={20}>
                    <XAxis
                      dataKey="name"
                      tick={{ fill: "#4A5568", fontSize: 10 }}
                      axisLine={false}
                      tickLine={false}
                      interval={0}
                    />
                    <YAxis hide />
                    <Tooltip
                      cursor={{ fill: "rgba(255,255,255,0.04)" }}
                      contentStyle={{
                        background: "#0a0e1a",
                        border: "1px solid #1e2d45",
                        borderRadius: 6,
                        fontSize: 12,
                      }}
                      labelStyle={{ color: "#E8EDF5" }}
                      itemStyle={{ color: "#8892A4" }}
                    />
                    <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                      {chartData.map((entry) => (
                        <Cell
                          key={entry.key}
                          fill={SOURCE_COLORS[entry.key] || "#00D4FF"}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div style={{
                  height: 160,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  color: "var(--text-muted)",
                  fontSize: 12,
                }}>
                  No data yet
                </div>
              )}
            </div>
          </div>

          {/* Priority split */}
          <div className="card">
            <div className="card-header">
              <span className="card-title">Priority Split</span>
            </div>
            <div style={{ padding: "12px 20px", display: "flex", flexDirection: "column", gap: 10 }}>
              {[
                { label: "High",   val: highCount,   color: "var(--red)"   },
                { label: "Medium", val: mediumCount, color: "var(--amber)" },
                { label: "Low",    val: lowCount,    color: "var(--green)" },
              ].map(({ label, val, color }) => {
                const pct = Math.round((val / totalSigs) * 100);
                return (
                  <div key={label}>
                    <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 4 }}>
                      <span style={{ color: "var(--text-secondary)" }}>{label}</span>
                      <span style={{ color: "var(--text-muted)" }}>{val} ({pct}%)</span>
                    </div>
                    <div style={{ height: 4, background: "var(--border)", borderRadius: 99 }}>
                      <div style={{
                        width: `${pct}%`,
                        height: "100%",
                        background: color,
                        borderRadius: 99,
                        transition: "width 0.5s ease",
                      }} />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}