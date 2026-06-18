import { useState } from "react";
import Dashboard       from "./pages/Dashboard";
import Trends          from "./pages/Trends";
import Brief           from "./pages/Brief";
import AskLens         from "./pages/AskLens";
import Profile         from "./pages/Profile";
import Saved           from "./pages/Saved";
import CompetitorRadar from "./pages/CompetitorRadar";
import Toast           from "./components/Toast";
import { useToast }    from "./hooks/useToast";

// SVG icons — no emojis
const Icons = {
  feed: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M2 4h12M2 8h8M2 12h10"/>
    </svg>
  ),
  trends: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <polyline points="2,12 6,7 9,9 14,4"/>
    </svg>
  ),
  brief: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <rect x="3" y="2" width="10" height="12" rx="1.5"/>
      <path d="M5.5 6h5M5.5 9h3"/>
    </svg>
  ),
  ask: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M13 10.5a1.5 1.5 0 01-1.5 1.5H5l-3 3V3.5A1.5 1.5 0 013.5 2h8A1.5 1.5 0 0113 3.5v7z"/>
    </svg>
  ),
  saved: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <path d="M3 2h10v12l-5-3-5 3V2z"/>
    </svg>
  ),
  radar: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="8" r="6"/><circle cx="8" cy="8" r="3"/>
      <path d="M8 8L12 4"/>
    </svg>
  ),
  profile: (
    <svg className="nav-icon" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
      <circle cx="8" cy="5" r="2.5"/>
      <path d="M2.5 14c0-3.038 2.462-5.5 5.5-5.5s5.5 2.462 5.5 5.5"/>
    </svg>
  ),
};

const NAV = [
  { id: "dashboard",   label: "Live Feed",        icon: Icons.feed    },
  { id: "trends",      label: "Trends",           icon: Icons.trends  },
  { id: "brief",       label: "Brief",            icon: Icons.brief   },
  { id: "ask",         label: "Ask Lens",         icon: Icons.ask     },
  { id: "saved",       label: "Saved",            icon: Icons.saved   },
  { id: "competitors", label: "Competitor Radar", icon: Icons.radar   },
  { id: "profile",     label: "Profile",          icon: Icons.profile },
];

export default function App() {
  const [page, setPage]           = useState("dashboard");
  const [sidebarOpen, setSidebar] = useState(false);
  const { toasts, addToast, removeToast } = useToast();

  const props = { addToast };

  return (
    <div className="app-shell">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-logo">
          <div className="logo-mark">Lens</div>
          <div className="logo-sub">Intelligence Feed</div>
        </div>

        <div className="nav-section">
          {NAV.map((n) => (
            <button
              key={n.id}
              className={`nav-item ${page === n.id ? "active" : ""}`}
              onClick={() => { setPage(n.id); setSidebar(false); }}
            >
              {n.icon}
              {n.label}
            </button>
          ))}
        </div>

        <div className="sidebar-bottom">
          <div className="agent-status">
            <span className="pulse-dot" />
            Agent active
          </div>
        </div>
      </aside>

      {sidebarOpen && (
        <div className="sidebar-overlay" onClick={() => setSidebar(false)} />
      )}

      <main className="main-content">
        <header className="mobile-header">
          <button className="hamburger" onClick={() => setSidebar(true)}>&#9776;</button>
          <span className="mobile-brand">Lens</span>
        </header>

        {page === "dashboard"   && <Dashboard       {...props} />}
        {page === "trends"      && <Trends          {...props} />}
        {page === "brief"       && <Brief           {...props} />}
        {page === "ask"         && <AskLens         {...props} />}
        {page === "saved"       && <Saved           {...props} />}
        {page === "competitors" && <CompetitorRadar {...props} />}
        {page === "profile"     && <Profile         {...props} />}
      </main>

      <Toast toasts={toasts} onRemove={removeToast} />
    </div>
  );
}