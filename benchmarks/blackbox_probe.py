"""Local storage diagnostic against an existing H3 paired report. No model calls."""

import argparse
import base64
import hashlib
import json
import os
import signal
import socket
import subprocess
import tempfile
import time
from collections import Counter
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from statistics import median
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

STORIES = Path(__file__).parent / "datasets/household-v1/stories.json"
ZERO = datetime.fromisoformat("2031-03-04T08:00:00-08:00")


@contextmanager
def local_server(binary, root):
    """Isolate the CLI profile, catalog and warehouse. Only talk to this child."""
    with socket.socket() as first, socket.socket() as second:
        first.bind(("127.0.0.1", 0))
        second.bind(("127.0.0.1", 0))
        ui, ingest = first.getsockname()[1], second.getsockname()[1]
    args = [
        binary,
        "up",
        "--data-dir",
        root / "lake",
        "--host",
        "127.0.0.1",
        "--port",
        str(ui),
        "--otlp-http-port",
        str(ingest),
        "--otlp-grpc-port",
        "0",
    ]
    log = root / "server.log"
    with log.open("ab") as output:
        child = subprocess.Popen(
            args,
            cwd=root,
            stdout=output,
            stderr=subprocess.STDOUT,
            env={"HOME": str(root), "PATH": os.environ["PATH"], "RUST_LOG": "warn"},
        )
    try:
        for _ in range(200):
            if child.poll() is not None:
                raise RuntimeError(log.read_text()[-1500:])
            try:
                for port in (ui, ingest):
                    socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.1)
        else:
            raise TimeoutError("Blackbox did not open both listeners")
        yield Lake(ui, ingest), child
    finally:
        if child.poll() is None:
            child.send_signal(signal.SIGINT)
            try:
                child.wait(10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def attr(key, value):
    return {"key": key, "value": {"stringValue": value}}


def span(sid, seq, event, previous=None):
    key = f"{sid}/{seq}".encode()
    trace = hashlib.sha256(key).hexdigest()
    now = time.time_ns()
    item = {
        "traceId": trace[:32],
        "spanId": trace[32:48],
        "name": "postie.turn",
        "kind": 1,
        "startTimeUnixNano": str(now - 1000000),
        "endTimeUnixNano": str(now),
        "attributes": [
            attr("sp.session.id", sid),
            attr("postie.event", json.dumps({"seq": seq, **event})),
        ],
    }
    if previous:
        item["links"] = [
            {
                "traceId": previous["traceId"],
                "spanId": previous["spanId"],
                "attributes": [attr("relation", "continues")],
            }
        ]
    return item


class Lake:
    def __init__(self, ui, ingest):
        self.ui, self.ingest = ui, ingest
        self.http = build_opener(ProxyHandler({}))
        self.read_ms, self.write_ms = [], []

    def request(self, path, body=None):
        port = self.ingest if path == "/v1/traces" else self.ui
        request = Request(
            f"http://127.0.0.1:{port}{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        try:
            with self.http.open(request, timeout=30) as response:
                return json.load(response)
        except HTTPError as error:
            if error.code == 404 and path.startswith("/v1/sessions/") and body is None:
                return None
            raise RuntimeError(error.read().decode()[:400]) from error

    def append(self, *spans):
        start = time.perf_counter()
        resource = {"attributes": [attr("service.name", "postie-probe")]}
        result = self.request(
            "/v1/traces",
            {
                "resourceSpans": [
                    {"resource": resource, "scopeSpans": [{"spans": spans}]}
                ]
            },
        )
        self.write_ms.append((time.perf_counter() - start) * 1000)
        if not result.get("success") or result["ingested_count"] != len(spans):
            raise RuntimeError(result)

    def details(self, sid, limit=1000):
        now = datetime.now(UTC)
        start = time.perf_counter()
        result = self.request(
            "/v1/sessions/details",
            {
                "sessionId": sid,
                "limit": limit,
                "timeRange": {
                    "from": (now - timedelta(hours=1)).isoformat(),
                    "to": (now + timedelta(minutes=1)).isoformat(),
                },
            },
        )
        self.read_ms.append((time.perf_counter() - start) * 1000)
        return result["spans"]

    def summary(self, sid):
        data = self.request("/v1/sessions/" + sid)
        return None if data is None else len(data["spans"])


def task_query(lake):
    """Diagnostic SQL only. Two tasks share a visit and two people share a task ID."""

    def event(sid, seq, person, task, previous=None):
        item = span(sid, seq, {"task": task}, previous)
        item["attributes"].extend(
            [
                attr("sp.user.id", person),
                attr("postie.task.id", task),
                attr("postie.task.revision", str(seq)),
            ]
        )
        return item

    first = event("visit-a", 1, "A", "pickup")
    second = event("visit-b", 2, "A", "pickup", first)
    lake.append(
        second,
        event("visit-a", 3, "A", "tickets"),
        event("visit-c", 4, "B", "pickup"),
        first,
    )
    sql = """
        SELECT session_id, span_id, CAST(links AS JSON)
        FROM traces
        WHERE timestamp >= (timezone('UTC', now()) - INTERVAL 1 HOUR)::TIMESTAMP_NS
          AND timestamp <= timezone('UTC', now())::TIMESTAMP_NS
          AND CAST(attributes['sp.user.id'] AS VARCHAR) = 'A'
          AND CAST(attributes['postie.task.id'] AS VARCHAR) = 'pickup'
        ORDER BY CAST(attributes['postie.task.revision'] AS BIGINT)
    """
    rows = lake.request("/v1/query/sql", {"sql": sql})["rows"]
    return [row[:2] for row in rows] == [
        ["visit-a", first["spanId"]],
        ["visit-b", second["spanId"]],
    ] and first["spanId"] in str(rows[1][2])


def busy_session(lake):
    # Is the latest delivery visible alongside a large number of tool spans?
    batch = [span("busy", n, {}) for n in range(1000)]
    for item in batch:
        item["name"] = "tool.read"
    receipt = span("busy", 1000, {"receipt": True})
    lake.append(*batch, receipt)
    return {
        limit: any(
            s["span_id"] == receipt["spanId"] for s in lake.details("busy", limit)
        )
        for limit in (1000, 1001)
    }


def semantics(lake):
    initial, bounded, delays = Counter(), Counter(), []
    existing, tail = Counter(), Counter()
    for i in range(5):
        sid = f"read-{i}"
        a = span(sid, 1, {"user": "one"})
        b = span(sid, 2, {"user": "two"}, a)
        b["attributes"].extend(
            [
                attr("gen_ai.request.model", "test-model"),
                {"key": "gen_ai.usage.input_tokens", "value": {"intValue": 17}},
                {"key": "gen_ai.usage.output_tokens", "value": {"intValue": 5}},
            ]
        )
        lake.append(a)
        start = time.monotonic()
        n = lake.summary(sid)
        initial["404" if n is None else str(n)] += 1
        bounded[len(lake.details(sid))] += 1
        while n != 1:
            if time.monotonic() - start > 15:
                raise TimeoutError("Session summary did not catch up")
            time.sleep(0.05)
            n = lake.summary(sid)
        delays.append(round((time.monotonic() - start) * 1000))
        lake.append(b)
        existing[str(lake.summary(sid))] += 1
        tail[len(lake.details(sid))] += 1
    while lake.summary(sid) != 2:
        if time.monotonic() - start > 15:
            raise TimeoutError("Second span missing from session summary")
        time.sleep(0.05)
    # Exact retry, including timestamps and IDs.
    lake.append(a, b)
    rows = lake.details(sid)
    by_id = lake.request("/v1/sessions/" + sid)
    retry = {
        "bounded": len(rows),
        "by_id": len(by_id["spans"]),
        "usage": [by_id.get("input_tokens"), by_id.get("output_tokens")],
    }
    other = span("continuation", 1, {"user": "resume"}, b)
    lake.append(other)
    details = lake.details("continuation")
    now = int(time.time())
    tempo = lake.request(
        f"/api/traces/{other['traceId']}?start={now - 120}&end={now + 30}"
    )
    links = [
        link
        for batch in tempo["batches"]
        for scope in batch["scopeSpans"]
        for item in scope["spans"]
        for link in item.get("links", [])
    ]

    # The Tempo protobuf JSON surface encodes IDs as bytes in base64.
    def matches(value, hex_id):
        return value in (hex_id, base64.b64encode(bytes.fromhex(hex_id)).decode())

    return {
        "existing_by_id": existing,
        "existing_bounded": tail,
        "immediate_by_id": initial,
        "immediate_bounded": bounded,
        "summary_observed_ms": delays,
        "rows_after_retry": retry,
        "cross_session_link_tempo": any(
            matches(link["traceId"], b["traceId"])
            and matches(link["spanId"], b["spanId"])
            and attr("relation", "continues") in link["attributes"]
            for link in links
        ),
        "cross_session_link_details": any("links" in row for row in details),
    }


def history(lake, sid, before):
    # H3's reference stores original user words and only acknowledged speech.
    events = [json.loads(s["attributes"]["postie.event"]) for s in lake.details(sid)]
    records = []
    for event in sorted(events, key=lambda e: e["seq"]):
        if event["seq"] >= before:
            continue
        record = {"when": event["when"]}
        if "user" in event:
            record["user"] = event["user"]
        if event["receipt"]:
            record["assistant"] = event["speech"]
        if len(record) > 1:
            records.append(record)
    return records


def exercise(lake, report):
    cases = {c["id"]: c for c in json.loads(STORIES.read_text())}
    rows = [r for r in report["rows"] if r["arm"] == "archive"]
    if (
        report["suite"] != "household"
        or report["hashes"]["stories.json"]
        != hashlib.sha256(STORIES.read_bytes()).hexdigest()
        or Counter(r["id"] for r in rows) != Counter(cases.keys())
    ):
        raise ValueError("Use a complete H3 household-v1 --compare report")
    checks, mismatches = [], []
    for row in rows:
        case = cases[row["id"]]
        setup = list(zip(case["setup"], row["setup"], strict=True))
        steps = list(zip(case["steps"], row["trace"], strict=True))
        for seq, (step, observed) in enumerate(setup + steps):
            # The benchmark supplies a profile. Never choose one from the answer.
            sid = hashlib.sha256(f"{case['id']}/{step['who']}".encode()).hexdigest()[
                :32
            ]
            if seq >= len(setup) and observed["input"] is not None:
                expected = observed["input"].get(
                    "earlierExchangesForCurrentProfile", []
                )
                checks.append((sid, seq, expected))
                if history(lake, sid, seq) != expected:
                    mismatches.append([case["id"], seq])
            event = {
                "when": (ZERO + timedelta(minutes=step["at"])).isoformat(),
                "speech": observed["speech"],
                "receipt": observed["receipt"],
            }
            if "ask" in step:
                event["user"] = step["ask"]
            lake.append(span(sid, seq, event))
    return checks, mismatches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blackbox", type=Path)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    binary = args.blackbox.resolve(strict=True)
    report = json.loads(args.report.read_text())
    result = {
        "mode": report["mode"],
        "stories_sha256": report["hashes"]["stories.json"],
    }
    with tempfile.TemporaryDirectory(prefix="postie-lake-") as tmp:
        root = Path(tmp)
        with local_server(binary, root) as (lake, process):
            result["scoped_task_sql"] = task_query(lake)
            result.update(semantics(lake))
            result["latest_receipt_by_limit"] = busy_session(lake)
            lake.read_ms.clear()
            lake.write_ms.clear()
            checks, errors = exercise(lake, report)
            result.update(
                decisions=len(checks),
                mismatches=errors,
                writes=len(lake.write_ms),
                median_write_ms=round(median(lake.write_ms), 1),
                median_read_ms=round(median(lake.read_ms), 1),
            )
            lake.append(span("crash-test", 1, {"user": "last"}))
            process.kill()
            process.wait()
        with local_server(binary, root) as (lake, _):
            result["last_ack_recovered"] = len(lake.details("crash-test")) == 1
            result["restart_mismatches"] = sum(
                history(lake, sid, seq) != expected for sid, seq, expected in checks
            )
    print(json.dumps(result, indent=2))
    if (
        errors
        or result["restart_mismatches"]
        or not result["last_ack_recovered"]
        or not result["cross_session_link_tempo"]
        or not result["scoped_task_sql"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
