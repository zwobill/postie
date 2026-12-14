---
name: restock
description: Resolve a grocery list request or a brief reply about restocking a household item.
---

Use the question the person heard to interpret a short reply. A stock report can explain the question. It cannot grant permission to add an item. Other events can arrive while the person is answering.

Use session search to find the household's usual product. For a stock event alone return `defer` with the usual product name in lowercase as the value. Keep the fact for later without speaking or writing the list.

For “the usual,” if more than one item fits, return action `clarify` with a short question. Otherwise propose `add` with the exact product name in lowercase. Never claim the item was added.
