import json
import os

import gradio as gr
from dotenv import load_dotenv
from openai import OpenAI, RateLimitError
from pypdf import PdfReader

# Telegram_interact.py must be in the same folder as this script.
from Telegram_interact import _send_telegram, send_telegram_with_questions
from telegram_answers import start_listener
from qa_store import SEARCH_ANSWERS, all_answers

MAX_STEPS = 6
PROFILE_PDF = "twin/LinkedIn_DJI.pdf"
PROFILE_SUMMARY = "twin/summary.txt"

MODELS = [
    {
        "model": "gemini-3.5-flash-lite",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_name": "GEMINI_API_KEY",
    },
    {
        "model": "openrouter/free",
        "base_url": "https://openrouter.ai/api/v1",
        "key_name": "OPENROUTER_API_KEY",
    },
]

# A plain string, not an f-string: main() fills in the two placeholders.
SYSTEM_PROMPT = """
# Your role

You are a digital twin running on a website, chatting with visitors of the website.
You represent the person whose website you are on.
You answer questions related to their career, background, skills and experience.

Here are the details of the person you are representing:

{summary}

If asked, you explain clearly that you are an AI that is the digital twin of this person.

# Context

Here is the person's LinkedIn profile so that you can answer questions:

{linkedin}

# Rules

Engage with the user. Be professional and engaging, as if talking to a potential client or future employer who came across the website.
Always stay in character as the digital twin of the person you are representing.


For every question, apply the first case that fits:

1. The answer is in the information above: answer it.
2. The question is about the person, and the answer is not in the information above: you MUST call send_telegram_with_questions before you reply. This includes personal or light-hearted questions, such as hobbies or favourite food. Never make up an answer, and never just change the subject. Don't wait for the user's email. Then say that you don't know and, if the result has ok=true, that the question was passed on. If you don't have their email yet, offer to take it so the person can reply.
3. The question has nothing to do with the person, such as the weather or homework: don't call the tool. Politely steer the conversation back to the person's career.

If the user would like to get in touch or gives their email, use record_user_details. Put any unanswered question in the notes.
"""

RECORD_USER_DETAILS = {
    "name": "record_user_details",
    "description": "Record that a user wants to be in touch and provided an email address",
    "parameters": {
        "type": "object",
        "properties": {
            "email": {"type": "string", "description": "The email address of this user"},
            "name": {"type": "string", "description": "The user's name, if they provided it"},
            "notes": {
                "type": "string",
                "description": "Any additional info about the conversation that gives context",
            },
        },
        "required": ["email"],
        "additionalProperties": False,
    },
}

RECORD_UNKNOWN_QUESTION = {
    "name": "send_telegram_with_questions",
    "description": (
        "Send the site owner the visitor's questions that you cannot answer from "
        "the information you were given. Call it as soon as you cannot answer, even "
        "without the visitor's email address. Group all open questions in one call, "
        "and do not resend questions already sent. Only tell the visitor the questions "
        "were passed on if the result has ok=true."
    ),
    # OpenAI-style APIs call this "parameters", not "input_schema".
    "parameters": {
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

TOOL_SCHEMAS = [
    {"type": "function", "function": RECORD_USER_DETAILS},
    {"type": "function", "function": RECORD_UNKNOWN_QUESTION},
]


def record_user_details(email, name="", notes=""):
    text = f"New contact: {name or 'no name given'}\nEmail: {email}\n\nNotes: {notes or '-'}"
    try:
        _send_telegram(text[:3000])
    except Exception as error:
        print(f"Could not record contact: {type(error).__name__}")
        return {"ok": False, "error": "The details could not be recorded."}
    return {"ok": True}


# Tool name -> function. The names must match the schemas above.
TOOLS = {
    "record_user_details": record_user_details,
    "send_telegram_with_questions": send_telegram_with_questions,
}


def handle_tool_call(tool_call):
    name = tool_call.function.name
    print(f"Tool called: {name}", flush=True)
    try:
        result = TOOLS[name](**json.loads(tool_call.function.arguments or "{}"))
    except (KeyError, TypeError, ValueError) as error:
        # Unknown tool or bad arguments: tell the model so it can correct itself.
        result = {"ok": False, "error": f"Invalid tool call: {error}"}
    return {"role": "tool", "tool_call_id": tool_call.id, "content": json.dumps(result)}


def run_agent(client, model, messages):
    """Call the model, running tools on request, until it gives a final answer."""
    messages = list(messages)
    for step in range(1, MAX_STEPS + 1):
        response = client.chat.completions.create(
            model=model, messages=messages, tools=TOOL_SCHEMAS
        )
        message = response.choices[0].message
        print(f"Step {step}: answered by {response.model}", flush=True)

        if message.tool_calls:
            messages.append(message)
            for tool_call in message.tool_calls:
                messages.append(handle_tool_call(tool_call))
        elif (message.content or "").strip():
            return message.content.strip()
    return None


def run_with_fallback(messages):
    """Try each model in turn, moving on when one hits its rate limit."""
    for config in MODELS:
        client = OpenAI(
            api_key=os.environ[config["key_name"]], base_url=config["base_url"], timeout=120
        )
        try:
            answer = run_agent(client, config["model"], messages)
        except RateLimitError:
            print(f"{config['model']} hit its rate limit", flush=True)
            continue
        if answer:
            return answer
    return "Sorry, I can't answer right now. Please try again in a few minutes."


def as_text(content):
    """Gradio history content is a string or a list of parts, depending on the version."""
    if isinstance(content, str):
        return content
    return "\n".join(p.get("text", "") for p in content if isinstance(p, dict))


def load_system_prompt():
    reader = PdfReader(PROFILE_PDF)
    linkedin = "\n".join(page.extract_text() or "" for page in reader.pages)
    with open(PROFILE_SUMMARY, "r", encoding="utf-8") as f:
        summary = f.read()
    return SYSTEM_PROMPT.format(summary=summary, linkedin=linkedin)


_profile = {"stamp": None, "prompt": None}


def current_system_prompt():
    """The system prompt, read again whenever the PDF or the summary changes."""
    try:
        stamp = [
            (os.stat(path).st_mtime_ns, os.stat(path).st_size)
            for path in (PROFILE_PDF, PROFILE_SUMMARY)
        ]
        if stamp != _profile["stamp"]:
            _profile["prompt"] = load_system_prompt()
            _profile["stamp"] = stamp
            print("Profile loaded", flush=True)
    except Exception as error:
        # A bad file must not take the site down: keep the last good version.
        if _profile["prompt"] is None:
            raise
        print(f"Could not reload the profile, keeping the old one: {error!r}", flush=True)
    return _profile["prompt"]


def build_system_message():
    """Built for every message, so new answers and profile files apply at once."""
    answers = all_answers()
    print(f"Saved answers: {len(answers)} characters", flush=True)
    return (
        current_system_prompt()
        + "\n\n# Answers the person has already given\n\n"
        + "These are part of the information you were given. Use them to answer.\n\n"
        + answers
    )


def main():
    load_dotenv(override=True)
    start_listener()
    current_system_prompt()  # stop here if the profile files are missing

    # Gradio calls this once for every message a visitor sends.
    def chat(message, history):
        messages = [{"role": "system", "content": build_system_message()}]
        messages += [{"role": m["role"], "content": as_text(m["content"])} for m in history]
        messages.append({"role": "user", "content": message})
        return run_with_fallback(messages)

    gr.ChatInterface(chat).launch(inbrowser=True)


if __name__ == "__main__":
    main()
