"""One shared, fail-closed Gemini generation budget for parent and MCP server."""
import json
import os
import sqlite3
import ssl
import urllib.error
import urllib.request
from contextlib import closing

import certifi

MAX_ATTEMPTS = 12
MAX_RESERVED = 8000
MAX_OUTPUT = 192
MODEL = "gemini-3.1-flash-lite"


class BudgetBlocked(RuntimeError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def request(method, body):
    context = ssl.create_default_context(cafile=certifi.where())
    opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context))
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:{method}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json",
        "x-goog-api-key": os.environ["GOOGLE_API_KEY"],
    })
    try:
        with opener.open(req, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{method} returned HTTP {error.code}") from None
    except (OSError, ValueError):
        raise RuntimeError(f"{method} transport or response failure") from None


def initialize(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE calls (
            id INTEGER PRIMARY KEY, case_id TEXT, reserved INTEGER,
            status TEXT, usage TEXT, model_version TEXT
        )""")
        db.commit()


def call_gemini(prompt, system=""):
    rendered = f"{system}\n\n{prompt}".strip() if system else prompt
    contents = [{"role": "user", "parts": [{"text": rendered}]}]
    case_id = os.environ["XAI_SMOKE_CASE"]
    db_path = os.environ["XAI_SMOKE_DB"]
    with closing(sqlite3.connect(db_path, timeout=40)) as db:
        db.execute("BEGIN IMMEDIATE")
        attempts, used = db.execute(
            "SELECT count(*), coalesce(sum(reserved), 0) FROM calls WHERE reserved > 0"
        ).fetchone()
        reservation = 0
        status = "budget_blocked"
        violations = db.execute("SELECT count(*) FROM calls WHERE status='provider_bound_violation'").fetchone()[0]
        if not violations and attempts < MAX_ATTEMPTS and used + MAX_OUTPUT <= MAX_RESERVED:
            try:
                tokens = request("countTokens", {"contents": contents})["totalTokens"]
                if type(tokens) is not int or tokens <= 0:
                    raise ValueError("invalid input count")
                if used + tokens + MAX_OUTPUT <= MAX_RESERVED:
                    reservation = tokens + MAX_OUTPUT
                    status = "attempted"
            except (RuntimeError, ValueError, KeyError) as error:
                status = str(error.args[0]) if isinstance(error, RuntimeError) else "unavailable_token_count"

        row = db.execute(
            "INSERT INTO calls(case_id, reserved, status) VALUES (?, ?, ?)",
            (case_id, reservation, status),
        ).lastrowid
        db.commit()
        if not reservation:
            raise BudgetBlocked(status)
        try:
            response = request("generateContent", {
                "contents": contents,
                "generationConfig": {
                    "maxOutputTokens": MAX_OUTPUT, "candidateCount": 1,
                    "thinkingConfig": {"thinkingLevel": "MINIMAL"},
                },
            })
        except RuntimeError as error:
            db.execute("UPDATE calls SET status=? WHERE id=?", (str(error), row))
            db.commit()
            raise
        usage = response.get("usageMetadata", {})
        output = usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
        if usage.get("promptTokenCount", 0) > reservation - MAX_OUTPUT or output > MAX_OUTPUT:
            db.execute("UPDATE calls SET status=?, usage=? WHERE id=?",
                       ("provider_bound_violation", json.dumps(usage), row))
            db.commit()
            raise BudgetBlocked("provider usage exceeded its bound")
        candidates = response.get("candidates") or [{}]
        candidate = candidates[0]
        db.execute("UPDATE calls SET status=?, usage=?, model_version=? WHERE id=?",
                   (candidate.get("finishReason", "no_finish_reason"), json.dumps(usage),
                    response.get("modelVersion"), row))
        db.commit()
        answer = "".join(part.get("text", "") for part in candidate.get("content", {}).get("parts", [])
                         if not part.get("thought")).strip()
        if not answer or candidate.get("finishReason") == "MAX_TOKENS":
            raise RuntimeError("empty or truncated Gemini response")
        return answer


def server():
    from shared import llm_client
    llm_client.call_gemini = call_gemini
    from architecture.mcp_modular_agent import mcp_server
    from architecture.shap_counterfactual_explainer import cf_generator

    original = cf_generator.generate_counterfactuals

    def once(text, n_candidates, n_attempts):
        return original(text, n_candidates=n_candidates, n_attempts=1)

    cf_generator.generate_counterfactuals = once
    mcp_server.main()


if __name__ == "__main__":
    server()
