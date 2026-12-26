"""One-request Claude Messages adapter. Keys never enter the session registry."""

import json
import re

import requests

from .chatgpt import ProviderError

MODEL = "claude-sonnet-4-6"


def validate(key):
    if not isinstance(key, str) or not re.fullmatch(
        r"sk-ant-[A-Za-z0-9_-]{15,700}", key
    ):
        raise ProviderError("Enter an Anthropic API key for Claude.")


def complete(key, model, instruction, payload):
    validate(key)
    with requests.Session() as client:
        client.trust_env = False
        response = client.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json={
                "model": model,
                "system": instruction,
                "max_tokens": 1400,
                "messages": [
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}
                ],
            },
            timeout=(5, 60),
            allow_redirects=False,
        )
    if response.status_code in (401, 403):
        raise ProviderError(
            "Claude denied access. Check your Anthropic key and model access."
        )
    if response.status_code == 429:
        raise ProviderError("Claude usage limit reached. Try again later.")
    if response.status_code != 200:
        raise ProviderError(
            "Claude could not complete this request. Showing source excerpts."
        )
    data = response.json()
    if data.get("stop_reason") != "end_turn":
        raise ProviderError(
            "Claude did not finish the answer. Showing source excerpts."
        )
    text = "".join(part["text"] for part in data["content"] if part["type"] == "text")
    return json.loads(text.strip().removeprefix("```json").removesuffix("```"))
