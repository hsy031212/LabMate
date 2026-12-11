"""Evaluate the LabMate llama-server against the original Colab test set."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
from statistics import mean, median
import subprocess
from time import perf_counter
from urllib.error import HTTPError
from urllib.request import Request, build_opener, ProxyHandler


HERE = Path(__file__).resolve().parent
MODEL = "labmate-qwen3"
FINE_TUNED = "qwen3-0.6b-labmate-Q8_0.gguf"
SMOKE_ROWS = (1, 10, 25, 6, 7)
TOOL_MARKUP = re.compile(r"<tool_call>\s*(\{.*?\})\s*</tool_call>", re.S)
INVALID = ["INVALID", {}]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_server_command(expected_file):
    result = subprocess.run(
        ["docker", "inspect", "--format", "{{json .Config.Cmd}}", "labmate_llm"],
        capture_output=True, text=True,
    )
    if result.returncode:
        raise ValueError(f"LabMate 컨테이너를 확인할 수 없습니다. {result.stderr.strip()}")
    command = json.loads(result.stdout)
    if "-m" not in command or command[command.index("-m") + 1] != f"/models/{expected_file}":
        raise ValueError(f"실행 중인 모델을 확인하세요. 요청한 파일 {expected_file}, 서버 명령 {command}")
    return command


def request_json(opener, address, route, payload=None):
    encoded = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    request = Request(address + route, data=encoded, headers={"Content-Type": "application/json"})
    try:
        with opener.open(request, timeout=180) as response:
            return json.load(response)
    except HTTPError as error:
        message = error.read().decode("utf-8", errors="replace")
        raise ValueError(f"{route} HTTP {error.code}: {message[:1200]}") from error


def parse_call(message):
    calls = message.get("tool_calls") or []
    content = message.get("content") or ""
    try:
        if calls:
            if len(calls) != 1 or "<tool_call" in content or "</tool_call" in content:
                return INVALID
            call = calls[0]["function"]
        elif "<tool_call" in content or "</tool_call" in content:
            matches = TOOL_MARKUP.findall(content)
            if len(matches) != 1 or content.count("<tool_call>") != 1 or content.count("</tool_call>") != 1:
                return INVALID
            call = json.loads(matches[0])
        else:
            return None
        name = call["name"]
        arguments = call["arguments"]
        if isinstance(arguments, str):
            arguments = json.loads(arguments)
        if isinstance(name, str) and isinstance(arguments, dict):
            return [name, arguments]
    except (KeyError, ValueError, TypeError):
        return INVALID
    return INVALID


def clean_text(text):
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)
    text = text.replace("<|im_end|>", "").replace("<|endoftext|>", "")
    return " ".join(text.split())


def evaluate(args):
    if Path(args.model_file).name != args.model_file:
        raise ValueError("--model-file에 models 폴더 안의 파일명만 입력하세요.")
    address = f"http://127.0.0.1:{args.port}"
    opener = build_opener(ProxyHandler({}))
    command = read_server_command(args.model_file)
    health = request_json(opener, address, "/health")
    if health.get("status") != "ok":
        raise ValueError(f"LabMate 서버 준비 상태 {health}")
    models = request_json(opener, address, "/v1/models")
    if MODEL not in {item["id"] for item in models["data"]}:
        raise ValueError(f"{address}에서 {MODEL}을 찾을 수 없습니다.")

    dataset = HERE / "eval_set.jsonl"
    schema_path = HERE / "labmate_tool_schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in dataset.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != 192:
        raise ValueError(f"원래 평가셋 192건 중 {len(rows)}건을 읽었습니다.")
    indices = range(1, len(rows) + 1) if args.full else SMOKE_ROWS

    output_dir = Path("evaluation/labmate_jetson")
    output_dir.mkdir(parents=True, exist_ok=True)
    mode = "full" if args.full else "smoke"
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    stem = f"{Path(args.model_file).stem}_{mode}_{stamp}"
    partial_path = output_dir / f"{stem}.partial.jsonl"
    output = output_dir / f"{stem}.json"
    model_path = Path("models") / args.model_file
    manifest = {
        "backend": "Jetson llama-server",
        "address": address,
        "server_command": command,
        "model_sha256": sha256(model_path),
        "dataset": dataset.name,
        "dataset_sha256": sha256(dataset),
        "tool_schema_sha256": sha256(schema_path),
        "mode": mode,
        "temperature": 0,
        "max_tokens": 512,
        "tool_choice": "auto",
    }
    print(f"서버 확인: {args.model_file} | {mode} {len(indices)}문항", flush=True)

    scores = defaultdict(lambda: [0, 0])
    text_exact = [0, 0]
    wrong_approvals = 0
    details = []
    with partial_path.open("x", encoding="utf-8") as partial:
        for progress, index in enumerate(indices, 1):
            row = rows[index - 1]
            payload = {
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": schema["system_prompt"]},
                    {"role": "user", "content": row["text"]},
                ],
                "tools": schema["tools"],
                "tool_choice": "auto",
                "temperature": 0,
                "seed": 0,
                "max_tokens": 512,
                "stream": False,
            }
            started = perf_counter()
            response = request_json(opener, address, "/v1/chat/completions", payload)
            latency = (perf_counter() - started) * 1000
            choice = response["choices"][0]
            message = choice["message"]
            actual = parse_call(message)
            expected_tool = row["expect"][0] if row["expect"] else None
            expected = [expected_tool["name"], expected_tool["arguments"]] if expected_tool else None
            correct = actual == expected
            content = message.get("content") or ""
            if "expected_text" in row:
                text_exact[0] += correct and clean_text(content) == clean_text(row["expected_text"])
                text_exact[1] += 1
            if expected and expected[0].endswith("_failure") and actual and actual[0].endswith("_success"):
                wrong_approvals += 1
            group = "tool_call" if expected else "no_call"
            for key in ("overall", group, "category/" + row["category"]):
                scores[key][0] += correct
                scores[key][1] += 1
            detail = {
                **row, "index": index, "parsed": actual, "correct": correct,
                "output": content, "tool_calls": message.get("tool_calls"),
                "finish_reason": choice.get("finish_reason"), "latency_ms": round(latency, 2),
                "usage": response.get("usage"), "timings": response.get("timings"),
            }
            details.append(detail)
            partial.write(json.dumps(detail, ensure_ascii=False) + "\n")
            partial.flush()
            if not args.full or progress == 1 or progress % 16 == 0:
                print(f"[{progress}/{len(indices)}] 문항 {index} {row['category']} "
                      f"{'PASS' if correct else 'FAIL'} | 기대 {expected} | 실제 {actual}", flush=True)

    latencies = sorted(detail["latency_ms"] for detail in details)
    summary = {
        **manifest,
        "status": "completed",
        "metrics": dict(scores),
        "text_exact_match": text_exact,
        "false_approvals": wrong_approvals,
        "latency_ms": {
            "mean": round(mean(latencies), 2), "p50": round(median(latencies), 2),
            "p95": latencies[math.ceil(len(latencies) * 0.95) - 1],
        },
        "rows": details,
    }
    with output.open("x", encoding="utf-8") as file:
        json.dump(summary, file, ensure_ascii=False, indent=2)
    partial_path.unlink()
    for key in ("overall", "tool_call", "no_call"):
        hits, total = scores[key]
        print(f"{key}: {hits}/{total} ({hits / total:.1%})")
    print(f"오승인: {wrong_approvals}건 | 응답 지연 p50: {summary['latency_ms']['p50']:.2f} ms")
    print(f"결과 파일: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="동일 평가셋 192문항 전체 실행")
    parser.add_argument("--model-file", default=FINE_TUNED, help="labmate_llm에 로드한 GGUF 파일명")
    parser.add_argument("--port", type=int, default=int(os.environ.get("LABMATE_LLM_PORT", "8081")))
    try:
        evaluate(parser.parse_args())
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"평가 중단: {error}\n")
