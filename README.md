# Lens — Agentic Market Intelligence Dashboard

> Monitor the web for signals that matter. Scored, summarized, and briefed — entirely on your machine.

![Stack](https://img.shields.io/badge/AI-Mistral%207B%20%28Ollama%29-blueviolet) ![Backend](https://img.shields.io/badge/Backend-FastAPI-009688) ![Frontend](https://img.shields.io/badge/Frontend-React%20%2B%20Vite-61DAFB) ![DB](https://img.shields.io/badge/Database-SQLite-003B57) ![License](https://img.shields.io/badge/License-MIT-green)

---

## What is Lens?

Lens is a locally-run market intelligence tool that continuously monitors **Dev.to, GitHub, Hacker News, RSS feeds, and NewsAPI** for signals on a topic you define.

A local **Mistral 7B** model (via Ollama) scores and summarizes each signal for relevance, urgency, and competitor mentions. Every morning at 7am, it generates a written brief. No paid AI APIs. No cloud. No GPU required.

---

## Features

- **Live Signal Feed** — real-time stream of scored signals via SSE, filterable by source, priority, and time
- **Priority Scoring** — Mistral rates each signal for relevance and urgency on a 1–10 scale
- **Morning Brief** — auto-generated daily summary at 7am, with Read Aloud via the Web Speech API
- **Competitor Radar** — surfaces signals that mention companies you track, grouped by competitor
- **30-Day Trends** — area chart of signal volume over time + top signals ranked by relevance × urgency
- **Ask Lens** — chat interface backed by Mistral; ask questions about your topic and get grounded answers
- **Pinned Signals** — bookmark important signals that persist across daily resets
- **Profile Config** — set your topic, keywords, and competitors from the UI

---

## Architecture

```
Scrapers → signals table (raw)
              ↓
         Mistral (Ollama) → insights table (scored, summarized)
              ↓
         APScheduler (7am) → briefs table
              ↓
         FastAPI → React frontend (REST + SSE)
```

Data flows one way. Scrapers write raw signals; Mistral enriches them into insights; the API serves them to the frontend.

---

## Tech Stack

| Layer      | Technology                          |
|------------|-------------------------------------|
| AI         | Ollama + Mistral 7B (local, CPU)    |
| Backend    | FastAPI + Python                    |
| Database   | SQLite                              |
| Scheduler  | APScheduler                         |
| Frontend   | React + Vite + Recharts             |
| Sources    | Dev.to, GitHub, HN Algolia, RSS, NewsAPI |

---

## Getting Started

### Prerequisites

- Python 3.10+
- Node.js 18+
- [Ollama](https://ollama.com) installed

### 1. Pull the model (one-time, ~4GB)

```bash
ollama pull mistral
```

### 2. Start Ollama

```bash
ollama serve
```

### 3. Start the backend

```bash
cd lens/backend
pip install -r requirements.txt
cp .env.example .env        # add your API keys (see below)
uvicorn main:app --reload --port 8000
```

### 4. Start the frontend

```bash
cd lens/frontend
npm install
npm run dev                 # http://localhost:5173
```

---

## Environment Variables

Create `lens/backend/.env` from `.env.example` and fill in:

```env
DEVTO_API_KEY=your_devto_key
GITHUB_TOKEN=your_github_token
NEWS_API_KEY=your_newsapi_key
```

Dev.to and GitHub tokens are free. NewsAPI has a free tier. RSS and Hacker News require no keys.

---

## Project Structure

```
lens/
├── backend/
│   ├── .env
│   ├── config.py           ← Pydantic settings
│   ├── main.py             ← FastAPI entry point + lifespan
│   ├── agent/
│   │   ├── scraper.py      ← 5 source scrapers
│   │   ├── analyzer.py     ← Mistral scoring + brief generation
│   │   └── loop.py         ← APScheduler (scrape every 30min, brief at 7am)
│   ├── db/
│   │   └── database.py     ← SQLite schema + all query helpers
│   └── routers/
│       ├── api.py          ← REST endpoints
│       └── stream.py       ← SSE endpoint /stream/live
└── frontend/
    └── src/
        ├── App.jsx
        ├── index.css       ← Design system (no Tailwind)
        ├── pages/
        │   ├── Dashboard.jsx
        │   ├── Trends.jsx
        │   ├── Brief.jsx
        │   ├── AskLens.jsx
        │   ├── Profile.jsx
        │   ├── Saved.jsx
        │   └── CompetitorRadar.jsx
        ├── components/
        │   ├── SignalItem.jsx
        │   └── Toast.jsx
        ├── hooks/
        │   ├── useInsights.js
        │   └── useToast.js
        └── lib/
            ├── api.js
            └── utils.js
```

---

## Database Schema

```sql
signals  (id, source, title, url, body, score, topic, created_at)

insights (id, signal_id FK, source, title, url, summary, what_it_means,
          action_hint, relevance, urgency, priority, keywords,
          competitors, pinned, created_at)

briefs   (id, date, topic, content, created_at)

profile  (id, topic, keywords, competitors, updated_at)
```

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/insights` | Signal feed (filterable by source, priority, time) |
| `GET` | `/api/insights/stats` | Today vs yesterday counts, by source & priority |
| `GET` | `/api/insights/pinned` | Pinned signals |
| `GET` | `/api/insights/weekly` | 30-day volume for trends chart |
| `GET` | `/api/insights/competitors` | Signals mentioning tracked competitors |
| `PATCH` | `/api/insights/{id}/pin` | Pin or unpin a signal |
| `GET` | `/api/brief/today` | Today's brief (generates if missing) |
| `GET` | `/api/brief/latest` | Most recent brief |
| `POST` | `/api/brief/generate` | Force regenerate today's brief |
| `GET` | `/api/profile` | Get current profile |
| `PUT` | `/api/profile` | Update topic, keywords, competitors |
| `POST` | `/api/ask` | Ask a question → Mistral answer |
| `GET` | `/api/status` | Agent and scheduler status |
| `POST` | `/api/trigger` | Manually trigger a collection cycle |
| `GET` | `/stream/live` | SSE stream of incoming insights |

---

## Design System

Pure CSS custom properties — no Tailwind.

| Token | Value |
|-------|-------|
| Base background | `#000` |
| Card background | `#0a0e1a` |
| Accent (teal) | `#00D4FF` |
| Critical (red) | `#FF4D6D` |
| Medium (amber) | `#FFB547` |
| Low (green) | `#34D399` |
| Display font | Space Grotesk |
| Body font | Inter |

---

## Roadmap

- [ ] Competitor mention extraction in `analyzer.py` (prompt patch ~15 lines)
- [ ] Slack / email delivery for morning briefs
- [ ] Multi-topic support
- [ ] Export signals to CSV / Notion
- [ ] Docker Compose setup for one-command launch

---

## Contributing

Pull requests welcome. For major changes, open an issue first to discuss what you'd like to change.

---

## License

MIT
