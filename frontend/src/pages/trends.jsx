import { useState, useEffect } from "react";
import {
  AreaChart, Area,
  XAxis, YAxis, Tooltip, Legend, ResponsiveContainer, CartesianGrid
} from "recharts";
import { fetchInsights, fetchWeekly } from "../lib/api";
import { SOURCE_LABELS, priorityLabel } from "../lib/utils";

export default function Trends() {
  const [weekly, setWeekly]   = useState([]);
  const [top, setTop]         = useState([]);
  const [loading, setLoading] = useState(true);
  const [view, setView]       = useState("volume");

  useEffect(() => {
    Promise.all([fetchWeekly(), fetchInsights({ limit: 50 })])
      .then(([w, signals]) => {
        setWeekly(w.map((d) => ({ ...d, day: d.day.slice(5) })));
        const ranked = [...signals].sort(
          (a, b) => (b.relevance * b.urgency) - (a.relevance * a.urgency)
        );
        setTop(ranked.slice(0, 20));
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Trends</h1>
          <p className="page-subtitle">Signal volume over time and top-ranked insights</p>
        </div>
        <div className="toggle-group">
          <button
            className={`toggle-btn${view === "volume" ? " active" : ""}`}
            onClick={() => setView("volume")}
          >Volume</button>
          <button
            className={`toggle-btn${view === "top" ? " active" : ""}`}
            onClick={() => setView("top")}
          >Top Signals</button>
        </div>
      </div>

      {loading && (
        <div className="empty-state">
          <div className="spinner" style={{ width: 28, height: 28 }} />
          <p className="empty-title">Loading trends...</p>
        </div>
      )}

      {!loading && view === "volume" && (
        <div className="card">
          <div className="card-header">
            <span className="card-title">Signal Volume — Last 30 Days</span>
          </div>
          <div className="chart-wrapper" style={{ paddingBottom: 16 }}>
            {weekly.length === 0 ? (
              <div className="empty-state">
                <p className="empty-title">Not enough history yet</p>
                <p className="empty-sub">Check back after a few collection cycles</p>
              </div>
            ) : (
              <ResponsiveContainer width="100%" height={260}>
                <AreaChart data={weekly}>
                  <defs>
                    <linearGradient id="gHigh" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%"  stopColor="#FF4D6D" stopOpacity={0.3}/>
                      <stop offset="95%" stopColor="#FF4D6D" stopOpacity={0}/>
                    </linearGradient>
                    <linearGradient id="gMid" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%"  stopColor="#FFB547" stopOpacity={0.3}/>
                      <stop offset="95%" stopColor="#FFB547" stopOpacity={0}/>
                    </linearGradient>
                    <linearGradient id="gLow" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%"  stopColor="#00D4FF" stopOpacity={0.2}/>
                      <stop offset="95%" stopColor="#00D4FF" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                  <XAxis dataKey="day" tick={{ fill: "#4A5568", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fill: "#4A5568", fontSize: 11 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ background: "#0a0e1a", border: "1px solid #1e2d45", borderRadius: 6, fontSize: 12 }}
                    labelStyle={{ color: "#E8EDF5" }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12, paddingTop: 12 }} />
                  <Area type="monotone" dataKey="critical" name="High"   stroke="#FF4D6D" fill="url(#gHigh)" strokeWidth={2} />
                  <Area type="monotone" dataKey="medium"   name="Medium" stroke="#FFB547" fill="url(#gMid)"  strokeWidth={2} />
                  <Area type="monotone" dataKey="low"      name="Low"    stroke="#00D4FF" fill="url(#gLow)"  strokeWidth={2} />
                </AreaChart>
              </ResponsiveContainer>
            )}
          </div>
        </div>
      )}

      {!loading && view === "top" && (
        <div className="card">
          <div className="card-header">
            <span className="card-title">Top Signals by Score</span>
          </div>
          <p className="section-hint" style={{ paddingTop: 12 }}>Ranked by relevance × urgency from Mistral</p>
          {top.length === 0 ? (
            <div className="empty-state">
              <p className="empty-title">No scored signals yet</p>
            </div>
          ) : (
        
            <div style={{ maxHeight: "500px", overflowY: "auto" }}>
            {top.map((s, i) => {
              const score  = ((s.relevance || 0) * (s.urgency || 0)).toFixed(2);
              const pLabel = priorityLabel(s.priority);
              return (
                <div key={s.id} className="trend-item">
                  <span className="trend-rank">{i + 1}</span>
                  <div className="trend-body">
                    <a
                      className="trend-title"
                      href={s.url || "#"}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {s.title}
                    </a>
                    <div className="trend-sub">
                      <span className={`badge ${pLabel}`} style={{ marginRight: 6 }}>{pLabel}</span>
                      {SOURCE_LABELS[s.source] || s.source}
                    </div>
                  </div>
                  <span className="trend-score">{score}</span>
                </div>
              );
            })}
          </div>
          )}
        </div>
      )}
    </>
  );
}
