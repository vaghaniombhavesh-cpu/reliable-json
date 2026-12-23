# Reliable JSON from an LLM

A small script that makes a model return JSON your code can trust.

## What it does
1. **Schema**: a Pydantic `Review` model (sentiment enum, rating 1-5, summary, topics).
2. **Validation**: output is parsed (markdown fences stripped) and validated; bad output raises an error.
3. **Retry/repair**: the validation error is sent back to the model, which must fix its JSON. Up to 3 attempts, then a clear error.

## Run
```
pip install -r requirements.txt
python structured_output.py --mock          # offline demo: 1st reply is invalid, 2nd is repaired
export ANTHROPIC_API_KEY=your_key
python structured_output.py                 # real model call
```
Set `MODEL` to change the model.

## Decisions
- Pydantic gives one source of truth for both the prompt schema and validation.
- Feeding the exact error back makes repairs targeted.
- Capped retries so it never loops forever.
- `--mock` lets a reviewer see the retry path without an API key.
