"""Local accounting for Home provider calls, independent of the conversation trace."""

import argparse
import json
import os
import sqlite3
from contextlib import closing, contextmanager
from contextvars import ContextVar
from datetime import date, datetime, timedelta
from html import escape
from pathlib import Path

# A Home request can include a model decision, a service turn and synthesis.
# Keep counts separate when two HTTP handlers overlap or one turn goes stale.
_current = ContextVar("home_usage", default=None)


@contextmanager
def capture():
    rows = []
    token = _current.set(rows)
    try:
        yield rows
    finally:
        _current.reset(token)


def count(value):
    return value if type(value) is int and 0 <= value < 2**62 else None


def modality(details, kind):
    if not isinstance(details, list):
        return None
    return sum(
        count(d.get("tokenCount")) or 0
        for d in details
        if isinstance(d, dict) and d.get("modality") == kind
    )


def google(model, stage, result):
    rows = _current.get()
    if rows is None:
        return
    data = result if isinstance(result, dict) else {}
    usage = data.get("usageMetadata")
    u = usage if isinstance(usage, dict) else {}
    prompt = count(u.get("promptTokenCount"))
    output = count(u.get("candidatesTokenCount"))
    reasoning = count(u.get("thoughtsTokenCount"))
    tools = count(u.get("toolUsePromptTokenCount"))
    # Google reports thoughts separately from candidates. Cached input is
    # already in the prompt. Never reconstruct a missing provider total.
    rows.append(
        (
            "Google",
            str(data.get("modelVersion") or model)[:120],
            stage,
            1,
            prompt + (tools or 0) if prompt is not None else None,
            output + (reasoning or 0) if output is not None else None,
            count(u.get("cachedContentTokenCount")),
            reasoning,
            modality(u.get("promptTokensDetails"), "IMAGE"),
            modality(u.get("candidatesTokensDetails"), "AUDIO"),
            count(u.get("totalTokenCount")),
        )
    )


def hermes(answer):
    rows = _current.get()
    if rows is None:
        return
    data = answer if isinstance(answer, dict) else {}
    usage = data.get("usage")
    u = usage if isinstance(usage, dict) else {}
    # One new agent per service turn. Its counters already aggregate tool rounds.
    rows.append(
        (
            "OpenAI via Hermes",
            str(data.get("model") or "unknown")[:120],
            "service",
            count(u.get("api_calls")),
            count(u.get("prompt_tokens")),
            count(u.get("completion_tokens")),
            count(u.get("cache_read_tokens")),
            count(u.get("reasoning_tokens")),
            None,
            None,
            count(u.get("total_tokens")) or None,
        )
    )


SCHEMA = """CREATE TABLE IF NOT EXISTS usage (
    at TEXT NOT NULL, day TEXT GENERATED ALWAYS AS (substr(at,1,10)) VIRTUAL, trigger TEXT NOT NULL, outcome TEXT NOT NULL,
    provider TEXT NOT NULL, model TEXT NOT NULL, stage TEXT NOT NULL,
    calls INTEGER, input INTEGER, output INTEGER, cached INTEGER,
    reasoning INTEGER, image INTEGER, audio INTEGER, total INTEGER
)"""


def save(path, rows, event, status, response):
    if not rows or path is None:
        return
    trigger = event.signal if event.kind == "observation" else event.kind
    if event.microphone:
        trigger = "microphone"
    if status != 200:
        outcome = "stale" if status == 409 else "error"
    else:
        reply = response.get("reply", {})
        outcome = (
            "reply" if reply.get("speech") else "face" if reply.get("face") else "quiet"
        )
    prefix = (datetime.now().astimezone().isoformat(), trigger, outcome)
    try:
        with closing(sqlite3.connect(path, timeout=0.25)) as db, db:
            db.execute(SCHEMA)
            db.executemany(
                "INSERT INTO usage VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                [prefix + row for row in rows],
            )
    except (sqlite3.Error, OSError, OverflowError) as exc:
        # A full disk or unavailable ledger must never block a reply.
        print("Token accounting unavailable", type(exc).__name__, flush=True)


PERIODS = {"today": "Today", "week": "Last 7 days", "all": "All time"}
TRIGGERS = {
    "appeared": "Arrival",
    "lookBack": "Looking back",
    "parted": "Lips parted",
    "sample": "Presence check",
    "microphone": "Microphone transcript",
    "question": "Typed question",
    "ready": "Due reminder",
    "result": "Device result",
}


