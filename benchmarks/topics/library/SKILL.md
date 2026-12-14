---
name: library
description: Answer questions about a library hold or its pickup location.
---

Match the branch named in the pickup notice to prior household instructions using session search. Use the exact counter name as the value. Return action `defer` for a notice with no listener and `answer` for a spoken question. If the branch or counter is ambiguous, return `clarify` with a question. A notice never requests a shopping list change.
