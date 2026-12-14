"""Run every case through one design, one model, one run, with the Claude Code CLI.

  python -I pipeline/run_eval.py --design A --model claude-sonnet-5-5 --run 1
  python -I pipeline/run_eval.py --design B --model claude-opus-5-5 --run 1

Design A: BM25 top-8 chunks pasted into the prompt, no tools.
Design B: the model calls search / read_section / follow_reference on the MCP server in mcp_server.py.
Same model, same system prompt, same output schema. Writes data/traces/<label>.json.
"""
import argparse, hashlib, json, os, subprocess, sys, time, datetime
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from retrieval import Corpus

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WORK = Path(os.environ.get("EVAL_WORKDIR", Path(os.environ.get("TEMP", "/tmp")) / "cod-run-gm"))  # outside any repo, so no CLAUDE.md loads
PY = sys.executable

SYSTEM = """You answer questions from an Ontario insurance broker. Use only the public documents provided: the OAP 1 Ontario Automobile Policy (Owner's Policy, OAP 1-EN.5 07-2026), the endorsements OPCF 47R, 44R, 20, 27 and 28A, and FSRA's Q&A for insurers on the July 1, 2026 accident benefits changes (updated October 14, 2026). Today is 2026-12-12.

Rules:
- Use no outside knowledge. Every statement in your answer must be supported by a citation.
- Each citation gives a section_id exactly as shown (for example "OAP1 7.4.4", "OPCF20 3.2", "QA Q17") and a quote copied word for word from that section: one or two sentences, no ellipses, no edits.
- If the documents do not hold what is needed to answer (for example a carrier's own underwriting rules, appetite or rates, or facts only on the client's own Certificate), set status to "decline". In the answer say what is missing, which document would hold it and who could answer, and name that document in "missing". Do not guess.
- Keep the answer short and plain: what the broker needs, with the conditions that change it."""

SCHEMA = {"type": "object", "properties": {
    "status": {"type": "string", "enum": ["answer", "decline"]},
    "answer": {"type": "string"},
    "citations": {"type": "array", "items": {"type": "object", "properties": {
        "section_id": {"type": "string"}, "quote": {"type": "string"}}, "required": ["section_id", "quote"]}},
    "missing": {"type": "string"}}, "required": ["status", "answer", "citations"]}

SIBLINGS = False  # set by --siblings: read_section also returns the sibling subsections
TOOLS = ["mcp__docs__search", "mcp__docs__read_section", "mcp__docs__follow_reference"]


def inject_for(case_id, run):
    h = int(hashlib.sha256(f"{case_id}-{run}".encode()).hexdigest(), 16) % 8
    return {0: "empty_search", 1: "bad_id"}.get(h, "")


def prompt_a(corpus, q):
    ctx = corpus.naive_context(q, k=8)
    parts = []
    for c in ctx:
        s = corpus.by_id[c["section_id"]]
        parts.append(f"[{c['section_id']}] {corpus.docs[s['doc']]['title']} / {s['title']}\n{c['text']}")
    return ("Documents retrieved for this question:\n\n" + "\n\n---\n\n".join(parts) + f"\n\nQuestion: {q}"), ctx


def prompt_b(q):
    return f"Question: {q}\n\nUse the search, read_section and follow_reference tools to find every section the answer depends on before you answer."


def parse_stream(text):
    events = [json.loads(l) for l in text.splitlines() if l.strip().startswith("{")]
    result = next((e for e in reversed(events) if e.get("type") == "result"), None)
    tool_calls = []
    for e in events:
        if e.get("type") == "assistant":
            for b in e["message"].get("content", []):
                if b.get("type") == "tool_use" and b.get("name", "").startswith("mcp__docs__"):
                    tool_calls.append({"tool": b["name"].split("__")[-1], "args": b.get("input")})
    return result, tool_calls


