"""
main.py
───────
The FastAPI application entry point.

STARTUP SEQUENCE:
  1. FastAPI app is created
  2. CORS middleware added (allows React frontend to talk to this backend)
  3. Routers registered (/api and /stream)
  4. On startup event: DB initialized + scheduler started
  5. On shutdown event: scheduler stopped cleanly

HOW TO RUN:
  1. Install Ollama: https://ollama.ai
  2. In terminal 1:  ollama serve
  3. In terminal 2:  ollama pull mistral   (one-time, ~4GB download)
  4. Copy .env.example to .env and fill in your API keys
  5. In terminal 3:  pip install -r requirements.txt
  6. In terminal 3:  uvicorn main:app --reload --port 8000

  Then open http://localhost:8000/docs for the interactive API explorer.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from db.database import init_db
from agent.loop import start_scheduler, stop_scheduler
from routers.api import router as api_router
from routers.stream import router as stream_router


# inside the startup/lifespan function:


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI's lifespan handler — runs setup on startup, cleanup on shutdown.
    This is the modern replacement for @app.on_event("startup").
    """
    # ── STARTUP ──────────────────────────────────────────────────────────────
    print("\n🌿 Starting Lens backend...")

    # Initialize SQLite database and create tables if needed
    init_db()

    # Start the background scheduler (scraping + analysis cycles)
    start_scheduler()

    print("Lens backend ready at http://localhost:8000")
    print("API docs at http://localhost:8000/docs\n")

    yield  # app runs here

    # ── SHUTDOWN ─────────────────────────────────────────────────────────────
    print("Shutting down Lens backend...")
    stop_scheduler()


# ── CREATE APP ────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Lens — Market Intelligence API",
    description="Agentic market intelligence powered by local Mistral AI",
    version="1.0.0",
    lifespan=lifespan,
)


# ── CORS MIDDLEWARE ───────────────────────────────────────────────────────────
# Allows the React frontend (running on a different port) to call this API.
# In production, replace "*" with your actual frontend domain.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── REGISTER ROUTERS ──────────────────────────────────────────────────────────

app.include_router(api_router, prefix="/api")
app.include_router(stream_router)

# ── ROOT ENDPOINT ─────────────────────────────────────────────────────────────
@app.get("/")
def root():
    return {
        "app": "Lens",
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "insights": "/api/insights",
            "stats": "/api/insights/stats",
            "brief": "/api/brief/today",
            "profile": "/api/profile",
            "ask": "/api/ask",
            "live_stream": "/stream/live",
            "status": "/api/status",
            "trigger": "/api/trigger",
        }
    }
