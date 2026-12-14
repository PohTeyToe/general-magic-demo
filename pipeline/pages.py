"""Page images and sentence positions for the FSRA PDFs, so the site can draw a clause on the real page.

  python -I pipeline/pages.py raw public

Needs poppler's pdftoppm and pdftotext (-bbox-layout) and Pillow. For each PDF in DOCS it writes
public/pages/<doc>-<n>.webp and, for every section in data/index.json, splits the text into sentences
and finds each sentence's words on the page. It aligns the section text (from data/index.json) to the
PDF's own words by token, so a sentence only gets boxes when most of its words were found in order.
Writes public/data/sentences.json. The FSRA Q&A is a web page, not a PDF: its sentences have no boxes.
"""
import difflib, html, json, os, re, shutil, subprocess, sys, tempfile, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = {"OAP1": "oap1.pdf", "OPCF47R": "opcf47r.pdf", "OPCF44R": "opcf44r.pdf",
        "OPCF20": "opcf20.pdf", "OPCF27": "opcf27.pdf", "OPCF28A": "opcf28a.pdf"}
POPPLER = os.environ.get("POPPLER_BIN", "")
WORD_RE = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def tool(name):
    return str(Path(POPPLER) / name) if POPPLER else name


def toks(text):
    t = unicodedata.normalize("NFKD", text).lower()
    return re.findall(r"[a-z0-9]+", t)


RULE_AGAIN = re.compile(r"\s*(We (won't|will not|do not|don't)\b|\d+\.\s|[\ufffd\u2022\u201c\"']|In this instance\b|If you are insured\b)")


EXAMPLE_SUMS = re.compile(r"\d%, or \$|\(\$[\d,]+ ?[-\u2212] ?\$")  # "95%, or $190,000": still working the example


DANGLING = re.compile(r"(\b(your|the|of|a|an|to|and|or|in|on|for|by|with|is|are|be|that|which|from|as|at|this|any|our)|,)\s*$")


def sentences(text):
    """Split section text into display sentences. Returns [(sentence, token_start, token_end, in_example)].
    A worked example runs from a paragraph that starts with "Example" until a paragraph that states a rule
    again (a "We will not pay" line, a numbered or bulleted item, a defined term, "In this instance",
    "If you are insured"), unless that paragraph is still doing the example's sums."""
    # a PDF line that stops mid-sentence ("... amount shown on your") runs on into the next line
    paras = []
    for para in text.split("\n"):
        if paras and DANGLING.search(paras[-1]) and not re.match(r"\s*(Example\b|[\u2022\uf0a7\ufffd]|\d+\.\s)", para):
            paras[-1] += " " + para.strip()
        else:
            paras.append(para)
    parts, in_ex = [], False
    for para in paras:
        if re.match(r"\s*Example\b", para):
            in_ex = True
        elif in_ex and RULE_AGAIN.match(para) and not EXAMPLE_SUMS.search(para):
            in_ex = False
        for s in re.split(r"(?<=[.?!:;])\s+(?=[A-Z(\"'0-9])", para):
            s = s.strip()
            if s:
                parts.append((s, in_ex))
    # merge fragments of one or two words into the next sentence
    merged = []
    for s, ex in parts:
        if merged and len(toks(merged[-1][0])) < 3:
            merged[-1] = (merged[-1][0] + " " + s, merged[-1][1] or ex)
        else:
            merged.append((s, ex))
    out, i = [], 0
    for s, ex in merged:
        n = len(toks(s))
        out.append((s, i, i + n, ex))
        i += n
    return out


def read_words(pdf, workdir):
    out = Path(workdir) / (pdf.stem + ".bbox.html")
    subprocess.run([tool("pdftotext"), "-bbox-layout", "-enc", "UTF-8", str(pdf), str(out)], check=True)
    doc = out.read_text(encoding="utf-8")
    pages, words = [], []
    for pno, page in enumerate(re.findall(r"<page (.*?)</page>", doc, re.S), start=1):
        w = float(re.search(r'width="([\d.]+)"', page).group(1))
        h = float(re.search(r'height="([\d.]+)"', page).group(1))
        pages.append({"n": pno, "w": w, "h": h})
        for lno, line in enumerate(re.findall(r"<line .*?</line>", page, re.S)):
            for m in WORD_RE.finditer(line):
                x0, y0, x1, y1 = map(float, m.groups()[:4])
                words.append({"p": pno, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "t": html.unescape(m.group(5)),
                              "line": (pno, lno)})
    return pages, words


def render(pdf, doc_id, outdir, workdir, dpi=110):
    tmp = Path(workdir) / doc_id
    tmp.mkdir(exist_ok=True)
    subprocess.run([tool("pdftoppm"), "-r", str(dpi), "-png", str(pdf), str(tmp / "p")], check=True)
    from PIL import Image
    files = sorted(tmp.glob("p-*.png"), key=lambda p: int(p.stem.split("-")[-1]))
    for f in files:
        n = int(f.stem.split("-")[-1])
        Image.open(f).convert("RGB").save(outdir / f"{doc_id.lower()}-{n}.webp", "WEBP", quality=58, method=6)
    return len(files)


