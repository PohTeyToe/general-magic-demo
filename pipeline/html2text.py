"""Turn a saved HTML page into plain text lines (drops scripts, styles, nav chrome)."""
import sys, re
from html.parser import HTMLParser

class P(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head"}
    BLOCK = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "section", "article", "td", "th", "dt", "dd", "blockquote"}
    def __init__(self):
        super().__init__(); self.out = []; self.skip = 0
    def handle_starttag(self, t, a):
        if t in self.SKIP: self.skip += 1
        if t in self.BLOCK: self.out.append("\n")
        if t in ("h1","h2","h3","h4"): self.out.append("## ")
    def handle_endtag(self, t):
        if t in self.SKIP and self.skip: self.skip -= 1
        if t in self.BLOCK: self.out.append("\n")
    def handle_data(self, d):
        if not self.skip: self.out.append(d)

p = P(); p.feed(open(sys.argv[1], encoding="utf-8", errors="replace").read())
txt = "".join(p.out)
lines = [re.sub(r"[ \t\u00a0]+", " ", l).strip() for l in txt.splitlines()]
out, prev = [], None
for l in lines:
    if l and l != prev: out.append(l)
    prev = l
sys.stdout.reconfigure(encoding="utf-8")
print("\n".join(out))
