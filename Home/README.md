# Postie Home

[Feature map](../docs/feature-map.md) · [Event design](../docs/system-design.md#event-driven-design-review) · [Verification recipes](../.agents/skills/verify-postie/features/README.md)

## Connect the iPhone or Mac

Use [Google ADC](../iOS/README.md#set-up-google-cloud-on-the-mac) for the live Mac and iPhone clients. Gemini 4 Hydrogen handles dialogue and Gemini 3.8 Flash TTS generates speech. The Mac app starts the bridge automatically. [Start Postie Home](Start%20Postie%20Home.command) launches the Mac bridge for a phone.

## Service requests

[The bridge](phone_bridge.py) sends the original request and delivered dialogue to [Hermes](hermes_service.py) for clarification, setup or a configured read. Normal Gemini turns work independently. Use Hermes 0.20.4 with an OpenAI Codex login. Set `HERMES_PYTHON` to override `~/.hermes/hermes-agent/venv/bin/python`.

Without a dedicated profile the worker can consult installed procedures in a temporary profile. For connected reads use the Hermes profile named `postie` or point `POSTIE_HERMES_HOME` at a profile directory containing `config.yaml`. Install skills and configure [MCP servers](https://hermesagent.com/docs/user-guide/features/mcp) in that profile. Authorize each service there. Under each server set `tools.include` to the exact read operations to expose. Use read-only credentials and inspect those tools. An include list identifies operations and cannot enforce their semantics. Leave write tools out. A configured server can start at discovery time.

Each service turn resolves the current tools again. After setup repeat the request. Automatic account linking and resumption remain open. A successful tool call is required for a read result. The model still has to select the correct account and interpret the data. Follow the [service recipe](../.agents/skills/verify-postie/features/phone.md#daily-tasks).

## Verification

Run `python3 -m unittest discover -s Home -v` from the repository root. These tests need only the Python standard library. The bridge declares its Gemini dependencies inline. The service worker uses the installed Hermes interpreter. Compare household actions, memory and learning separately in [the benchmark suite](../benchmarks/README.md).
