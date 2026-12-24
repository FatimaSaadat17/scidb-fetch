"""Optional read-only access to an existing InfiniFlow RAGFlow index."""

import os
import re
import requests


def configured():
    return all(
        os.getenv("RAGFLOW_" + key, "").strip()
        for key in ("BASE_URL", "API_KEY", "DATASET_IDS")
    )


def passages(review, alias, question):
    """Keep matching private excerpts separate from publication records."""
    if not configured():
        raise ValueError("Configure RAGFlow before asking the index.")
    keys = list(dict.fromkeys(filter(None, [review.doi, review.title, alias])))
    response = requests.post(
        os.environ["RAGFLOW_BASE_URL"].rstrip("/") + "/api/v1/retrieval",
        headers={"Authorization": "Bearer " + os.environ["RAGFLOW_API_KEY"]},
        json={
            "question": " ".join(keys + [question]),
            "dataset_ids": [
                i.strip()
                for i in os.environ["RAGFLOW_DATASET_IDS"].split(",")
                if i.strip()
            ],
            "page_size": 8,
        },
        timeout=(4, 20),
        allow_redirects=False,
    )
    response.raise_for_status()
    data = response.json()
    if data.get("code") != 0:
        raise ValueError("RAGFlow rejected the request.")
    anchor = re.compile(
        r"(?<!\w)(?:" + "|".join(map(re.escape, keys)) + r")(?!\w)", re.I
    )
    results = []
    for chunk in data["data"]["chunks"]:
        content = chunk["content"]
        match = anchor.search(content)
        if match:
            results.append(
                dict(
                    title=chunk.get("document_name") or chunk.get("document_id"),
                    text=content[max(0, match.start() - 350) : match.end() + 550],
                )
            )
    return results