def summary(path, period="today"):
    since = {
        "today": date.today(),
        "week": date.today() - timedelta(days=6),
        "all": date.min,
    }[period]
    with closing(sqlite3.connect(path if path.is_file() else ":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute(SCHEMA)
        db.execute("BEGIN")  # All breakdowns describe the same snapshot.

        def group(columns=""):
            query = f"""SELECT {columns + "," if columns else ""}
                count(*) AS records, sum(calls) AS calls,
                count(*) - count(total) AS missing, coalesce(sum(total),0) AS total,
                sum(input) AS input, sum(output) AS output, sum(cached) AS cached,
                sum(reasoning) AS reasoning, sum(image) AS image, sum(audio) AS audio
                FROM usage WHERE at >= ?"""
            if columns:
                query += f" GROUP BY {columns} ORDER BY " + (
                    "day DESC" if columns == "day" else "total DESC"
                )
            return [dict(r) for r in db.execute(query, (since.isoformat(),))]

        return {
            "period": period,
            "totals": group()[0],
            "models": group("provider,model,stage"),
            "activities": group("trigger"),
            "outcomes": group("outcome"),
            "days": group("day"),
        }


def fmt(number):
    return f"{number:,}" if number is not None else "—"


def page(report):
    t = report["totals"]
    links = " ".join(
        f'<a href="/usage?period={key}" aria-current="{str(key == report["period"]).lower()}">{label}</a>'
        for key, label in PERIODS.items()
    )

    def table(title, group, labels):
        rows = []
        for row in report[group]:
            name = " · ".join(
                escape(
                    TRIGGERS.get(row[key], row[key]) if key == "trigger" else row[key]
                )
                for key in labels
            )
            cells = "".join(
                f"<td>{fmt(row[k])}</td>"
                for k in ("calls", "input", "output", "total", "missing")
            )
            rows.append(f"<tr><th>{name}</th>{cells}</tr>")
        return (
            (
                f"<section><h2>{title}</h2><div><table><thead><tr><th>Group</th>"
                "<th>Calls</th><th>Input</th><th>Output</th><th>Total</th><th>Unknown</th></tr></thead><tbody>"
                + "".join(rows)
                + "</tbody></table></div></section>"
            )
            if rows
            else ""
        )

    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="refresh" content="60">
<title>Token usage · Postie Home</title>
<style>
body{{background:#faf8f3;color:#292d31;font:15px system-ui;max-width:900px;margin:4vh auto;padding:20px}}
header,nav{{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}}
header b{{color:#ac3523;font-size:19px}}a{{color:inherit;padding:8px 12px;text-decoration:none;border-radius:18px}}
a[aria-current=true]{{background:#273831;color:white}}h1{{font-size:clamp(34px,6vw,56px);letter-spacing:-.04em;margin:36px 0 4px}}
h2{{font-size:19px;margin:30px 0 10px}}p{{color:#57645e;line-height:1.6;margin:6px 0}}
div{{overflow:auto;background:white;border-radius:12px;border:1px solid #e7e4df}}
table{{border-collapse:collapse;width:100%;text-align:right;font-variant-numeric:tabular-nums}}
td,th{{padding:12px;border-bottom:1px solid #f1efec;white-space:nowrap}}th{{font-weight:500}}
th:first-child{{text-align:left}}thead{{background:#f0eee8;color:#58635e}}td:nth-child(5){{font-weight:700}}
footer{{margin-top:28px}}
</style><header><b>Postie Home</b><nav>{links}</nav></header>
<h1>{t["total"]:,} reported tokens</h1>
<p>{fmt(t["input"])} input · {fmt(t["output"])} output · {t["records"]:,} usage records · {t["missing"]:,} without totals · refreshed {datetime.now():%b %d at %H:%M}</p>
<p>Image input {fmt(t["image"])} · Audio output {fmt(t["audio"])} · Cached input {fmt(t["cached"])} · Reasoning {fmt(t["reasoning"])}</p>
{table("Models", "models", ("provider", "model", "stage"))}
{table("What triggered the request", "activities", ("trigger",))}
{table("What Home returned", "outcomes", ("outcome",))}
{table("Daily usage", "days", ("day",)) if report["period"] != "today" else ""}
<footer><p>Unknown shows how many records lack a token total. A dash means the breakdown was unavailable.
Reasoning and cached input are already included. Calls include Gemini attempts and the model calls reported by Hermes.</p>
<p>Quiet and cancelled turns can use tokens. A reply means Home generated text, regardless of playback. Updates every minute.</p></footer></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("period", choices=PERIODS, nargs="?", default="today")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    root = Path(os.environ.get("POSTIE_STATE_DIR", Path.home() / ".local/state/postie"))
    report = summary(root / "usage.sqlite3", args.period)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        t = report["totals"]
        print(
            f"{PERIODS[args.period]} · {t['total']:,} tokens reported · {t['missing']} unknown"
        )
        for row in report["models"]:
            print(
                f"{row['model']} · {row['stage']} · {fmt(row['input'])} in · {fmt(row['output'])} out · {fmt(row['total'])} total"
            )
