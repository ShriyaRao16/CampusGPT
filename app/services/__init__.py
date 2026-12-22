"""All communication with the Gemini API lives here (routes never call Gemini directly)."""
from flask import current_app
from google import genai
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


def generate_reply(mode, history, user_message):
    """Send the conversation to Gemini and return the reply text.

    history: list of ChatMessage rows (oldest first), each with .role and .content
    """
    api_key = current_app.config.get("GEMINI_API_KEY")
    if not api_key:
        raise AIServiceError("The AI service is not configured. Add GEMINI_API_KEY to the .env file.")

    # Gemini expects a list of Content objects with role "user" or "model".
    contents = [
        types.Content(role=m.role, parts=[types.Part.from_text(text=m.content)])
        for m in history
    ]
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=current_app.config["GEMINI_MODEL"],
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=MODES[mode]["prompt"],
                temperature=0.7,
                max_output_tokens=2048,
            ),
        )
    except Exception:
        # The real error goes to the terminal; the student gets a friendly message.
        current_app.logger.exception("Gemini request failed")
        raise AIServiceError("The AI service is temporarily unavailable. Please try again in a moment.")

    text = (response.text or "").strip()
    if not text:
        raise AIServiceError("The AI returned an empty response (it may have been blocked). Try rephrasing your question.")
    return text