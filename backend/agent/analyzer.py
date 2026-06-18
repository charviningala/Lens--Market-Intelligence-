"""
agent/analyzer.py
─────────────────
Sends raw signals to local Mistral 7B (via Ollama) for AI processing.

HOW MISTRAL IS USED HERE:
  We don't ask Mistral open-ended questions — that's slow and unpredictable.
  Instead, we give it a tightly structured prompt that asks for JSON back.
  This makes parsing reliable and keeps response time manageable on CPU.

TYPICAL FLOW:
  1. Take an unprocessed signal (title + body + source)
  2. Build a prompt asking Mistral to score it and summarize it
  3. Parse the JSON response
  4. Save the insight to the DB

PERFORMANCE ON CPU (no GPU):
  Mistral 7B: ~5-15 seconds per signal on a modern CPU
  Since this runs in the background every 30 minutes, that's totally fine.
  We process up to 20 signals per cycle — so max ~5 minutes of processing.
"""

import json
import httpx
import re
from datetime import datetime
from config import get_settings
from db.database import get_profile,get_unprocessed_signals, insert_insight, insert_brief, get_latest_insights

settings = get_settings()
OLLAMA_URL = f"{settings.ollama_base_url}/api/generate"


def _ask_mistral(prompt: str) -> str:
    """
    Sends a prompt to the local Ollama server and returns the response text.

    HOW OLLAMA WORKS:
      Ollama runs as a local HTTP server (port 11434).
      We POST a prompt and get a streamed or complete response.
      We use stream=False for simplicity — waits for full response.
    """
    try:
        response = httpx.post(
            OLLAMA_URL,
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.7,    # low temp = more consistent, less creative
                    "num_predict": 300,    # max tokens in response (keeps it fast)
                            # max tokens in response (keeps it fast)

                }
            },
            timeout=200.0  # CPU inference can take up to 200 seconds
        )
        response.raise_for_status()
        return response.json().get("response", "")
    except Exception as e:
        print(f"  Ollama error: {e}")
        return ""


def _extract_json(text: str) -> dict:
    """
    Extracts JSON from Mistral's response.
    Mistral sometimes wraps JSON in ```json ... ``` blocks, so we handle both.
    """
    # Try to find JSON block in markdown code fences
    match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if match:
        text = match.group(1)

    # Otherwise try to find raw JSON object
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        text = match.group(0)

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {}

def analyze_signal(signal: dict, topic: str) -> bool:
    """
    Processes a single signal through Mistral.
    Returns True if insight was successfully created.

    THE PROMPT STRATEGY:
      We give Mistral clear context about what we need,
      strict JSON format instructions, and bounded scoring (1-10).
      This is much more reliable than free-form generation.
    """
    profile = get_profile() or {}
    profile_competitors = profile.get("competitors", [])
    
    # Get competitors from profile with exact casing
    competitor_list = profile_competitors if profile_competitors else []
    
    if competitor_list:
        # Build a very explicit instruction for competitor extraction
        competitor_names_formatted = ", ".join([f'"{c}"' for c in competitor_list])
        competitors_instruction = f"""
CRITICAL: Extract competitor mentions from the signal.

Configured competitors (ONLY these exact names): {competitor_names_formatted}

Rules:
1. ONLY return names from the configured competitors list above
2. Check if the competitor name appears EXACTLY as configured (case-sensitive)
3. Check for common variations (e.g., "OpenAI" appears as "OpenAI", "Open AI", "OpenAi")
4. If a competitor is mentioned, include it in the array
5. If NONE are mentioned, return an empty array []
6. DO NOT include any competitor not in the configured list
7. DO NOT guess or infer - only include if explicitly mentioned

Examples:
- If signal mentions "OpenAI announced...", return ["OpenAI"]
- If signal mentions "OpenAI and Anthropic...", return ["OpenAI", "Anthropic"]
- If signal mentions "Google's new model...", return ["Google"]
- If signal mentions "AI company", but no configured competitor, return []
"""
    else:
        competitors_instruction = "No competitors configured. Always return [] for competitors_mentioned."

    # Build the prompt with competitor names to look for
    prompt = f"""You are an intelligence analyst. Analyze this signal for someone tracking the topic: "{topic}".

Signal:
Title: {signal['title']}
Source: {signal['source']}
Content: {(signal.get('body') or '')[:400]}
Engagement score: {signal.get('score', 0)}

Respond ONLY with a valid JSON object in this exact format (no extra text):
{{
  "relevance": <integer 1-10, how relevant to the topic>,
  "urgency": <integer 1-10, how time-sensitive this is>,
  "summary": "<one sentence plain English summary>",
  "what_it_means": "<one sentence explaining why this matters for someone in this space>",
  "action_hint": "<one concrete thing the reader could do with this information>",
  "competitors_mentioned": <array of competitor names that appear in this signal>
}}

{competitors_instruction}

Remember: ONLY return configured competitors that are explicitly mentioned in the signal text."""

    raw_response = _ask_mistral(prompt)
    if not raw_response:
        return False

    data = _extract_json(raw_response)

    # Validate we got all required fields
    required = ["relevance", "urgency", "summary", "what_it_means", "action_hint", "competitors_mentioned"]
    if not all(k in data for k in required):
        print(f"  Incomplete analysis for signal {signal['id']}, skipping")
        return False

    # Clamp scores to 1-10 range in case Mistral goes out of bounds
    relevance = max(1, min(10, int(data["relevance"])))
    urgency = max(1, min(10, int(data["urgency"])))

    # Extract and validate competitors
    competitors = data.get("competitors_mentioned", [])
    if not isinstance(competitors, list):
        competitors = []
    
    # Clean and validate competitors against the configured list
    validated_competitors = []
    if profile_competitors:
        # Create a set of lowercase competitor names for case-insensitive matching
        competitor_lower_map = {c.lower(): c for c in profile_competitors}
        
        for comp in competitors:
            if not comp or not isinstance(comp, str):
                continue
            comp_clean = comp.strip()
            if not comp_clean:
                continue
            
            # Check if this competitor is in our configured list (case-insensitive)
            comp_lower = comp_clean.lower()
            if comp_lower in competitor_lower_map:
                # Use the exact casing from the profile
                validated_competitors.append(competitor_lower_map[comp_lower])
            else:
                # Try to find partial matches (e.g., "Open AI" vs "OpenAI")
                for configured_comp in profile_competitors:
                    configured_lower = configured_comp.lower()
                    # Check if the cleaned competitor contains the configured name or vice versa
                    if (configured_lower in comp_lower or comp_lower in configured_lower):
                        validated_competitors.append(configured_comp)
                        break
    
    # Remove duplicates while preserving order
    validated_competitors = list(dict.fromkeys(validated_competitors))
    
    # Log what was found
    if validated_competitors:
        print(f"  Found competitors: {', '.join(validated_competitors)}")
    else:
        print(f"  No competitors found in this signal")

    insert_insight(
        signal_id=signal["id"],
        relevance=relevance,
        urgency=urgency,
        summary=data["summary"],
        what_it_means=data["what_it_means"],
        action_hint=data["action_hint"],
        competitors_mentioned=validated_competitors,
    )
    
    print(f"  [OK] Insight created | relevance={relevance} urgency={urgency} | {signal['title'][:60]}...")
    return True

