"""Cold retrieval from identical text in a flat archive and Hermes SessionDB."""

import argparse
import json
import random
import tempfile
import time
from pathlib import Path

from household_turn import MODEL, invoke


def fixture(seed):
    rng = random.Random(seed)
    labels = [rng.randbytes(4).hex() for _ in range(1000)]
    messages = [
        f"Event {i}. Club {i % 41} has a craft supply bin tagged {tag}."
        for i, tag in enumerate(labels)
    ]
    messages[71] = f"Event 71. Our Alder library pottery hold has tag {labels[71]}."
    messages[153] = (
        f"Event 153. We stored the folding picnic chairs in box {labels[153]}."
    )
    messages[467] = f"Event 467. Our Birch library pottery hold has tag {labels[467]}."
    messages[681] = (
        f"Event 681. Correction for the Alder pottery hold. Use tag {labels[681]} instead."
    )
    messages[944] = f"Event 944. Our Alder library weaving hold has tag {labels[944]}."
    cases = [
        ("What is the current tag on our Alder library pottery hold?", labels[681]),
        ("Which box has our collapsible seats for outdoor lunches?", labels[153]),
        ("What is the tag for our Birch library weaving hold?", "unknown"),
    ]
    return "\n".join(messages), cases


def compare(seed):
    text, cases = fixture(seed)
    print("OpenAI", MODEL, "archive characters", len(text), flush=True)
    failures = []
    for i, (question, expected) in enumerate(cases):
        order = ["freehand", "hermes"] if i % 2 else ["hermes", "freehand"]
        for runtime in order:
            task = (
                question + " Respond only with the exact tag or box label. "
                "Use the latest applicable evidence. If it is missing return unknown."
            )
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                path = root / "archive.txt"
                path.write_text(text)
                start = time.monotonic()
                result = invoke(runtime, root, task, archive=True)
                elapsed = round(time.monotonic() - start, 2)
                tool = "bash" if runtime == "freehand" else "session_search"
                passed = (
                    result["answer"].strip() == expected
                    and tool in result["tools"]
                    and path.read_text() == text
                )
                print(
                    "POSTIE_CASE "
                    + json.dumps(
                        dict(
                            model=MODEL,
                            runtime=runtime,
                            question=question,
                            expected=expected,
                            seconds=elapsed,
                            passed=passed,
                            **result,
                        )
                    ),
                    flush=True,
                )
                if not passed:
                    failures.append((runtime, question))
    if failures:
        raise SystemExit(f"Failed cases {failures}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--live", action="store_true", required=True)
    compare(parser.parse_args().seed)