def align(sec_tokens, doc_tokens, cursor, index5):
    """Map each section token to a doc token index (or None). Tries the places where the section's
    5-word runs occur, nearest after the cursor first, and keeps the alignment that matches most words."""
    n = len(sec_tokens)
    starts = []
    for k in range(0, max(1, min(n - 4, 80)), 4):
        for pos in index5.get(tuple(sec_tokens[k:k + 5]), []):
            st = max(0, pos - k)
            if st not in starts:
                starts.append(st)
    starts.sort(key=lambda st: (st < cursor - 400, abs(st - cursor)))
    best, best_hits = [None] * n, 0
    for st in starts[:16]:
        window = doc_tokens[st:st + int(n * 1.6) + 60]
        sm = difflib.SequenceMatcher(None, sec_tokens, [t for t, _ in window], autojunk=False)
        mapped = [None] * n
        for a, b, size in sm.get_matching_blocks():
            for i in range(size):
                mapped[a + i] = window[b + i][1]
        hits = sum(j is not None for j in mapped)
        if hits > best_hits:
            best, best_hits = mapped, hits
        if hits >= 0.95 * n:
            break
    return best


def rects_for(words, idxs):
    """Union of word boxes per line, as [page, x, y, w, h] in thousandths of the page."""
    lines = {}
    for i in idxs:
        w = words[i]
        r = lines.setdefault(w["line"], [w["p"], w["x0"], w["y0"], w["x1"], w["y1"]])
        r[1], r[2], r[3], r[4] = min(r[1], w["x0"]), min(r[2], w["y0"]), max(r[3], w["x1"]), max(r[4], w["y1"])
    return [r for _, r in sorted(lines.items())]


def span(sec_map, words, a, b, pages):
    """Boxes and PDF text for section tokens [a, b). None when under 60% of the words were found."""
    hits = [j for j in sec_map[a:b] if j is not None]
    if b <= a or len(hits) < 0.6 * (b - a):
        return None
    lo, hi = min(hits), max(hits)
    if hi - lo + 1 > 2 * (b - a) + 10:  # matched words are scattered: do not draw a box
        return None
    idxs = sorted(set(hits))  # only words the alignment matched, so a table's other columns stay unboxed
    out = []
    for p, x0, y0, x1, y1 in rects_for(words, idxs):
        pw, ph = pages[p - 1]["w"], pages[p - 1]["h"]
        out.append([p, round(x0 / pw * 1000, 1), round(y0 / ph * 1000, 1),
                    round((x1 - x0) / pw * 1000, 1), round((y1 - y0) / ph * 1000, 1)])
    text = " ".join(words[i]["t"] for i in idxs)
    return {"rects": out, "pdf_text": text}


def doc_maps(raw, pages_dir=None, work=None):
    """Align every PDF section to its page words. Renders page images too when pages_dir is given."""
    index = json.load(open(ROOT / "data" / "index.json", encoding="utf-8"))
    own_work = work is None
    work = work or tempfile.mkdtemp(prefix="gm-pages-")
    docs, maps = {}, {}
    try:
        for doc_id, fname in DOCS.items():
            pdf = raw / fname
            pages, words = read_words(pdf, work)
            if pages_dir:
                render(pdf, doc_id, pages_dir, work)
            doc_tokens = [(t, wi) for wi, w in enumerate(words) for t in toks(w["t"])]
            index5 = {}
            for i in range(len(doc_tokens) - 4):
                index5.setdefault(tuple(t for t, _ in doc_tokens[i:i + 5]), []).append(i)
            docs[doc_id] = {"pages": [{"n": p["n"], "ratio": round(p["h"] / p["w"], 4)} for p in pages]}
            cursor = 0
            for s in index["sections"]:
                if s["doc"] != doc_id:
                    continue
                m = align(toks(s["text"]), doc_tokens, cursor, index5)
                hits = sorted(j for j in m if j is not None)
                if hits:
                    cursor = max(cursor, hits[len(hits) // 2])
                maps[s["id"]] = (m, words, pages)
    finally:
        if own_work:
            shutil.rmtree(work, ignore_errors=True)
    return index, docs, maps


def clean(text):
    return re.sub(r"\s+", " ", re.sub("[\ufffd\u2018\u2019\u201c\u201d]", "'", text)).strip()


def locate(section_text, quote):
    """Token range [a, b) of quote inside the section text, or None when its words are not there in order.
    Words only: bullets, quote marks and line breaks the PDF text carries do not count."""
    body, q = toks(section_text), toks(quote)
    n = len(q)
    if not n:
        return None
    for a in range(len(body) - n + 1):
        if body[a:a + n] == q:
            return a, a + n
    return None


def build(raw, public):
    pages_dir = public / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    (public / "data").mkdir(parents=True, exist_ok=True)
    index, docs, maps = doc_maps(raw, pages_dir)
    out = {"docs": docs, "sections": []}
    for s in index["sections"]:
        sec = {"id": s["id"], "doc": s["doc"], "title": clean(s["title"]), "sentences": []}
        for text, a, b, ex in sentences(s["text"]):
            entry = {"t": clean(text), "a": a, "b": b}
            if ex:
                entry["x"] = 1
            if s["id"] in maps:
                m, words, pages = maps[s["id"]]
                sp = span(m, words, a, b, pages)
                if sp:  # the text shown stays the section text: some PDFs encode quote marks as letters
                    entry["r"] = sp["rects"]
            sec["sentences"].append(entry)
        out["sections"].append(sec)
    json.dump(out, open(public / "data" / "sentences.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    total = sum(len(s["sentences"]) for s in out["sections"] if s["doc"] in DOCS)
    boxed = sum(1 for s in out["sections"] if s["doc"] in DOCS for e in s["sentences"] if "r" in e)
    print(f"sentences in PDFs: {total}, placed on the page: {boxed}")
    return out


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
