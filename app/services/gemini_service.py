import time

from flask import current_app
from google import genai
from google.genai import errors as genai_errors
from google.genai import types

# One entry per assistant mode. The system prompt controls the AI's behaviour.
COMMON_RULES = (
    "You are CampusGPT, a friendly assistant for college students. "
    "Keep answers clear, practical and well organised. Use short paragraphs and simple lists. "
    "Never invent campus-specific facts such as menus, timetables, phone numbers or fees; "
    "if asked, say you don't have that information and suggest checking the Food & Dining "
    "or Lost & Found sections of CampusGPT or official college sources. "
)

MODES = {
    "study": {
        "label": "Study",
        "icon": "bi-book",
        "prompt": COMMON_RULES + "You are in STUDY mode: explain academic concepts step by step with "
                  "simple examples, help with exam preparation, and create realistic study plans.",
        "starters": [
            "Explain Fourier transform in simple words",
            "Make a 5-day revision plan for my digital electronics exam",
            "Give me 5 practice questions on operational amplifiers",
        ],
    },
    "coding": {
        "label": "Coding",
        "icon": "bi-code-slash",
        "prompt": COMMON_RULES + "You are in CODING mode: explain programming concepts for beginners, "
                  "debug code the student pastes (explain the cause, then show the fix), and teach good practice. "
                  "Put code inside triple-backtick blocks.",
        "starters": [
            "What is the difference between a list and a tuple in Python?",
            "Explain how a Flask route works",
            "Why does my code say 'IndexError: list index out of range'?",
        ],
    },
    "career": {
        "label": "Career",
        "icon": "bi-briefcase",
        "prompt": COMMON_RULES + "You are in CAREER mode: guide students on internships, resumes, "
                  "interview preparation (ask practice questions one at a time and give feedback) and career roadmaps.",
        "starters": [
            "Give me a 3-month roadmap to become a software developer",
            "Ask me a mock interview question for a Python internship",
            "What should a fresher's resume include?",
        ],
    },
    "productivity": {
        "label": "Productivity",
        "icon": "bi-calendar-check",
        "prompt": COMMON_RULES + "You are in PRODUCTIVITY mode: help students plan their time, build "
                  "schedules, break big tasks into steps, and form sustainable study habits.",
        "starters": [
            "Plan my day: 6 hours of study, a gym session and a club meeting",
            "How do I stop procrastinating before exams?",
            "Create a weekly timetable for 5 subjects",
        ],
    },
}


class AIServiceError(Exception):
    """Raised with a message that is safe to show to the user."""


# Temporary Google problems where waiting a moment and retrying can help.
# (429 is NOT here: when the quota is used up, retrying only wastes more of it.)
RETRYABLE_CODES = {500, 503, 504}

REQUEST_TIMEOUT_MS = 20000   # one request may take at most 20 seconds
MAX_TOTAL_SECONDS = 40       # the whole attempt (all models) gives up after this long


def _friendly_error(code):
    """Turn an HTTP status code from Google into a message a student can understand."""
    if code == 429:
        return "Too many requests right now (free-tier limit reached). Please wait a minute and try again."
    if code in (400, 401, 403):
        return "The AI request was rejected. Check that GEMINI_API_KEY in your .env file is valid."
    if code == 404:
        return "The AI model was not found. Check GEMINI_MODEL in your .env file."
    return "Google's AI model is very busy or slow right now. Please try again in a few seconds."


def generate_reply(mode, history, user_message):
    """Send the conversation to Gemini and return the reply text.

    It tries the main model first, then any fallback models from the .env file.
    history: list of ChatMessage rows (oldest first), each with .role and .content
    """
    api_key = current_app.config.get("GEMINI_API_KEY")
    if not api_key:
        raise AIServiceError("The AI service is not configured. Add GEMINI_API_KEY to the .env file.")

    # Gemini expects a list of Content objects with the role "user" or "model".
    contents = [
        types.Content(role=m.role, parts=[types.Part.from_text(text=m.content)])
        for m in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    config = types.GenerateContentConfig(
        system_instruction=MODES[mode]["prompt"],
        temperature=0.7,
        max_output_tokens=2048,
    )

    # attempts=1 switches off the SDK's own hidden retries (they caused the long waits).
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=REQUEST_TIMEOUT_MS,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    models_to_try = [current_app.config["GEMINI_MODEL"]] + current_app.config["GEMINI_FALLBACK_MODELS"]
    started = time.monotonic()
    last_code = None   # remembers the most useful error code to show if everything fails

    for model in models_to_try:
        for attempt in range(2):
            if time.monotonic() - started > MAX_TOTAL_SECONDS:
                raise AIServiceError(_friendly_error(last_code))   # out of time: stop waiting

            call_start = time.monotonic()
            try:
                response = client.models.generate_content(model=model, contents=contents, config=config)

            except genai_errors.APIError as exc:
                current_app.logger.warning("Gemini model '%s' returned %s (attempt %d)", model, exc.code, attempt + 1)

                # A "model not found" (404) must never hide a quota (429) or busy (503) error.
                if exc.code != 404 or last_code is None:
                    last_code = exc.code

                if exc.code in (404, 429):
                    break                      # model missing or quota used up: go to the next model
                if exc.code in RETRYABLE_CODES:
                    if attempt == 0:
                        time.sleep(1.5)        # wait a moment, then retry the same model once
                    continue
                raise AIServiceError(_friendly_error(exc.code))   # key problems: retrying won't help

            except Exception:
                # Usually a timeout: this model is too slow, so move on to the next one.
                current_app.logger.exception("Gemini model '%s' failed (timeout or network)", model)
                break

            text = (response.text or "").strip()
            if not text:
                raise AIServiceError("The AI returned an empty response (it may have been blocked). Try rephrasing your question.")
            current_app.logger.info("Gemini '%s' answered in %.1f seconds", model, time.monotonic() - call_start)
            return text

    raise AIServiceError(_friendly_error(last_code))