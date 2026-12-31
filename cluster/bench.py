#!/usr/bin/env python3
"""Times everyday requests on a running cluster.

Usage: bench.py <model id> <device>[,<device>...]   (names as in `cluster.sh status`)
Loads the model on exactly those devices, runs each task four times and prints the median
of the last three, then unloads the model. Needs a cluster with no model loaded.
"""

import json
import statistics
import sys
import time
import urllib.parse
import urllib.request

API = "http://localhost:52415"
TEXT = " ".join(
    f"Toplantı {i}: ekip {i % 9} bütçeyi {i * 37 % 900} bin lira olarak açıkladı ve "
    f"teslim tarihini {i % 28 + 1} Mart'a aldı."
    for i in range(1, 131)
)
TASKS = {
    "soru": ("Gökyüzü neden mavi görünür? Üç cümleyle anlat.", 150),
    "kod": (
        "Write a Python function that parses an nginx access log and returns the ten "
        "most frequent IP addresses. Include type hints and a short docstring.",
        400,
    ),
    "uzun metin": (TEXT + "\n\nBu notları beş maddede özetle.", 200),
}


def call(path: str, body: object = None, method: str | None = None):
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(
        API + path, data, {"content-type": "application/json"}, method=method
    )
    return urllib.request.urlopen(request, timeout=300)


def state():
    return json.load(call("/state"))


def ask(model: str, prompt: str, limit: int) -> tuple[int, float, float]:
    """Prompt tokens, seconds to the first token, and tokens per second after it."""
    # A new first line, so nothing is reused from the previous run's cache
    body = {
        "model": model,
        "stream": True,
        "stream_options": {"include_usage": True},
        "enable_thinking": False,
        "max_tokens": limit,
        "messages": [{"role": "user", "content": f"[{time.time_ns()}]\n{prompt}"}],
    }
    started = time.perf_counter()
    first = last = 0.0
    usage = {}
    for line in call("/v1/chat/completions", body):
        if not line.startswith(b"data: {"):
            continue
        chunk = json.loads(line[6:])
        usage = chunk.get("usage") or usage
        if chunk.get("choices") and chunk["choices"][0]["delta"].get("content"):
            last = time.perf_counter()
            first = first or last
    produced = usage["completion_tokens"]
    return (
        usage["prompt_tokens"],
        first - started,
        (produced - 1) / (last - first),
    )


def main() -> None:
    model, wanted = sys.argv[1], sys.argv[2].split(",")
    now = state()
    if now["instances"]:
        sys.exit("A model is loaded: stop it first")
    ids = [
        next(
            node
            for node, who in now["nodeIdentities"].items()
            if name.lower() in who["friendlyName"].lower()
        )
        for name in wanted
    ]
    query = urllib.parse.urlencode({"model_id": model, "node_ids": ids}, doseq=True)
    previews = json.load(call(f"/instance/previews?{query}"))["previews"]
    chosen = next(
        (
            p["instance"]
            for p in previews
            if p["instance"]
            and p["sharding"] == "Pipeline"
            and p["instance_meta"] == "MlxRing"
            and len(p["memory_delta_by_node"] or {}) == len(ids)
        ),
        None,
    )
    if chosen is None:
        sys.exit(f"Can't place it there: {[p['error'] for p in previews]}")
    shards = next(iter(chosen.values()))["shardAssignments"]
    layers = []
    for node, name in zip(ids, wanted, strict=True):
        shard = shards["runnerToShard"][shards["nodeToRunner"][node]]
        part = next(iter(shard.values()))
        layers.append(f"{name} {part['endLayer'] - part['startLayer']}")

    started = time.perf_counter()
    call(
        "/instance",
        {
            "instance": chosen,
            "constraints": {"min_nodes": len(ids), "pinned_nodes": ids},
        },
    ).read()
    while True:
        runners = [next(iter(r)) for r in state()["runners"].values()]
        if len(runners) == len(ids) and set(runners) == {"RunnerReady"}:
            break
        if time.perf_counter() - started > 900:
            sys.exit(f"Didn't load: {runners}")
        time.sleep(0.5)
    print(
        f"{model}, layers: {', '.join(layers)}; "
        f"loaded in {time.perf_counter() - started:.0f} s",
        flush=True,
    )
    try:
        for name, (prompt, limit) in TASKS.items():
            runs = [ask(model, prompt, limit) for _ in range(4)][1:]
            tokens, wait, speed = (
                statistics.median(x) for x in zip(*runs, strict=True)
            )
            print(
                f"  {name}: {tokens:.0f} prompt tokens, first token {wait:.2f} s, "
                f"{speed:.1f} token/s  "
                f"(waits {', '.join(f'{r[1]:.2f}' for r in runs)})",
                flush=True,
            )
    finally:
        for instance in state()["instances"]:
            call(f"/instance/{instance}", method="DELETE").read()
        while state()["instances"] or state()["runners"]:
            time.sleep(0.5)


if __name__ == "__main__":
    main()
