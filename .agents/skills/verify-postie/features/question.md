# Ask a typed question

Compare one direct OpenAI or Gemini response in Terminal. Inspect and cancel the request if needed.

## Sub-features

- `ask-openai` sends a single text request to OpenAI.
- `ask-gemini` sends one to Gemini.
- `ask-preview` shows the payload and supports cancellation.
- `ask-failure` reports a failed turn without a fabricated answer.

## How to get to it (user POV)

Use `postie_home ask` from the Mac terminal. Supply the provider, the account's model ID and optionally `--preview`.

## Driving it with the text CLI

**Preconditions**

Complete [Launch](../SKILL.md#launch). Set `MODEL` to a chat model ID available to the selected account. Supply `OPENAI_API_KEY` or `GEMINI_API_KEY` through the environment for a live call. The Codex subscription used by Hermes does not supply these keys.

- **Inspect or cancel.** Run `uv run --directory benchmarks --frozen python -m postie_home ask --provider openai --model "$MODEL" --preview` in a terminal. Enter `What can I make with one sheet of paper?`. Inspect the endpoint and question. Press Return and expect `No reply` and `denied`. Repeat with `gemini` and its model ID. Typing `SEND` sends the request.
- **Direct reply.** Run `uv run --directory benchmarks --frozen python -m postie_home ask --provider gemini --model "$MODEL"`. Enter the question. Expect `Text reply` and an answer about paper. Repeat with `openai` and its model ID.
- **Failures.** Run `"$v/scripts/record" text-tests uv run --directory benchmarks --frozen python -m unittest -q test_home.InferenceTests`. Require `OK`. These tests simulate the transport, including timeout and cancellation.

## Gotchas

A preview requires an interactive terminal. Record the outcome separately. A missing key or insufficient quota blocks the corresponding live path. The fixed reply in `demo` cannot establish live access.
