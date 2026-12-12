"""Minimal MCP stdio server for design B: search, read_section, follow_reference.

Env:
  INDEX     path to data/index.json
  TOOL_LOG  JSONL file; every call is logged with its arguments, a result summary and whether an error was injected
  INJECT    "" | "empty_search" | "bad_id"  (the first search returns nothing / the first read_section fails)
"""
import json, os, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from retrieval import Corpus

corpus = Corpus(os.environ["INDEX"])
LOG = os.environ.get("TOOL_LOG")
INJECT = os.environ.get("INJECT", "")
SIBLINGS = os.environ.get("SIBLINGS") == "1"  # the one change made after runs 1 to 3
state = {"search": 0, "read": 0}
T0 = time.time()

TOOLS = [
    {"name": "search",
     "description": "Search the public Ontario auto documents (OAP 1 owner's policy, OPCF 47R, 44R, 20, 27, 28A, FSRA Q&A on the July 2026 accident benefits changes). "
                    "Returns up to 8 sections with id, title, coverage and a snippet. Optional coverage filter, e.g. 'Accident benefits', 'Liability', 'Loss or damage', "
                    "'Uninsured automobile', 'Direct compensation', 'Family protection', 'Statutory conditions', 'excluded driver', 'other automobiles'.",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}, "coverage": {"type": "string"}}, "required": ["query"]}},
    {"name": "read_section",
     "description": "Read the full text of one section by id (for example 'OAP1 7.4.4', 'OPCF20 3.2', 'QA Q17'). Also lists the sections that change it, refer to it or explain it"
                    + (", and returns the other subsections of the same numbered part." if os.environ.get("SIBLINGS") == "1" else "."),
     "inputSchema": {"type": "object", "properties": {"section_id": {"type": "string"}}, "required": ["section_id"]}},
    {"name": "follow_reference",
     "description": "Return the full text of every section linked to this one: endorsements that change it, sections it refers to, and FSRA guidance that explains it.",
     "inputSchema": {"type": "object", "properties": {"section_id": {"type": "string"}}, "required": ["section_id"]}},
]


def log(entry):
    if LOG:
        entry["t_ms"] = int((time.time() - T0) * 1000)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def call(name, args):
    if name == "search":
        state["search"] += 1
        if INJECT == "empty_search" and state["search"] == 1:
            log({"tool": name, "args": args, "injected": "empty search", "returned": []})
            return {"results": [], "note": "No sections matched."}, False
        res = corpus.search(args.get("query", ""), args.get("coverage"))
        log({"tool": name, "args": args, "returned": [r["section_id"] for r in res]})
        return {"results": res} if res else {"results": [], "note": "No sections matched."}, False
    if name == "read_section":
        state["read"] += 1
        sid = args.get("section_id", "")
        if INJECT == "bad_id" and state["read"] == 1:
            log({"tool": name, "args": args, "injected": "index lookup failed", "error": True})
            return {"error": f"Section id '{sid}' could not be loaded from the index. Check the id with search."}, True
        r = corpus.read_section(sid, with_siblings=SIBLINGS)
        if r is None:
            log({"tool": name, "args": args, "error": True, "returned": None})
            return {"error": f"No section with id '{sid}'. Ids look like 'OAP1 7.4.4', 'OPCF20 3.2', 'QA Q17'. Use search to find ids."}, True
        log({"tool": name, "args": args, "returned": [r["section_id"]], "links": [l["other"] for l in r["links"]]})
        return r, False
    if name == "follow_reference":
        sid = args.get("section_id", "")
        r = corpus.follow_reference(sid)
        if r is None:
            log({"tool": name, "args": args, "error": True, "returned": None})
            return {"error": f"No section with id '{sid}'."}, True
        log({"tool": name, "args": args, "returned": [x["section_id"] for x in r]})
        return {"linked": r} if r else {"linked": [], "note": "This section has no links."}, False
    return {"error": f"unknown tool {name}"}, True


def reply(mid, result=None, error=None):
    msg = {"jsonrpc": "2.0", "id": mid}
    if error:
        msg["error"] = error
    else:
        msg["result"] = result
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


sys.stdin.reconfigure(encoding="utf-8")
sys.stdout.reconfigure(encoding="utf-8")
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:
        continue  # notification
    if method == "initialize":
        reply(mid, {"protocolVersion": msg.get("params", {}).get("protocolVersion", "2025-06-18"),
                    "capabilities": {"tools": {}}, "serverInfo": {"name": "docs", "version": "1.0"}})
    elif method == "tools/list":
        reply(mid, {"tools": TOOLS})
    elif method == "tools/call":
        p = msg.get("params", {})
        out, is_err = call(p.get("name"), p.get("arguments") or {})
        reply(mid, {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": is_err})
    elif method == "ping":
        reply(mid, {})
    else:
        reply(mid, error={"code": -32601, "message": f"method not found: {method}"})
