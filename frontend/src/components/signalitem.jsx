import { useState } from "react";
import { timeAgo, SOURCE_LABELS, priorityLabel } from "../lib/utils";
import { pinInsight, unpinInsight } from "../lib/api";

export default function SignalItem({ signal, isNew = false, onPinToggle }) {
  const [pinned, setPinned] = useState(Boolean(signal.pinned));
  const [pinning, setPinning] = useState(false);

  const pLabel = priorityLabel(signal.priority); // "high" | "medium" | "low"

  async function togglePin(e) {
    e.preventDefault();
    e.stopPropagation();
    setPinning(true);
    try {
      if (pinned) {
        await unpinInsight(signal.id);
        setPinned(false);
      } else {
        await pinInsight(signal.id, true);
        setPinned(true);
      }
      onPinToggle?.(signal.id, !pinned);
    } catch (_) {}
    setPinning(false);
  }

  const keywords = (() => {
    try {
      const kws = typeof signal.keywords === "string"
        ? JSON.parse(signal.keywords)
        : (signal.keywords || []);
      return kws.slice(0, 3);
    } catch { return []; }
  })();

  return (
    <div className={`signal-item${isNew ? " new-signal" : ""}`}>
      {/* Vertical priority bar */}
      <div className={`signal-priority-bar ${pLabel}`} />

      <div className="signal-body">
        <div className="signal-top">
          <a
            className="signal-title"
            href={signal.url || "#"}
            target="_blank"
            rel="noopener noreferrer"
          >
            {signal.title}
          </a>
          <span className="signal-time">{timeAgo(signal.created_at)}</span>
        </div>

        {signal.summary && (
          <p className="signal-summary">{signal.summary}</p>
        )}

        <div className="signal-meta">
          <span className={`badge ${pLabel}`}>{pLabel}</span>
          <span className="badge source">{SOURCE_LABELS[signal.source] || signal.source}</span>
          {keywords.map((k) => (
            <span key={k} className="badge outline">{k}</span>
          ))}
          <button
            className={`pin-btn${pinned ? " pinned" : ""}`}
            onClick={togglePin}
            disabled={pinning}
            style={{ marginLeft: "auto" }}
          >
            {pinned ? "Pinned" : "Pin"}
          </button>
        </div>
      </div>
    </div>
  );
}