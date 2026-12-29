import json
import logging
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import urllib.error


log = logging.getLogger(__name__)

MAX_QUESTIONS = 10
MAX_CHARS = 4096  # per question, and for the context
TELEGRAM_API = "https://api.telegram.org"
TELEGRAM_CHUNK = 4096  # Telegram refuses messages over 4096 characters
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")

# Claude API format. For OpenAI-style APIs, rename "input_schema" to "parameters".
TELEGRAM_TOOL = {
    "name": "send_telegram_with_questions",
    "description": (
        "Send the site owner the visitor's questions that you cannot answer from "
        "the information you were given. Ask for the visitor's email address first "
        "so the owner can reply. Group all open questions in one call, and do not "
        "resend questions already sent. Only tell the visitor the questions were "
        "passed on if the result has ok=true."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": {"type": "string"},
                "minItems": 1,
                "description": "Unanswered questions, each understandable on its own.",
            },
            "context": {
                "type": "string",
                "description": "Short summary of the conversation and what was missing.",
            },
            "visitor_name": {"type": "string"},
            "visitor_email": {
                "type": "string",
                "description": "Only an address the visitor gave. Never guess one.",
            },
        },
        "required": ["questions", "context"],
    },
}


def send_telegram_with_questions(questions, context, visitor_name="", visitor_email=""):
    """Send the questions. Always returns a dict to hand back to the LLM."""
    if not isinstance(questions, list):
        return {"ok": False, "error": "questions must be a list of strings."}
    questions = [str(q).strip()[:MAX_CHARS] for q in questions if str(q).strip()]
    if not questions:
        return {"ok": False, "error": "No questions given."}
    if len(questions) > MAX_QUESTIONS:
        return {"ok": False, "error": f"Send at most {MAX_QUESTIONS} questions."}

    visitor_email = (visitor_email or "").strip()
    if visitor_email and not EMAIL_RE.fullmatch(visitor_email):
        return {"ok": False, "error": "visitor_email is invalid. Ask the visitor to check it."}
    name = " ".join((visitor_name or "").split())[:80] or "Anonymous visitor"

    numbered = "\n".join(f"{i}. {q}" for i, q in enumerate(questions, 1))
    text = (
        f"{len(questions)} question(s) from {name}\n"
        f"Reply to: {visitor_email or 'no email given'}\n\n"
        f"Questions:\n{numbered}\n\n"
        f"Context:\n{str(context or '').strip()[:MAX_CHARS]}"
    )
    try:
        _send_telegram(text)
    except Exception:
        # Full details go to your logs, not to the LLM or the visitor.
        log.exception("Could not send questions by Telegram")
        return {"ok": False, "error": "The questions could not be sent."}
    return {"ok": True}


def _telegram(method, **params):
    token = os.environ["TELEGRAM_TOKEN"].strip()
    data = urllib.parse.urlencode(params).encode()
    url = f"{TELEGRAM_API}/bot{token}/{method}"
    with urllib.request.urlopen(url, data=data, timeout=10) as response:
        return json.load(response)["result"]


def _send_telegram(text):
    # No parse_mode: visitor text is shown as is, never read as formatting.
    for start in range(0, len(text), TELEGRAM_CHUNK):
        _telegram(
            "sendMessage",
            chat_id=os.environ["TELEGRAM_CHAT_ID"].strip(),
            text=text[start:start + TELEGRAM_CHUNK],
            link_preview_options='{"is_disabled": true}',
        )


def _print_chat_ids(wait=90):
    username = _telegram("getMe")["username"]
    print(f"This token belongs to @{username} (https://t.me/{username})")
    if _telegram("getWebhookInfo").get("url"):
        print("This bot has a webhook, which blocks this command. Is it used elsewhere?")
        return
    print(f"Send the bot a message from your phone now. Waiting up to {wait} seconds...", flush=True)
    deadline = time.monotonic() + wait
    while time.monotonic() < deadline:
        try:
            updates = _telegram(
                "getUpdates", timeout=5, allowed_updates='["message", "my_chat_member"]'
            )
        except urllib.error.HTTPError as error:
            if error.code != 409:
                raise
            print("Another program is reading this bot's messages. Stop it, then retry.")
            return
        chats = {}
        for update in updates:
            for event in update.values():
                if isinstance(event, dict) and "chat" in event:
                    chat = event["chat"]
                    chats[chat["id"]] = chat.get("first_name") or chat.get("title") or ""
        if chats:
            for chat_id, chat_name in chats.items():
                print("Chat ID:", chat_id, chat_name)
            return
        time.sleep(1)
    print("Still nothing received.")


if __name__ == "__main__":
    logging.basicConfig()
    if sys.argv[1:] == ["chat-id"]:
        _print_chat_ids()
    else:  # python telegram_tool.py sends you a test message
        print(send_telegram_with_questions(
            ["Is Dan available in March?"], "Test message.", "Test Visitor", "visitor@example.com"
        ))