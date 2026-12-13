# Postie Home · architecture trial

Use the Mac to coordinate a visit and make an optional hosted request. The Pi keeps the [existing physical demo](../Controls/Stationary/Read%20me.md). These two trials run separately. The home trial never touches the camera, microphone, speaker, GPIO or wheels.

## Run a local simulation

From the repository root with [uv](https://docs.astral.sh/uv/) installed, fetch the pinned Python packages once. This installs no model weights.

```sh
cd Home
uv sync --frozen --python 3.12
.venv/bin/python -m postie_home demo
```

Look for two greetings, at 1 and 17 simulated seconds. A lost face and quick return share one visit. The second part runs a Pydantic AI agent with a fixed test response to a paper-airplane question. It needs no API key or network. This demonstrates coordination and the framework call path. It does not demonstrate LLM inference.

## Try a hosted question deliberately

Use a private interactive terminal. Choose one provider and a Chat Completions model ID enabled for your account. Put only that provider's key into the process environment through your secret manager. Use the placeholder below for the model ID only. Never put a key in a command argument, Git, the Pi, a question or a screenshot.

| Provider | Environment variable | API |
| --- | --- | --- |
| OpenAI | `OPENAI_API_KEY` | [Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create/) |
| Google Gemini | `GEMINI_API_KEY` | [Google's OpenAI-compatible endpoint](https://ai.google.dev/gemini-api/docs/openai) |

From `Home/` choose **one** command after replacing the model ID.

```sh
.venv/bin/python -m postie_home ask --provider openai --model YOUR_OPENAI_MODEL_ID
.venv/bin/python -m postie_home ask --provider gemini --model YOUR_GEMINI_MODEL_ID
```

1. Start with a synthetic question such as “What can I make with one sheet of paper?” Use no household information. The trial has no automatic personal-data filter.
2. Read the endpoint, model and full JSON preview. Press Return to cancel. Only typing `SEND` authorizes this request. Each new question requires a new preview. Provider charges and retention policies may apply.
3. A successful reply appears only in this terminal. Control-C cancels the client. It cannot recall submitted text. Close or clear your terminal if its scrollback should be private.

The first trial supports one plain-text request with no files, tools, saved history, alternate endpoint, secondary provider or automatic retry. It rejects unexpected wire payloads and unsupported responses. A missing key or unavailable model ends this turn. The chosen provider must support the request fields shown in the preview. No hosted reply is played aloud.

## Verify

```sh
.venv/bin/python -m unittest -v
```

Tests use synthetic visits, a framework test double and in-memory HTTP transports for both providers. They require no cloud account, robot or inference hardware. See [the engineering decisions](../docs/system-design.md) and [remaining acceptance tests](../docs/acceptance.md).
