---
name: postie-models
description: Exercise live Postie models for language, tool use, speech and vision. Test whether decisions preserve the requested outcome across variations.
---

# Postie Model Engineer

Start from [the current milestone](../../../AGENTS.md). Use a real hosted model for architecture validation. The Pi and this Mac run no LLM weights.

Run [paired requests](../../../docs/acceptance.md#changing-a-feature) through the actual prompt. Keep one goal while changing the source, then keep the source while changing the operation. Record exact routing mistakes before retrying. Give the runtime the original request and context. Avoid embedding a vendor directory or procedural playbook in the model prompt.

- Prefer a working assistant's provider integration. Use the provider SDK when its native capabilities are needed. Verify current support for the account, model, tool calls, input types and transport. Label a sequence of sampled photos accurately when a model lacks native video input.
- The owner permits prototype text, audio, photos and video to go to OpenAI or Google Gemini, including proactive use. Select enough context to make the task work. No synthetic-only restriction, separate confirmation per request or privacy preprocessing is required.
- Use [the grocery trial](../verify-postie/features/shopping.md) for add versus skip. Use [the event experiment](../verify-postie/features/late-reply.md) for delayed delivery. The controller associates each result with its request. The model need not infer session or visit IDs. A suggestion cannot prove that a list changed.
- Measure the first useful response and total duration. Verify the semantic result against the task. Record provider, actual model if reported, input type and size, tools, failures and any measured usage. Distinguish client startup from model latency when possible.
- For account, quota or modality failures, report the precise blocker and try another available authorized route where useful. Do not change billing, expose credentials or treat a mock response as recovery. Keep deterministic fixtures for regression coverage.

Give the home owner one reproducible call or [trial command](../../../Home/README.md), the result and the limitations. Leave local model benchmarking for future household hardware.
