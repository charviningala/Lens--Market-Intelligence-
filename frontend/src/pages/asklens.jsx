import { useState, useRef, useEffect } from "react";
import { askLens } from "../lib/api";

const SUGGESTIONS = [
  "What are the biggest trends this week?",
  "Summarize critical signals from today",
  "What are competitors doing?",
  "Any emerging risks I should know about?",
  "What topics appeared most in GitHub this week?",
];

export default function AskLens() {
  const [messages, setMessages] = useState([]);
  const [input, setInput]       = useState("");
  const [loading, setLoading]   = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(question) {
    const q = (question || input).trim();
    if (!q) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    setLoading(true);
    try {
      const { answer } = await askLens(q);
      setMessages((m) => [...m, { role: "ai", text: answer }]);
    } catch (_) {
      setMessages((m) => [...m, { role: "ai", text: "Error reaching Lens. Is the backend running?" }]);
    }
    setLoading(false);
  }

  return (
    <>
      <div className="page-header">
        <div>
          <h1 className="page-title font-display">Ask Lens</h1>
          <p className="page-subtitle">Mistral 7B answers from your signal data only — no internet access</p>
        </div>
      </div>

      {messages.length === 0 && (
        <div className="suggestion-grid">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="suggestion-chip" onClick={() => send(s)}>
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="ask-messages" style={{ minHeight: 200 }}>
        {messages.map((m, i) => (
          <div key={i} className={`ask-bubble ${m.role}`}>
            <span className="bubble-label">{m.role === "user" ? "You" : "Lens"}</span>
            <div className="bubble-text">
              {m.text.split("\n").map((line, j) => (
                <p key={j} style={j > 0 ? { marginTop: 6 } : {}}>{line}</p>
              ))}
            </div>
          </div>
        ))}
        {loading && (
          <div className="ask-bubble ai">
            <span className="bubble-label">Lens</span>
            <div className="bubble-text">
              <span className="dot-anim">...</span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="ask-input-row">
        <input
          className="ask-input"
          placeholder="Ask anything about your signals..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && send()}
          disabled={loading}
        />
        <button
          className="btn btn-primary btn-sm"
          onClick={() => send()}
          disabled={loading || !input.trim()}
        >
          Send
        </button>
      </div>
    </>
  );
}