def process_pending_signals() -> int:
    """
    Fetches all unprocessed signals and runs them through Mistral.
    Called by the agent loop after every scraping cycle.
    """
    signals = get_unprocessed_signals(limit=20)

    if not signals:
        print("  No new signals to analyze")
        return 0

    print(f" Analyzing {len(signals)} signals with Mistral...")
    success = 0
    topic = signals[0].get("topic", settings.default_topic)

    for signal in signals:
        if analyze_signal(signal, topic):
            success += 1

    print(f"Analysis complete: {success}/{len(signals)} insights created")
    return success


def generate_morning_brief(topic: str) -> str:
    """
    Synthesizes the last 24 hours of insights into a morning brief.
    Called once per day by the scheduler.

    HOW IT WORKS:
      1. Fetches the top 10 highest-priority insights from the last day
      2. Formats them into a context block
      3. Asks Mistral to write a structured intelligence brief
      4. Saves the brief to the DB
    """
    insights = get_latest_insights(limit=10)
    if not insights:
        return "No insights available for brief generation."

    # Build a summary block of the top insights for context
    insight_block = ""
    for i, ins in enumerate(insights[:10], 1):
        insight_block += f"{i}. [{ins['source'].upper()}] {ins['title']}\n"
        insight_block += f"   Summary: {ins['summary']}\n"
        insight_block += f"   Means: {ins['what_it_means']}\n\n"

    prompt = f"""You are writing a daily intelligence brief for someone tracking: "{topic}".

Here are today's top signals:

{insight_block}

Write a structured morning brief with these exact sections:
1. TOP STORY (the single most important development and why)
2. THIS WEEK'S SHIFT (a notable trend or change in the landscape)
3. OPPORTUNITY SPOTTED (a gap or opening this person could act on)
4. WATCH THIS (something that might become important soon)

Keep each section to 2-3 sentences. Be direct, specific, and actionable.
Write for someone who is a founder or product builder in this space."""

    brief_text = _ask_mistral(prompt)

    if brief_text:
        today = datetime.utcnow().strftime("%Y-%m-%d")
        insert_brief(date=today, topic=topic, content=brief_text)
        print(f"  Morning brief generated for {today}")

    return brief_text or "Brief generation failed."


def answer_question(question: str, topic: str) -> str:
    """
    Powers the 'Ask Lens' feature — natural language Q&A over your signals.

    IMPORTANT: Mistral only sees signals that have been collected.
    It cannot answer from general knowledge — only from your actual data.
    This prevents hallucination and keeps answers grounded.
    """
    insights = get_latest_insights(limit=30)

    if not insights:
        return "No signals collected yet. Run the agent first."

    # Build context from recent insights
    context = ""
    for ins in insights[:20]:
        context += f"- [{ins['source']}] {ins['title']}: {ins['summary']}\n"

    prompt = f"""You are an intelligence assistant. Answer the following question using ONLY the signals provided below.
If the answer is not in the signals, say "I don't have enough data on that yet."

Topic being tracked: {topic}

Recent signals:
{context}

Question: {question}

Answer concisely in 3-5 sentences, citing specific signals where relevant."""

    return _ask_mistral(prompt) or "Could not generate a response."