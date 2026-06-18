import { useState, useEffect, useRef } from "react";
import { fetchLatestBrief, generateBrief } from "../lib/api";

export default function Brief({ addToast }) {
  const [brief, setBrief]     = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGen]  = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const utterRef = useRef(null);

  useEffect(() => {
    fetchLatestBrief()
      .then(setBrief)
      .catch(() => setBrief(null))
      .finally(() => setLoading(false));
  }, []);

  async function handleGenerate() {
    setGen(true);
    try {
      const b = await generateBrief();
      setBrief(b);
      addToast("Brief generated");
    } catch (_) {
      addToast("Failed to generate brief");
    }
    setGen(false);
  }

  function toggleVoice() {
    if (!brief?.content) return;
    if (speaking) {
      window.speechSynthesis.cancel();
      setSpeaking(false);
      return;
    }
    const utter = new SpeechSynthesisUtterance(brief.content);
    utter.rate = 0.95;
    utter.onend = () => setSpeaking(false);
    utterRef.current = utter;
    window.speechSynthesis.speak(utter);
    setSpeaking(true);
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Morning Brief</h1>
          <p className="page-subtitle">AI-generated summary of today's signals</p>
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          {brief && (
            <button
              className={`btn btn-ghost btn-sm${speaking ? " active" : ""}`}
              onClick={toggleVoice}
            >
              {speaking ? "Stop reading" : "Read aloud"}
            </button>
          )}
          <button
            className="btn btn-primary btn-sm"
            onClick={handleGenerate}
            disabled={generating}
          >
            {generating && <span className="spinner" style={{ width: 14, height: 14 }} />}
            {generating ? "Generating..." : "Generate now"}
          </button>
        </div>
      </div>

      {loading && (
        <div className="empty-state">
          <div className="spinner" style={{ width: 28, height: 28 }} />
          <p className="empty-title">Loading brief...</p>
        </div>
      )}

      {!loading && !brief && (
        <div className="empty-state">
          <p className="empty-title">No brief yet</p>
          <p className="empty-sub">Click "Generate now" to create one from today's signals</p>
        </div>
      )}

      {brief && (
        <div className="card" style={{ maxWidth: 720 }}>
          <div className="card-header">
            <span className="card-title">Intelligence Brief</span>
            <span style={{ fontSize: 11, color: "var(--text-muted)", letterSpacing: "0.8px", textTransform: "uppercase" }}>
              {brief.date || "Today"}
            </span>
          </div>
          <div style={{ padding: "24px 28px", maxHeight: "500px", overflowY: "scroll" }}>
            <div className="brief-content">
              {brief.content.split("\n").map((line, i) => {
                if (!line.trim()) return <br key={i} />;
                if (line.startsWith("#")) {
                  return (
                    <p key={i} style={{
                      fontFamily: "var(--font-display)",
                      fontSize: 15,
                      fontWeight: 600,
                      color: "var(--teal)",
                      marginBottom: 6,
                      marginTop: i > 0 ? 16 : 0,
                    }}>
                      {line.replace(/^#+\s*/, "")}
                    </p>
                  );
                }
                return <p key={i}>{line}</p>;

              })}
            </div>
          </div>
        </div>
      )}
    </>
  );
}