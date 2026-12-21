"""Local, single-client Glimmer A/B. Python 3.10+. No model output is saved."""
import hashlib
import json
import random
import sys
import time
import urllib.request
from pathlib import Path

API = "http://127.0.0.1:18119"
CASES = json.loads(Path(__file__).with_name("cases.json").read_text(encoding="utf8"))
GROUPS = {"code": ["code"], "mail": ["jp"], "long": [f"longcode{i}" for i in range(3)],
          "keys": [f"keys{i}" for i in range(3)], "short": [f"j{i}" for i in range(12)],
          "prose": ["text0", "text1"], "other": ["sample", "fallback"]}


def request(name):
    params = CASES[name]["params"].copy()
    prompt = CASES[name]["prompt"]
    if "{TABLE}" in prompt:
        rng = random.Random(87651 + 66400)
        table = "".join(f"伝票{i:06d} 確認番号 {rng.getrandbits(32):08X} 金額 {rng.randrange(20000)}円\n"
                        for i in range(3405))
        prompt = prompt.replace("{TABLE}", table)
    return dict(params, messages=[dict(role="user", content=prompt)])


def post(path, payload):
    return urllib.request.urlopen(urllib.request.Request(
        API + path, json.dumps(payload).encode(), {"Content-Type": "application/json"}), timeout=900)


FULL_TASKS = {
    "ranges": "Python関数 merge_ranges(xs) を書く。整数の閉区間タプルのリストを受け取り、重なる区間だけを統合し、開始順のタプルのリストを返す。隣接するだけなら統合しない。入力を変更しない。",
    "recent": "Python関数 recent(xs, k) を書く。文字列リストの末尾から重複なく最大k個を選び、新しい順で返す。kが0以下なら空リスト。入力を変更しない。"
}
FULL_CODE = ["longcode0", "longcode1", "longcode2", "ranges", "recent"]


def full_request(name):
    if name in FULL_TASKS or name == "longjp1":
        body = request("ledger")
        prefix, marker, _ = body["messages"][0]["content"].partition("伝票番号 000102")
        if not marker:
            raise ValueError("Unexpected ledger format")
        if name == "longjp1":
            suffix = "台帳の集計は不要です。別件です。" + CASES["text0"]["prompt"]
        else:
            suffix = ("上の検索指示を取り消します。台帳は無視して、次の依頼だけに応じてください。"
                      + FULL_TASKS[name] + "標準組み込みのみ使い、空入力を含むassertを6つ付けること。Pythonコードブロック1つだけで回答してください。")
        body["messages"][0]["content"] = prefix + suffix
    else:
        body = request(name)
    body.update(max_tokens=1536, cache_prompt=True, id_slot=1)
    return body


def run(name, full=False):
    body = full_request(name) if full else request(name)
    start = time.perf_counter()
    first = None
    answer = reason = ""
    timing = usage = finish = None
    with post("/v1/chat/completions", body) as response:
        for line in response:
            if not line.startswith(b"data:"):
                continue
            raw = line[5:].strip()
            if raw == b"[DONE]":
                break
            event = json.loads(raw)
            if "error" in event:
                raise RuntimeError(event["error"])
            timing = event.get("timings") or timing
            usage = event.get("usage") or usage
            for choice in event.get("choices", []):
                delta = choice.get("delta", {})
                if first is None and any(delta.get(k) for k in ("content", "reasoning_content", "reasoning")):
                    first = time.perf_counter() - start
                answer += delta.get("content") or ""
                reason += delta.get("reasoning_content") or delta.get("reasoning") or ""
                finish = choice.get("finish_reason") or finish
        else:
            raise RuntimeError("Incomplete event stream")
    wall = time.perf_counter() - start
    if first is None or not finish or not usage or not timing or usage["completion_tokens"] != timing["predicted_n"]:
        raise RuntimeError(f"Invalid counters for {name}")
    if name.startswith(("keys", "longcode")) and timing["cache_n"] < 65000:
        raise RuntimeError("Long prompt cache miss")
    if full:
        if finish != "stop" or timing["cache_n"] < 65000 or wall <= first:
            raise RuntimeError(f"Incomplete generation or cache miss for {name}")
        return dict(tokens=usage["completion_tokens"], first=first, wall=wall,
                    cached=timing["cache_n"], accepted=timing["draft_n_accepted"],
                    proposed=timing["draft_n"], answer_sha256=hashlib.sha256(answer.encode()).hexdigest())
    expected = CASES[name]["expected"]
    digest = hashlib.sha256(json.dumps([body, answer, reason, finish], sort_keys=True).encode()).hexdigest()
    return dict(ttft=first, cache=timing["cache_n"], pp=timing["prompt_ms"], prompt=usage["prompt_tokens"],
                digest=digest, ok=None if expected is None else answer.strip() == expected,
                tokens=timing["predicted_n"], ms=timing["predicted_ms"],
                accepted=timing.get("draft_n_accepted", 0), drafted=timing.get("draft_n", 0))


