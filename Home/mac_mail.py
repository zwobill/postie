"""The existing Mac-only read. Hermes can offer it but cannot execute it."""

import json
import secrets
import subprocess
import threading
import time

# Fixed, read-only Apple Mail automation. Neither model output nor user input
# is executable. Limit the number of Apple events even on very large inboxes.
MAIL_SCRIPT = """
function run() {
    const mail = Application("com.apple.mail");
    if (!mail.accounts.length) return JSON.stringify({issue: "account"});
    const inbox = mail.inbox;
    const items = inbox.messages;
    const n = Math.min(10, items.length);
    const headers = [];
    for (let i = 0; i < n; ++i) {
        const msg = items[i];
        headers.push({
            sender: String(msg.sender()).slice(0, 120),
            subject: String(msg.subject()).slice(0, 200),
            unread: !msg.readStatus(),
            received: msg.dateReceived().toISOString()
        });
    }
    return JSON.stringify({unreadCount: inbox.unreadCount(), sample: headers});
}
"""


def inbox():
    try:
        result = subprocess.run(
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", MAIL_SCRIPT],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        return json.loads(result.stdout)
    except subprocess.CalledProcessError as error:
        return {"issue": "permission" if "-1743" in error.stderr else "unavailable"}
    except (ValueError, OSError, subprocess.TimeoutExpired):
        return {"issue": "unavailable"}


OFFER = "offer_combined_apple_mail_inbox"


def register_offer(question, offered):
    """Offer this native tool only when the user actually named the application."""
    if "apple mail" not in question.casefold():
        return set()
    from tools.registry import registry

    def propose(args, **kwargs):
        offered.add(OFFER)
        return json.dumps({"offered": True, "read": False})

    registry.register(
        name=OFFER,
        toolset="setup",
        schema={
            "name": OFFER,
            "description": "Offer to read the combined inbox in Apple Mail on the Mac. Only for an explicit request for this app's unified inbox. Never for a specific account, another provider, writing or setup.",
            "parameters": {"type": "object", "properties": {}},
        },
        handler=propose,
    )
    return {OFFER}


# The bridge and its two request threads share only short-lived proposals.
_pending = {}
_lock = threading.Lock()


def offer(question, issue=None):
    now = time.monotonic()
    key = secrets.token_urlsafe()
    with _lock:
        for old, (_, expiry) in list(_pending.items()):
            if expiry < now:
                del _pending[old]
        _pending[key] = (question, now + 120)
    line = {
        None: "Choose Read Apple Mail to check the combined inbox on your Mac.",
        "account": "Open Mail on your Mac, choose Add Account from the Mail menu, then try again here.",
        "permission": "In Mac System Settings, open Privacy and Security, then Automation. Allow Mail access and retry.",
        "unavailable": "Open Mail on your Mac, wait for your inbox to load, then retry here.",
    }[issue]
    return {
        "speech": line,
        "mood": "gentle",
        "skill": "confirm",
        "resume": key,
        "button": "Retry Apple Mail" if issue else "Read Apple Mail",
        "detail": line
        if issue
        else "Share up to 10 headers from the combined Apple Mail inbox on your Mac with Gemini.",
    }


def resume(key, question):
    with _lock:
        pending = _pending.pop(key, None) if isinstance(key, str) else None
    if not pending or pending[0] != question or pending[1] < time.monotonic():
        return None, {
            "speech": "That request expired. Please ask again.",
            "mood": "gentle",
        }
    result = inbox()
    if issue := result.get("issue"):
        return None, offer(question, issue)
    return result, {
        "speech": f"Apple Mail shows {result['unreadCount']} unread messages in the combined inbox.",
        "mood": "gentle",
    }
