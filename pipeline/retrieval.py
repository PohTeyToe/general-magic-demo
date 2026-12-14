"""Retrieval shared by both designs.

Design A (naive): fixed-size chunks of every section, BM25 top-k, pasted into the prompt.
Design B (structured): BM25 over whole sections (title + coverage + text), with an optional coverage
filter, plus read_section and follow_reference over the "changed by" links.
"""
import json, math, re
from collections import Counter
from pathlib import Path

STOP = set("a an the of to in on for and or is are was were be been it its this that these those with by as at from "
           "do does did can could will would should my our your their they them he she his her we you i me if not no "
           "any all what which who whom how when where why than then so there here has have had about into over under".split())


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+(?:\.[0-9]+)*", text.lower()) if w not in STOP]


class BM25:
    def __init__(self, docs, k1=1.4, b=0.75):
        self.docs = [Counter(tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.docs]
        self.avg = sum(self.len) / max(1, len(self.len))
        df = Counter()
        for c in self.docs:
            df.update(c.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query):
        q = tokens(query)
        out = []
        for i, c in enumerate(self.docs):
            s = 0.0
            for w in q:
                if w in c:
                    tf = c[w]
                    s += self.idf[w] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            out.append(s)
        return out


class Corpus:
    def __init__(self, index_path):
        self.idx = json.load(open(index_path, encoding="utf-8"))
        self.sections = self.idx["sections"]
        self.by_id = {s["id"]: s for s in self.sections}
        self.docs = {d["id"]: d for d in self.idx["docs"]}
        self.sec_bm25 = BM25([f"{s['title']} {s['title']} {s['coverage']} {self.docs[s['doc']]['title']} {s['text']}" for s in self.sections])
        # naive chunks: 900-character windows inside each section, labelled with the section they came from
        self.chunks = []
        for s in self.sections:
            t = s["text"]
            for start in range(0, max(1, len(t)), 800):
                piece = t[start:start + 900]
                if piece.strip():
                    self.chunks.append({"section_id": s["id"], "text": piece})
        self.chunk_bm25 = BM25([c["text"] for c in self.chunks])

    # ---- design A
    def naive_context(self, question, k=8):
        sc = self.chunk_bm25.scores(question)
        top = sorted(range(len(sc)), key=lambda i: -sc[i])[:k]
        return [dict(self.chunks[i], score=round(sc[i], 2)) for i in top]

    # ---- design B tools
    def search(self, query, coverage=None, k=8):
        sc = self.sec_bm25.scores(query)
        order = sorted(range(len(sc)), key=lambda i: -sc[i])
        res = []
        for i in order:
            s = self.sections[i]
            if sc[i] <= 0:
                break
            if coverage and coverage.lower() not in s["coverage"].lower():
                continue
            res.append({"section_id": s["id"], "document": self.docs[s["doc"]]["title"], "title": s["title"],
                        "coverage": s["coverage"], "snippet": s["text"][:220], "linked_sections": len(s["links"])})
            if len(res) >= k:
                break
        return res

    def siblings(self, s):
        """Other subsections of the same numbered part (OPCF27 3.2.1 to 3.2.5). Limits are often split across
        siblings, and an agent that reads some of them misses the rest (the M03 failure in runs 1 to 3)."""
        if "." not in s["num"]:
            return []
        parent = s["num"].rsplit(".", 1)[0]
        sib = [o for o in self.sections if o["doc"] == s["doc"] and o["id"] != s["id"]
               and o["num"].rsplit(".", 1)[0] == parent and o["num"].count(".") == s["num"].count(".")]
        full = sum(len(o["text"]) for o in sib) <= 2500
        return [{"section_id": o["id"], "title": o["title"], "text": o["text"] if full else o["text"][:240]} for o in sib]

    def read_section(self, section_id, with_siblings=False):
        s = self.by_id.get(section_id.strip())
        if not s:
            return None
        out = {"section_id": s["id"], "document": self.docs[s["doc"]]["title"], "edition": self.docs[s["doc"]]["edition"],
                "title": s["title"], "coverage": s["coverage"], "text": s["text"],
                "links": [{"other": l["to"] if l["from"] == s["id"] else l["from"],
                           "relation": (l["kind"] if l["from"] == s["id"] else {"changes": "changed by", "refers to": "referred to by", "explains": "explained by"}[l["kind"]])}
                          for l in s["links"]]}
        if with_siblings:
            out["same_part"] = self.siblings(s)
        return out

    def follow_reference(self, section_id):
        s = self.by_id.get(section_id.strip())
        if not s:
            return None
        out = []
        for l in s["links"]:
            other = l["to"] if l["from"] == s["id"] else l["from"]
            o = self.by_id[other]
            rel = l["kind"] if l["from"] == s["id"] else {"changes": "changed by", "refers to": "referred to by", "explains": "explained by"}[l["kind"]]
            # the link note is our own wording, so the model never sees it: only the relation and the whole source text.
            # Runs recorded before 2026-12-12 round 1 cut this text at 3,000 characters (see CHANGES.md, C5).
            out.append({"section_id": other, "relation": f"{s['id']} {rel} {other}",
                        "title": o["title"], "text": o["text"]})
        return out
