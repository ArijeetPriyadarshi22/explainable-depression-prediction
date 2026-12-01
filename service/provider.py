"""One Gemini request per invocation for the isolated service processes."""
import os

import google.generativeai as genai
from google.api_core import exceptions

from shared.llm_client import GEMINI_MODELS


class TransientCall(Exception):
    pass


def call_gemini(prompt, system=""):
    key = os.getenv("GOOGLE_API_KEY")
    if not key:
        raise RuntimeError("Gemini credential unavailable")
    genai.configure(api_key=key, transport="rest")
    model = genai.GenerativeModel(GEMINI_MODELS[0])
    rendered = f"{system}\n\n{prompt}".strip() if system else prompt
    try:
        answer = model.generate_content(
            [{"role": "user", "parts": [rendered]}],
            generation_config={"candidate_count": 1, "max_output_tokens": 512},
            request_options={"timeout": 25, "retry": None},
        ).text.strip()
    except (exceptions.ServiceUnavailable, exceptions.DeadlineExceeded, exceptions.TooManyRequests) as error:
        raise TransientCall from error
    if not answer:
        raise RuntimeError("Empty provider response")
    return answer
