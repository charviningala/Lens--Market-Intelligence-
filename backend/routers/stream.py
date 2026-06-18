"""
routers/stream.py
─────────────────
Server-Sent Events (SSE) endpoint for real-time signal streaming.

WHY SSE OVER WEBSOCKETS?
  WebSockets are bidirectional — great for chat apps.
  SSE is one-directional (server → client) — perfect for live feeds.
  SSE is simpler, works over plain HTTP, and auto-reconnects.
  For a dashboard that just *receives* live data, SSE is the right choice.

HOW SSE WORKS:
  1. Browser opens a connection to /stream/live
  2. Server keeps the connection open
  3. Whenever new insights exist, server pushes "data: {...}\n\n"
  4. Browser's EventSource API fires an event with the data
  5. React updates the UI

POLLING STRATEGY:
  We check the DB every 5 seconds for new insights.
  If found, we push them to the client.
  This is efficient — no complex pub/sub needed for a single-user app.
"""

import json
import asyncio
from datetime import datetime, timedelta
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from db.database import get_latest_insights

router = APIRouter(prefix="/stream", tags=["stream"])

# Track which insight IDs have already been sent to avoid re-sending
_sent_ids: set[int] = set()


async def _event_generator():
    """
    Async generator that yields SSE-formatted events.

    SSE FORMAT:
      Each event is: "data: <json_string>\n\n"
      The double newline signals the end of one event.
      The browser's EventSource parses this automatically.
    """
    # Send a heartbeat immediately so the browser knows the connection is alive
    yield f"data: {json.dumps({'type': 'connected', 'message': 'Lens stream connected'})}\n\n"

    while True:
        try:
            # Fetch latest insights
            insights = get_latest_insights(limit=50)

            # Find ones we haven't sent yet
            new_insights = [i for i in insights if i["id"] not in _sent_ids]

            for insight in new_insights:
                _sent_ids.add(insight["id"])
                event_data = {
                    "type": "insight",
                    "data": insight
                }
                yield f"data: {json.dumps(event_data)}\n\n"

            # Send a heartbeat every 30 seconds to keep the connection alive
            # (browsers/proxies close idle connections)
            yield f"data: {json.dumps({'type': 'heartbeat', 'ts': datetime.utcnow().isoformat()})}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

        # Check for new insights every 5 seconds
        await asyncio.sleep(5)


@router.get("/live")
async def live_stream():
    """
    SSE endpoint. Frontend connects here once and receives a live feed.

    CORS headers are needed because the browser (React on port 5173)
    is connecting to the backend (FastAPI on port 8000).
    """
    return StreamingResponse(
        _event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # disables nginx buffering if deployed behind nginx
        }
    )
    