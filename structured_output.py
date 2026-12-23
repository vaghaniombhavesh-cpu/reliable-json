"""Make an LLM return JSON your code can rely on.

1. Schema      -> Pydantic model (Review)
2. Validation  -> parse JSON + validate against the schema
3. Repair path -> on failure, send the error back to the model and retry
"""
import argparse
import json
import os
import re
from typing import List, Literal

from pydantic import BaseModel, Field, ValidationError


# 1. SCHEMA -----------------------------------------------------------------
class Review(BaseModel):
    sentiment: Literal["positive", "neutral", "negative"]
    rating: int = Field(ge=1, le=5)
    summary: str = Field(min_length=5, max_length=200)
    topics: List[str] = Field(min_length=1)


SYSTEM = (
    "You extract structured data from product reviews. "
    "Reply with ONLY a JSON object, no markdown, matching this JSON Schema:\n"
    + json.dumps(Review.model_json_schema())
)


# Model calls ---------------------------------------------------------------
def call_model(messages: list) -> str:
    import anthropic  # imported here so --mock works without the package/key

    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    resp = client.messages.create(
        model=os.getenv("MODEL", "claude-sonnet-4-5"),
        max_tokens=500,
        system=SYSTEM,
        messages=messages,
    )
    return resp.content[0].text


_MOCK_REPLIES = iter([
    '{"sentiment": "great", "rating": 9, "summary": "ok", "topics": []}',  # invalid
    '```json\n{"sentiment": "positive", "rating": 5, '
    '"summary": "Great battery life and screen.", '
    '"topics": ["battery", "screen"]}\n```',  # valid, wrapped in fences
])


def call_mock(messages: list) -> str:
    return next(_MOCK_REPLIES)


# 2. VALIDATION -------------------------------------------------------------
def parse_and_validate(raw: str) -> Review:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip())  # strip fences
    return Review.model_validate_json(cleaned)  # raises ValidationError


# 3. RETRY / REPAIR ---------------------------------------------------------
def get_review(text: str, caller=call_model, max_retries: int = 3) -> Review:
    messages = [{"role": "user", "content": f"Review:\n{text}"}]
    for attempt in range(1, max_retries + 1):
        raw = caller(messages)
        try:
            result = parse_and_validate(raw)
            print(f"[attempt {attempt}] valid")
            return result
        except ValidationError as err:
            print(f"[attempt {attempt}] invalid: {err.error_count()} error(s)")
            messages += [
                {"role": "assistant", "content": raw},
                {
                    "role": "user",
                    "content": "That output failed validation:\n"
                    f"{err}\nReturn ONLY corrected JSON that matches the schema.",
                },
            ]
    raise RuntimeError(f"No valid JSON after {max_retries} attempts")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mock", action="store_true", help="run offline, no API key")
    args = p.parse_args()

    sample = "Battery lasts two days and the screen is gorgeous. Best phone I've owned!"
    review = get_review(sample, caller=call_mock if args.mock else call_model)
    print(review)  # typed Review object
    print(review.rating + 0, type(review.rating).__name__)  # real int, safe to use
