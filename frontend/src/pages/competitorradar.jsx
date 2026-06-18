import { useState, useEffect } from "react";
import { fetchCompetitorSignals, fetchProfile } from "../lib/api";
import { timeAgo, SOURCE_LABELS, priorityLabel } from "../lib/utils";

export default function CompetitorRadar() {
  const [signals, setSignals]   = useState([]);
  const [competitors, setComps] = useState([]);
  const [selected, setSelected] = useState("all");
  const [loading, setLoading]   = useState(true);

  useEffect(() => {
    Promise.all([fetchCompetitorSignals(), fetchProfile()])
      .then(([sigs, profile]) => {
        setSignals(sigs);
        setComps(profile.competitors || []);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  // Build counts per competitor
  const counts = {};
  signals.forEach((s) => {
    ((s.competitors_list || s.competitors_mentioned || []).forEach((c) => {
      counts[c] = (counts[c] || 0) + 1;
    }));
  });

  const allComps = [...new Set([...competitors, ...Object.keys(counts)])]
    .sort((a, b) => (counts[b] || 0) - (counts[a] || 0));

  const filtered = selected === "all"
    ? signals
    : signals.filter((s) => (s.competitors_list || s.competitors_mentioned || []).includes(selected));

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Competitor Radar</h1>
          <p className="page-subtitle">{signals.length} signals mentioning tracked companies</p>
        </div>
      </div>

      {loading && (
        <div className="empty-state">
          <div className="spinner" style={{ width: 28, height: 28 }} />
          <p className="empty-title">Loading competitor signals...</p>
        </div>
      )}

      {!loading && allComps.length === 0 && (
        <div className="empty-state">
          <p className="empty-title">No competitors tracked yet</p>
          <p className="empty-sub">Add competitor names in Profile &rarr; Intelligence Profile</p>
        </div>
      )}

      {!loading && allComps.length > 0 && (
        <>
          {/* Filter pills */}
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginBottom: 16 }}>
            <button
              className={`comp-pill${selected === "all" ? " active" : ""}`}
              onClick={() => setSelected("all")}
            >
              All
              <span className="comp-count">{signals.length}</span>
            </button>
            {allComps.map((c) => (
              <button
                key={c}
                className={`comp-pill${selected === c ? " active" : ""}`}
                onClick={() => setSelected(c)}
              >
                {c}
                {counts[c] > 0 && <span className="comp-count">{counts[c]}</span>}
              </button>
            ))}
          </div>

          {/* Signals with scroll */}
          <div className="card">
            <div 
              className="card-body feed-container"
              style={{
                maxHeight: "500px",
                overflowY: "auto",
                scrollbarWidth: "thin",
                scrollbarColor: "var(--teal) transparent",
              }}
            >
              {filtered.length === 0 ? (
                <div className="empty-state">
                  <p className="empty-title">No signals for {selected}</p>
                </div>
              ) : (
                filtered.map((s) => {
                  const pLabel = priorityLabel(s.priority);
                  const comps  = s.competitors_list || s.competitors_mentioned || [];
                  return (
                    <div key={s.id} className="signal-item">
                      <div className={`signal-priority-bar ${pLabel}`} />
                      <div className="signal-body">
                        <div className="signal-top">
                          <a
                            className="signal-title"
                            href={s.url || "#"}
                            target="_blank"
                            rel="noopener noreferrer"
                          >
                            {s.title}
                          </a>
                          <span className="signal-time">{timeAgo(s.created_at)}</span>
                        </div>
                        {s.summary && <p className="signal-summary">{s.summary}</p>}
                        <div className="signal-meta">
                          <span className={`badge ${pLabel}`}>{pLabel}</span>
                          <span className="badge source">{SOURCE_LABELS[s.source] || s.source}</span>
                          {comps.map((c) => (
                            <span
                              key={c}
                              className="comp-tag"
                              style={
                                c === selected
                                  ? { background: "var(--teal)", color: "#000" }
                                  : {}
                              }
                            >
                              {c}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </>
      )}
    </>
  );
}