def compare(a, b):
    rows = [json.loads(Path(f).read_text()) for f in (a, b)]
    groups = {**GROUPS, "total": [name for group in GROUPS.values() for name in group]}
    for group, names in groups.items():
        rates = []
        for row in rows:
            rates.append(sum(row[n]["tokens"] for n in names)*1000/sum(row[n]["ms"] for n in names))
        diff = [n for n in names if rows[0][n]["digest"] != rows[1][n]["digest"]]
        bad = [[n for n in names if row[n]["ok"] is False] for row in rows]
        latency = ""
        if all("ttft" in row[n] for row in rows for n in names):
            means = [1000 * sum(row[n]["ttft"] for n in names) / len(names) for row in rows]
            latency = "%.1f -> %.1f ms mean TTFT" % tuple(means)
        print(group, "%.2f -> %.2f tok/s" % tuple(rates), latency, "changed", diff, "misses", bad)


def full_summary(rows):
    for names in (FULL_CODE, ["longjp1"]):
        group = [rows[n] for n in names]
        seconds = sum(r["wall"] - r["first"] for r in group)
        rate = sum(r["tokens"] - 1 for r in group) / seconds
        print("code" if names == FULL_CODE else "Japanese", round(rate, 2), "tok/s",
              round(sum(r["wall"] for r in group), 3), "s",
              sum(r["accepted"] for r in group), "/", sum(r["proposed"] for r in group))


def main(args):
    if len(args) == 2 and args[0] == "summary":
        full_summary(json.loads(Path(args[1]).read_text()))
        return
    if len(args) == 2 and args[0] == "full":
        run("warm")
        with post("/slots/1?action=restore", {"filename": "ledger.bin"}) as response:
            if json.load(response)["n_restored"] < 66000:
                raise RuntimeError("Snapshot too short")
        rows = {n: run(n, full=True) for n in FULL_CODE + ["longjp1"]}
        with open(args[1], "x") as out:
            json.dump(rows, out, indent=2)
        full_summary(rows)
        return
    if len(args) == 3 and args[0] == "compare":
        compare(*args[1:])
        return
    if args == ["seed"]:
        run("warm")
        seed = run("ledger")
        if seed["ok"] is not True:
            raise RuntimeError("Wrong ledger answer")
        print("ledger TTFT (s)", seed["ttft"], "cached", seed["cache"])
        with post("/slots/1?action=save", {"filename": "ledger.bin"}) as response:
            saved = json.load(response)["n_saved"]
            if saved < 66000:
                raise RuntimeError("Seed too short")
            print("saved", saved)
        return
    if len(args) != 2 or args[0] != "run":
        raise SystemExit("bench.py seed | full FILE | summary FILE | run FILE | compare FILE FILE")
    results = {}
    for name in CASES:
        if name == "ledger":
            continue
        if name == "prep":
            with post("/slots/1?action=restore", {"filename": "ledger.bin"}) as response:
                if json.load(response)["n_restored"] < 66000:
                    raise RuntimeError("Snapshot too short")
        results[name] = run(name)
        print(name, results[name]["ok"], flush=True)
    with open(args[1], "x") as out:
        json.dump(results, out, indent=2)


if __name__ == "__main__":
    main(sys.argv[1:])
