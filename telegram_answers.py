"""Save an answer by replying to the bot's question in Telegram.

Runs in the background of digital_twin.py:
    from telegram_answers import start_listener
    start_listener()      # in main(), after load_dotenv()
"""
import os
import re
import threading
import time

from qa_store import add_answer, delete_answer
from Telegram_interact import _telegram

HELP = (
    "To save an answer, reply to one of my question messages: "
    "press and hold it (or swipe it), choose Reply, and write your answer.\n"
    "To remove one, send /delete and its number."
)


def _extract_question(text):
    """Get the question(s) back from a message sent by send_telegram_with_questions."""
    match = re.search(r"\nQuestions:\n(.+?)(?:\n\nContext:|\Z)", text, re.DOTALL)
    if not match:
        return ""
    questions = re.split(r"(?:\A|\n)\d+\. ", match.group(1))
    return " / ".join(q.strip() for q in questions if q.strip())


def handle_message(message):
    """Return the text to send back, or None to stay silent."""
    # Only the owner may add answers. Anyone can find and message the bot.
    if str(message["chat"]["id"]) != os.environ["TELEGRAM_CHAT_ID"].strip():
        return None

    text = message.get("text", "").strip()
    command = re.fullmatch(r"/delete\s+(\d+)", text)
    if command:
        return "Deleted." if delete_answer(int(command[1])) else "No answer with that number."

    original = message.get("reply_to_message", {})
    question = ""
    if original.get("from", {}).get("is_bot"):
        question = _extract_question(original.get("text", ""))
    if not question or not text or text.startswith("/"):
        return HELP

    answer_id = add_answer(question, text)
    return f"Saved as answer {answer_id}.\n\nQ: {question[:500]}\nA: {text[:500]}\n\nTo undo: /delete {answer_id}"


def _listen():
    offset = 0
    while True:
        try:
            updates = _telegram(
                "getUpdates", offset=offset, timeout=5, allowed_updates='["message"]'
            )
            for update in updates:
                offset = update["update_id"] + 1  # move on even if this one fails
                reply = handle_message(update["message"]) if "message" in update else None
                if reply:
                    _telegram("sendMessage", chat_id=update["message"]["chat"]["id"], text=reply)
        except Exception as error:
            print(f"Telegram listener: {error!r}, retrying", flush=True)
            time.sleep(5)


def start_listener():
    threading.Thread(target=_listen, daemon=True).start()
    print("Listening for answers on Telegram", flush=True)
