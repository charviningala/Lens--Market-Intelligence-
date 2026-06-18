export function timeAgo(dateStr) {
  if (!dateStr) return "unknown";
  const diff = Date.now() - new Date(dateStr + (dateStr.includes("Z") ? "" : "Z")).getTime();
  if (Number.isNaN(diff)) return "unknown";
  const m = Math.floor(diff / 60000);
  if (m < 1)  return "just now";
  if (m < 60) return `${m}m ago`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.floor(h / 24)}d ago`;
}

export const SOURCE_LABELS = {
  devto:  "Dev.to",
  github: "GitHub",
  hn:     "Hacker News",
  rss:    "RSS",
  news:   "NewsAPI",
};

export const SOURCE_COLORS = {
  devto:  "#3B49DF",
  github: "#6e40c9",
  hn:     "#FF6600",
  rss:    "#00D4FF",
  news:   "#00C896",
};

export function delta(today, yesterday) {
  if (!yesterday) return null;
  const pct = Math.round(((today - yesterday) / yesterday) * 100);
  return { pct, up: pct >= 0 };
}

export function priorityLabel(p) {
  if (p <= 3) return "critical";
  if (p <= 6) return "medium";
  return "low";
}