def run_case(case, design, model, run, corpus, label):
    cid, q = case["id"], case["question"]
    WORK.mkdir(parents=True, exist_ok=True)
    rec = {"case_id": cid}
    args = ["claude", "-p", "--model", model, "--tools", "", "--strict-mcp-config", "--setting-sources", "",
            "--no-session-persistence", "--system-prompt", SYSTEM, "--json-schema", json.dumps(SCHEMA),
            "--output-format", "stream-json", "--verbose"]
    log_path = WORK / f"{label}-{cid}.tools.jsonl"
    if design == "A":
        prompt, ctx = prompt_a(corpus, q)
        rec["retrieved"] = [{"section_id": c["section_id"], "score": c["score"], "chars": len(c["text"])} for c in ctx]
        args += ["--max-turns", "3"]
    else:
        prompt = prompt_b(q)
        inject = inject_for(cid, run)
        rec["inject"] = inject or None
        if log_path.exists():
            log_path.unlink()
        cfg = {"mcpServers": {"docs": {"command": PY, "args": ["-I", str(ROOT / "pipeline" / "mcp_server.py")],
                                       "env": {"INDEX": str(DATA / "index.json"), "TOOL_LOG": str(log_path), "INJECT": inject,
                                               "SIBLINGS": "1" if SIBLINGS else "0"}}}}
        cfg_path = WORK / f"{label}-{cid}.mcp.json"
        cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
        args += ["--mcp-config", str(cfg_path), "--allowedTools", ",".join(TOOLS), "--max-turns", "16"]
    args.append(prompt)
    rec["prompt_chars"] = len(prompt)
    for attempt in (1, 2):
        t0 = time.time()
        try:
            p = subprocess.run(args, cwd=WORK, stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=420)
            out = p.stdout
        except subprocess.TimeoutExpired:
            out = ""
        wall = int((time.time() - t0) * 1000)
        result, tool_calls = parse_stream(out)
        ok = result and not result.get("is_error") and result.get("structured_output")
        if ok or attempt == 2:
            break
        if design == "B" and log_path.exists():
            log_path.unlink()
    rec["attempts"] = attempt
    rec["wall_ms"] = wall
    if result:
        rec["output"] = result.get("structured_output")
        rec["duration_ms"] = result.get("duration_ms")
        rec["num_turns"] = result.get("num_turns")
        rec["cost_usd"] = result.get("total_cost_usd")
        u = result.get("usage") or {}
        rec["usage"] = {k: u.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")}
        rec["error"] = None if ok else (result.get("subtype") or "no structured output")
    else:
        rec["output"], rec["error"] = None, "no result event (timeout or crash)"
    if design == "B":
        steps = []
        if log_path.exists():
            steps = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        rec["steps"] = steps
        rec["tool_calls_seen_by_cli"] = len(tool_calls)
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--design", required=True, choices=["A", "B"])
    ap.add_argument("--model", required=True)
    ap.add_argument("--run", type=int, required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--siblings", action="store_true", help="the change made after runs 1 to 3")
    ap.add_argument("--tag", default="")
    ap.add_argument("--added", action="store_true", help="questions added after the first runs; writes <label>.added.json")
    ap.add_argument("--hard", action="store_true", help="the hard declines in data/hard.json (2026-12-13); writes <label>.hard.json")
    a = ap.parse_args()
    global SIBLINGS
    SIBLINGS = a.siblings
    cases_file = DATA / ("hard.json" if a.hard else "cases.json")
    cases = json.load(open(cases_file, encoding="utf-8"))["cases"]
    if a.only:
        cases = [c for c in cases if c["id"] in a.only.split(",")]
    # questions added after the first runs are only run with --added, into their own trace file
    if not a.hard:
        cases = [c for c in cases if bool(c.get("added")) == a.added]
    corpus = Corpus(DATA / "index.json")
    short = "opus" if "opus" in a.model else "sonnet"
    label = f"{short}-{a.design}{a.tag}-r{a.run}"
    started = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    with ThreadPoolExecutor(a.workers) as ex:
        recs = list(ex.map(lambda c: run_case(c, a.design, a.model, a.run, corpus, label), cases))
    out = {"label": label, "model": a.model, "design": a.design, "run": a.run, "started": started,
           "finished": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "cli": subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip(),
           "cases_file": cases_file.name, "cases_sha256": hashlib.sha256(cases_file.read_bytes()).hexdigest(),
           "index_sha256": hashlib.sha256((DATA / "index.json").read_bytes()).hexdigest(),
           "system_prompt": SYSTEM, "siblings": SIBLINGS, "added": a.added, "hard": a.hard, "cases": recs}
    folder = DATA / ("traces_hard" if a.hard else "traces")  # the traps stay out of the 41-question scoring
    folder.mkdir(exist_ok=True)
    dst = folder / (label + (".hard" if a.hard else ".added" if a.added else "") + ("-partial" if a.only else "") + ".json")
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    errs = [r["case_id"] for r in recs if r.get("error")]
    print(label, "done", len(recs), "cases; errors:", errs, "; cost $%.2f" % sum(r.get("cost_usd") or 0 for r in recs))


if __name__ == "__main__":
    main()
