"""H3 storage probe. Run in the installed Hermes Python with an isolated profile."""

import json
import sys
from pathlib import Path

from hermes_state import SessionDB

# Caller picks the profile before the archive opens. No active Hermes login,
# chat history, model or skill execution is involved.
path = Path.cwd() / "household.db"
fresh = not path.exists()
db = SessionDB(path)
try:
    if fresh:
        db.create_session("exchanges", "cli")
    record = json.load(sys.stdin)
    if record is None:
        print(
            json.dumps(
                [json.loads(row["content"]) for row in db.get_messages("exchanges")]
            )
        )
    else:
        db.append_messages_batch(
            "exchanges", [{"role": "user", "content": json.dumps(record)}]
        )
finally:
    db.close()
