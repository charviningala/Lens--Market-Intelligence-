"""
agent/loop.py
-------------
The heartbeat of Lens -- runs the scrape -> analyze cycle on a schedule.

HOW APSCHEDULER WORKS:
  APScheduler is a lightweight Python task scheduler -- no Redis, no Celery.
  We define jobs with intervals, and it runs them in background threads.
  Perfect for our use case since everything runs on one machine.

SCHEDULE:
  Every 30 min -> collect_all_signals() + process_pending_signals()
  Every 24 hrs -> generate_morning_brief()
  On startup   -> runs immediately so you don't wait 30 min for first data
"""

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger
from datetime import datetime

from config import get_settings
from agent.scraper import collect_all_signals
from agent.analyzer import process_pending_signals, generate_morning_brief
from db.database import get_profile
from agent.notifier import send_brief_email

settings = get_settings()

# Global scheduler instance (started once when FastAPI boots)
scheduler = BackgroundScheduler()


def run_collection_cycle():
    """
    One full cycle: scrape all sources -> analyze new signals.
    This is what runs every 30 minutes.
    """
    print(f"\n{'='*50}")
    print(f" Agent cycle started at {datetime.utcnow().strftime('%H:%M:%S UTC')}")
    print(f"{'='*50}")

    try:
        # Step 1: Collect raw signals from all sources
        total_collected = collect_all_signals()

        # Step 2: Send new signals through Mistral for analysis
        if total_collected > 0:
            process_pending_signals()
        else:
            print("  No new signals -- nothing to analyze")

    except Exception as e:
        print(f" Agent cycle error: {e}")

    print(f"{'='*50}\n")


def run_daily_brief():
    """Generates the morning brief and sends it via email. Runs at 7am UTC every day."""
    print(f" Generating daily morning brief at {datetime.utcnow().strftime('%H:%M:%S UTC')}...")
    
    try:
        profile = get_profile()
        topic = profile.get("topic", settings.default_topic)
        
        # Generate the brief
        brief_text = generate_morning_brief(topic)
        
        # Only send email if we got a valid brief
        if brief_text and brief_text != "No insights available for brief generation.":
            today = datetime.utcnow().strftime("%Y-%m-%d")
            
            # Send the email
            email_sent = send_brief_email(brief_text, today)
            
            if email_sent:
                print(f"  [OK] Morning brief generated and emailed for {today}")
            else:
                print(f"  [WARN] Morning brief generated but email failed or disabled for {today}")
        else:
            print(f"  [FAIL] No brief generated - insufficient insights for {datetime.utcnow().strftime('%Y-%m-%d')}")
            
    except Exception as e:
        print(f" Brief generation error: {e}")


def start_scheduler():
    """
    Starts the background scheduler.
    Called once when FastAPI app starts up.
    """
    interval = settings.agent_interval_minutes

    # -- Job 1: Collection cycle every N minutes ------------------------------
    scheduler.add_job(
        run_collection_cycle,
        trigger=IntervalTrigger(minutes=interval),
        id="collection_cycle",
        name="Collect and analyze signals",
        replace_existing=True,
        max_instances=1,  # prevents overlap if a cycle takes longer than expected
    )

    # -- Job 2: Morning brief at 7am UTC daily --------------------------------
    scheduler.add_job(
        run_daily_brief,
        trigger=CronTrigger(hour=7, minute=0),
        id="morning_brief",
        name="Generate morning brief",
        replace_existing=True,
        max_instances=1,
    )

    scheduler.start()
    print(f" Scheduler started -- agent cycle every {interval} minutes")

    # Run the first collection immediately so there's data right away
    # We run it in a separate thread to not block app startup
    import threading
    t = threading.Thread(target=run_collection_cycle, daemon=True)
    t.start()
    print(" Initial collection cycle started in background")


def stop_scheduler():
    """Called when FastAPI shuts down."""
    if scheduler.running:
        scheduler.shutdown()
        print(" Scheduler stopped")


def get_scheduler_status() -> dict:
    """Returns current scheduler state -- used by the /status API endpoint."""
    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id": job.id,
            "name": job.name,
            "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
        })
    return {
        "running": scheduler.running,
        "jobs": jobs,
    }