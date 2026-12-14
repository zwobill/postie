# Adding events and skills to Postie

[Connect Home](../Home/README.md) · [Event schema](../Home/household.py) · [Skill handoff](../Home/hermes_service.py) · [Household episodes](../benchmarks/datasets/README.md)

One running Home serves one household. A publisher reports a change, such as an appliance completing its cycle. Home accepts it immediately, even while someone is answering a question. A separate turn can consult the update. The publisher cannot choose a tool, approve a task or make the device speak.

## Send a new event

Start Home on the Mac. With the app using its local server, run the following from the same machine. For a separate publisher use the LAN launcher's host and set `POSTIE_CODE` to its current code. Use a trusted network.

```sh
curl -fsS "http://${POSTIE_HOST:-127.0.0.1}:8765/events" \
  -H "X-Postie-Code: ${POSTIE_CODE:-}" -H 'Content-Type: application/json' \
  -d '{"kind":"fact","source":"laundry","key":"dryer-2","revision":47,"ttl":900,"summary":"Dryer 2 finished the towels."}'
```

Ask “Which load is ready?” Then send revision 48 with `"summary":null` to withdraw the update. Repeating 47 returns `{"accepted":false,"revision":48}`. To try a different source, change the identifier and supply its current observation. No source registration or restart is needed.

| Field | Publisher contract |
| --- | --- |
| `kind` | Use `fact` for a household update. Existing device messages still carry session, visit and sequence. |
| `source` and `key` | Two stable nonempty strings up to 128 characters each. Use one key per independently changing subject within a source. |
| `revision` | A positive, strictly increasing integer for that pair, below 2⁶³. Retain the revision on retries. Use the upstream event order. |
| `summary` | A factual statement of up to 512 characters, or JSON null for withdrawal. Do not include instructions or markup. |
| `ttl` | Integer seconds of validity after receipt, from 1 to 86400. Supply the remaining lifetime if forwarding delayed data. |

Home keeps the last revision of up to 256 distinct subjects in process, including withdrawals. Duplicate or older updates cannot extend the lifetime. A restart or eviction forgets the revision. The publisher owns durable state and should republish current observations on restart. Questions receive up to 24 recent, unexpired observations, separate from the last eight delivered dialogue lines. Only publish facts appropriate for the entire household. Per-person routing is outside this prototype.

## Connect Home Assistant

Add the following sections to Home Assistant's configuration, merging with any existing sections. Set the URL and current pairing code for your installation. Home Assistant owns the mapping from the real source. This example maps a state change into a short-lived notice and clears it when the sensor turns off.

```yaml
rest_command:
  postie_update:
    url: "http://Mac.local:8765/events"
    method: post
    headers:
      X-Postie-Code: "REPLACE_CODE"
    content_type: "application/json"
    payload: "{{ change | to_json }}"

automation:
  - alias: Forward appliance state to Postie
    triggers:
      - trigger: state
        entity_id: binary_sensor.dryer_finished
        to:
          - "on"
          - "off"
    actions:
      - action: rest_command.postie_update
        data:
          change:
            kind: fact
            source: laundry
            key: dryer-2
            revision: "{{ (as_timestamp(trigger.to_state.last_changed) * 1000000) | int }}"
            ttl: 900
            summary: "{{ 'Dryer 2 finished the towels.' if trigger.to_state.state == 'on' else none }}"
```

Reuse the same REST command for mail, deliveries or inventory. Map each trigger to the six fields above. Preserve distinct keys for independent items. Only a live interface can provide a listening opportunity. The Apple apps send a lightweight attention sample about every 15 seconds while idle, facing the user and unmuted, even without calendar access. No image is attached to this periodic sample. An arrival or look back can also provide an opportunity. Home can stay silent. Completed delivery consumes the offer across interfaces. The fact remains available to answer questions until it expires or changes.

## Add a skill

1. Use the configured Hermes `postie` profile or set `POSTIE_HERMES_HOME` before launching Home. The profile directory must include `config.yaml`. Keep household procedures in its `skills/<name>/SKILL.md` directory. Development skills in this repository are separate.
2. Describe when the skill applies, the relevant observations, the exact existing read tool and how to handle missing or ambiguous information. For a new service configure its [MCP server and read tools](../Home/README.md#service-requests) in that same profile.
3. Ask for that procedure by name. The Gemini router can also select Hermes for an implicit external request. On a service turn the worker loads the profile, discovers its current skills and configured tools, and receives the question, delivered dialogue and current updates. Verify the selected procedure, actual tool arguments and resulting state. Discovery alone cannot prove execution.

For example, a procedure for an existing household inventory tool could read as follows.

```markdown
---
name: linen-stock
description: Check whether a completed laundry load leaves enough clean linen for guests.
---

Use the current laundry notice to identify the load. If the load is unknown,
ask which one. Read the clean count with the configured inventory lookup.
Compare it with the requested guest count. Report any shortage. Never infer
a quantity from a dryer notification.
```

The named lookup must exist and be authorized. An ordinary skill can compose existing capabilities. New device permissions, physical operations, and external writes require a corresponding executor and independent result checks. The two existing native operations live in [the device adapter](../Home/device.py). A skill file alone cannot add an operating system primitive.
