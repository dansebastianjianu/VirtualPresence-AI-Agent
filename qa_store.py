"""Questions Dan has already answered, stored in SQLite and searchable by the LLM.

Command line:
  python qa_store.py add             add a question and answer (asks for both)
  python qa_store.py list            show everything
  python qa_store.py search WORDS    try a search
  python qa_store.py delete ID       remove an entry
  python qa_store.py backup FILE     copy the database, safe while the twin runs
"""
import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

# The container sets QA_DB to a file in its storage volume.
DB_PATH = Path(os.environ.get("QA_DB") or Path(__file__).with_name("qa.db"))
MAX_RESULTS = 5

SEARCH_ANSWERS = {
    "name": "search_answers",
    "description": (
        "Search the answers the person has already given to earlier questions. "
        "Call it when the answer is not in the information you were given, before "
        "deciding that you don't know. Results are keyword matches and may be "
        "irrelevant: only use one that really answers the question."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "keywords": {
                "type": "string",
                "description": (
                    "Important words and synonyms, in both French and English, "
                    "e.g. 'préavis disponibilité notice period availability'."
                ),
            }
        },
        "required": ["keywords"],
    },
}


def _connect():
    db = sqlite3.connect(DB_PATH)
    # FTS5 is SQLite's built-in text search. This tokenizer ignores accents and case.
    db.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS qa USING fts5("
        "question, answer, tokenize = 'unicode61 remove_diacritics 2')"
    )
    return db


def add_answer(question, answer):
    """Save an answer and return its ID."""
    question, answer = question.strip(), answer.strip()
    if not question or not answer:
        raise ValueError("Both a question and an answer are needed.")
    with closing(_connect()) as db, db:
        return db.execute(
            "INSERT INTO qa (question, answer) VALUES (?, ?)", (question, answer)
        ).lastrowid


def delete_answer(answer_id):
    """Remove an answer. Returns True if it existed."""
    with closing(_connect()) as db, db:
        return db.execute("DELETE FROM qa WHERE rowid = ?", (answer_id,)).rowcount > 0


def search_answers(keywords):
    """The LLM tool. Read-only: visitors can never add or change an answer."""
    words = [w for w in re.findall(r"\w+", keywords) if len(w) > 2][:20]
    if not words:
        return {"ok": True, "results": []}
    # Match any of the words, including longer forms ("project" finds "projects").
    query = " OR ".join(f'"{w}"*' for w in words)
    with closing(_connect()) as db:
        rows = db.execute(
            "SELECT question, answer FROM qa WHERE qa MATCH ? ORDER BY rank LIMIT ?",
            (query, MAX_RESULTS),
        ).fetchall()
    return {"ok": True, "results": [{"question": q, "answer": a} for q, a in rows]}


def all_answers():
    """Every saved answer as text, to include in the system prompt."""
    with closing(_connect()) as db:
        rows = db.execute("SELECT question, answer FROM qa").fetchall()
    return "\n\n".join(f"Q: {q}\nA: {a}" for q, a in rows)


def main(args):
    if args == ["add"]:
        add_answer(input("Question: "), input("Answer: "))
        print("Saved.")
    elif args == ["list"]:
        with closing(_connect()) as db:
            for row_id, question, answer in db.execute("SELECT rowid, question, answer FROM qa"):
                print(f"[{row_id}] {question}\n    {answer}")
    elif len(args) > 1 and args[0] == "search":
        for result in search_answers(" ".join(args[1:]))["results"]:
            print(f"- {result['question']}\n    {result['answer']}")
    elif len(args) == 2 and args[0] == "delete" and args[1].isdigit():
        print("Deleted." if delete_answer(int(args[1])) else "No entry with that ID.")
    elif len(args) == 2 and args[0] == "backup":
        with closing(_connect()) as db, closing(sqlite3.connect(args[1])) as copy:
            db.backup(copy)
        print("Backup written.")
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
