"""Ask the installed Hermes agent for setup guidance, without running service actions."""

import json
import os
import sys
import tempfile
from pathlib import Path

import mac_mail

GUIDE = """Help Postie with a spoken service request. Use the current question and
delivered conversation to preserve the exact task, service and account. If the
service or choice between accounts is unclear, ask one question before setup.
Never substitute another service or operation. Use an available native offer tool
when the user explicitly asks for that exact operation. Otherwise use skill_view
on a matching installed skill. Postie can consult instructions but cannot
connect or use external accounts yet. For a connection request, explain this
limit and which integration the Mac owner would need to enable in Hermes.
For a task, offer a practical step in the requested app when useful.
Do not start a sign-in or advise changing account security, creating credentials,
or sharing secrets. Postie has no way to complete these steps. Omit terminal
commands, paths and URLs. Never claim an action, a connection status or
knowledge of account contents. If there is no match, explain the gap.
Reply in the user's language with the service name and one or two short spoken
sentences. No Markdown. Input follows as JSON.
"""


def guide(request, profile):
    from hermes_cli.config import load_config
    from hermes_cli.runtime_provider import resolve_runtime_provider
    from hermes_constants import get_hermes_home

    # Resolve the existing subscription in process, as in topic_trial/recall.py.
    model = load_config()["model"]["default"]
    runtime = resolve_runtime_provider(requested="openai-codex", target_model=model)
    skills = get_hermes_home() / "skills"
    os.environ["HERMES_HOME"] = str(profile)
    (profile / "config.yaml").write_text(
        "auxiliary:\n  title_generation:\n    enabled: false\n"
        "tools:\n  tool_search:\n    enabled: false\n"
        "skills:\n  external_dirs: " + json.dumps([str(skills)]) + "\n"
    )
    from run_agent import AIAgent
    from toolsets import create_custom_toolset

    offered = set()
    allowed = {"skills_list", "skill_view"} | mac_mail.register_offer(
        request["question"], offered
    )
    create_custom_toolset("setup", "Consult procedures", tools=sorted(allowed))
    agent = AIAgent(
        **{k: runtime[k] for k in ("base_url", "api_key", "provider", "api_mode")},
        model=model,
        skip_context_files=True,
        skip_memory=True,
        skip_background_review=True,
        enabled_toolsets=["setup"],
        quiet_mode=True,
        max_iterations=5,
    )
    try:
        if (
            get_hermes_home() != profile
            or {t["function"]["name"] for t in agent.tools} != allowed
        ):
            raise RuntimeError("Unexpected Hermes setup profile")
        result = agent.run_conversation(GUIDE + json.dumps(request, ensure_ascii=False))
    finally:
        agent.close()
    if not result["completed"]:
        raise RuntimeError("Incomplete setup turn")
    viewed = [
        json.loads(m["content"]).get("name")
        for m in result["messages"]
        if m["role"] == "tool" and m["name"] == "skill_view"
    ]
    return {
        "model": model,
        "viewed": viewed,
        "speech": result["final_response"],
        "offers": sorted(offered),
    }


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        os.chdir(tmp)
        answer = guide(json.load(sys.stdin), Path(tmp))
        print(json.dumps(answer))
