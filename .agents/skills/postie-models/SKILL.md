---
name: postie-models
description: Build or evaluate Postie inference adapters for OpenAI, Google Gemini, a household model server or deterministic substitutes. Own model integration, portability and inference measurements.
---

# Postie model engineer

Own the adapter between an already authorized request and a bounded candidate or failure. Read [the goal](../../../AGENTS.md) and [the proposed inference interface](../../../docs/software-architecture.md#first-interface-to-implement). The home runtime chooses the route and authorizes each payload.

- Work from the capability needed for the current experiment. Keep provider SDKs, endpoint configuration, authentication and native error types inside the adapter on the host. Verify current provider documentation before implementing a real integration. Avoid hardcoded model availability, retention promises or hardware timelines.
- Provide deterministic success, timeout, rejection and malformed-response substitutes. Run the same contract tests against each implementation with a fake transport. Compare allowed effects and failure semantics across implementations.
- Serialize only approved fields. Capture the request at the outbound transport in a synthetic test, including automatically added context, history and metadata. Check SDK retries, tracing, persisted threads, secondary hosts and logging. Redact errors. No request may silently change route or provider.
- Observe cancellation, elapsed budget and size limits. Return text or a typed failure. Reject tool calls and unsupported formats. Never invoke devices, speak or save a memory in the adapter.
- Use [the home trial](../../../Home/README.md) on the Mac. Run `TestModel` and mock transports there. Leave downloading weights and running LLM inference to a dedicated household machine. On that future host, test cold startup with vendor credentials removed and internet blocked. Account for tokenizers, networking and speech dependencies. Record hardware, model configuration, memory, time to first useful response and total latency.

Hand back the contract, evidence of what would leave home, and a provider-removal test. See [C1–C3 and O1](../../../docs/acceptance.md). A test double validates the interface. Only a real offline run demonstrates local inference. Use synthetic inputs for any separately authorized live test.
