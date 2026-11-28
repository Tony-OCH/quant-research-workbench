"""Minimal dependency-free PDF page/text probe (item 8)."""
from __future__ import annotations
import re
import zlib
from pathlib import Path
import json

p = Path(__file__).resolve().parents[1] / "output" / "research_report_p3.pdf"
data = p.read_bytes()

objs = {}
for m in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, re.S):
    objs[int(m.group(1))] = m.group(2)

pages_obj = [n for n, b in objs.items() if re.search(rb"/Type\s*/Pages", b)]
kids = []
for n in pages_obj:
    k = re.search(rb"/Kids\s*\[(.*?)\]", objs[n], re.S)
    if k:
        kids = [int(x) for x in re.findall(rb"(\d+)\s+0\s+R", k.group(1))]
print("pages tree nodes:", pages_obj, "kids:", kids)

page_objs = [n for n, b in objs.items() if re.search(rb"/Type\s*/Page[^s]", b)]
print("page objects:", len(page_objs), "kids order matched:", kids == page_objs)


def decode_stream(body: bytes) -> bytes:
    m = re.search(rb"stream\r?\n", body)
    if not m:
        return b""
    start = m.end()
    end = body.find(b"endstream", start)
    raw = body[start:end]
    try:
        return zlib.decompress(raw)
    except Exception:
        return b""


def text_of_page(page_num: int) -> bytes:
    body = objs[page_num]
    refs = re.findall(rb"/Contents\s*(\[[^\]]*\]|\d+\s+0\s+R)", body, re.S)
    blob = b""
    for ref in refs:
        for num in re.findall(rb"(\d+)\s+0\s+R", ref):
            blob += decode_stream(objs[int(num)])
    return blob


# matplotlib PDF text: digits/ASCII normally literal inside `(...) Tj` / `[...] TJ`
out = {}
for i, pnum in enumerate(kids, start=1):
    blob = text_of_page(pnum)
    # pull all parenthesised literal strings
    lits = b" ".join(re.findall(rb"\((.*?)\)", blob, re.S))
    ascii_text = re.sub(rb"[^\x20-\x7e]", b" ", lits).decode("ascii", "ignore")
    out[i] = {"stream_bytes": len(blob), "ascii_text": ascii_text}

p1 = out[1]["ascii_text"]
print("\n--- page 1 ascii text ---")
print(re.sub(r"\s+", " ", p1)[:1500])
for needle in ["0.0839", "0.0747", "4.03", "2.28"]:
    hits = [i for i in out if needle in out[i]["ascii_text"]]
    print(f"'{needle}' appears on pages: {hits}")
print("\npages with any text:", [i for i in out if len(out[i]["ascii_text"].strip()) > 20])
summary = {str(k): {"stream_bytes": v["stream_bytes"],
                    "has_0839": "0.0839" in v["ascii_text"],
                    "has_0747": "0.0747" in v["ascii_text"],
                    "chars": len(v["ascii_text"])} for k, v in out.items()}
(Path(__file__).resolve().parent / "pdf_probe.json").write_text(json.dumps(summary, indent=1))
