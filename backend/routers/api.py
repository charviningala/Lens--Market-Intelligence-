"""
routers/api.py — REST endpoints for Lens
Bridges HTTP calls to database + analyzer functions.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from datetime import date

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agent.loop import run_daily_brief  # Fixed import path (removed 'backend.')
from db.database import (
    get_insights, get_pinned_insights, set_pinned,
    get_stats, get_weekly_volume, get_competitor_signals,
    get_brief, get_latest_brief, save_brief,
    get_profile, update_profile,
)
from agent.analyzer import generate_morning_brief, answer_question

router = APIRouter()


# ── Insights ──────────────────────────────────────────────────────────────────

@router.get("/insights")
def read_insights(limit: int = 100, since_hours: int = None,
                  source: str = None, min_priority: int = None):
    return get_insights(limit=limit, since_hours=since_hours,
                        source=source, min_priority=min_priority)


@router.get("/insights/stats")
def read_stats():
    return get_stats()


@router.get("/insights/pinned")
def read_pinned():
    return get_pinned_insights()


@router.get("/insights/weekly")
def read_weekly():
    return get_weekly_volume()


@router.get("/insights/competitors")
def read_competitor_signals():
    return get_competitor_signals()


@router.patch("/insights/{insight_id}/pin")
def pin_insight(insight_id: int, pinned: bool = True):
    set_pinned(insight_id, pinned)
    return {"id": insight_id, "pinned": pinned}


@router.delete("/insights/{insight_id}/pin")
def unpin_insight(insight_id: int):
    set_pinned(insight_id, False)
    return {"id": insight_id, "pinned": False}


# ── Briefs ────────────────────────────────────────────────────────────────────

@router.get("/brief/today")
def read_today_brief():
    today = date.today().isoformat()
    brief = get_brief(today)
    if not brief:
        profile = get_profile()
        content = generate_morning_brief(topic=profile.get("topic", "AI"))
        save_brief(today, content)
        brief = {"date": today, "content": content}
    return brief


@router.get("/brief/latest")
def read_latest_brief():
    brief = get_latest_brief()
    if not brief:
        raise HTTPException(status_code=404, detail="No briefs yet")
    return brief


@router.post("/brief/generate")
def force_brief():
    """Generate a new brief and send email notification."""
    try:
        # This will generate the brief and send the email
        run_daily_brief()
        return {"status": "success", "message": "Brief generation triggered and email sent"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ── Profile ───────────────────────────────────────────────────────────────────

@router.get("/profile")
def read_profile():
    return get_profile()


class ProfileUpdate(BaseModel):
    topic: str
    keywords: list[str]
    competitors: list[str]


@router.put("/profile")
def write_profile(body: ProfileUpdate):
    update_profile(body.topic, body.keywords, body.competitors)
    return get_profile()


# ── Ask Lens ──────────────────────────────────────────────────────────────────

class AskBody(BaseModel):
    question: str


@router.post("/ask")
def ask(body: AskBody):
    profile = get_profile()
    answer = answer_question(body.question, topic=profile.get("topic", "AI"))
    return {"question": body.question, "answer": answer}


# ── Agent control ─────────────────────────────────────────────────────────────

@router.get("/status")
def agent_status():
    try:
        from agent.loop import scheduler
        jobs = [{"id": j.id, "next_run": str(j.next_run_time)} for j in scheduler.get_jobs()]
        return {"running": scheduler.running, "jobs": jobs}
    except Exception as e:
        return {"running": False, "error": str(e)}


@router.post("/trigger")
def trigger_collection():
    try:
        from agent.loop import run_collection_cycle
        run_collection_cycle()
        return {"status": "triggered"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))