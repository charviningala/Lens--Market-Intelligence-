import { useState, useEffect, useCallback } from "react";
import { fetchPinned } from "../lib/api";
import SignalItem from "../components/SignalItem";

export default function Saved({ addToast }) {
  const [pinned, setPinned]   = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    fetchPinned()
      .then(setPinned)
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => { load(); }, [load]);

  function handleUnpin(id) {
    setPinned((prev) => prev.filter((s) => s.id !== id));
    addToast("Signal unpinned");
  }

  return (
    <div style={{ maxHeight: "500px", overflowY: "auto" }}>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Saved Signals</h1>
          <p className="page-subtitle">Pinned signals persist across daily resets</p>
        </div>
        {pinned.length > 0 && (
          <span style={{
            fontSize: 12,
            color: "var(--text-muted)",
            background: "var(--bg-card)",
            border: "1px solid var(--border)",
            borderRadius: 99,
            padding: "3px 12px",
          }}>
            {pinned.length} pinned
          </span>
        )}
      </div>

      {loading && (
        <div className="empty-state">
          <div className="spinner" style={{ width: 28, height: 28 }} />
          <p className="empty-title">Loading saved signals...</p>
        </div>
      )}

      {!loading && pinned.length === 0 && (
        <div className="empty-state">
          <p className="empty-title">Nothing pinned yet</p>
          <p className="empty-sub">Hit "Pin" on any signal from the Live Feed — pinned signals survive the daily reset</p>
        </div>
      )}

      {pinned.length > 0 && (
        <div className="card">
          <div className="card-body feed-container">
            {pinned.map((s) => (
              <SignalItem
                key={s.id}
                signal={{ ...s, pinned: true }}
                onPinToggle={(id, nowPinned) => {
                  if (!nowPinned) handleUnpin(id);
                }}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}