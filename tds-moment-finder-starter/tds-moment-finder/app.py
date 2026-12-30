import json, os, re
from flask import Flask, request, jsonify, Response

app = Flask(__name__)
DATA = os.path.join(os.path.dirname(__file__), "data", "index.jsonl")
SKILL = os.path.join(os.path.dirname(__file__), "SKILL.md")

def load_rows():
    rows = []
    if os.path.exists(DATA):
        with open(DATA, encoding="utf-8") as f:
            for line in f:
                try: rows.append(json.loads(line))
                except Exception: pass
    return rows

def terms(s):
    return [x for x in re.findall(r"[a-z0-9]+", s.lower()) if len(x) > 2]

@app.get("/health")
def health():
    return jsonify({"ok": True, "indexed_passages": len(load_rows())})

@app.get("/SKILL.md")
def skill():
    if not os.path.exists(SKILL): return "SKILL.md missing", 404
    return Response(open(SKILL, encoding="utf-8").read(), mimetype="text/markdown")

@app.get("/search")
def search():
    q = request.args.get("q", "").strip()
    if not q: return jsonify({"error":"Pass ?q=your question"}), 400
    qt = set(terms(q))
    rows = load_rows()
    ranked = []
    for r in rows:
        text = (r.get("text") or "")
        rt = set(terms(text))
        if not rt: continue
        overlap = len(qt & rt)
        # Reward exact multiword phrase and coverage; downweight generic short passages.
        score = overlap / max(1, len(qt)) + 0.15 * overlap / max(1, len(rt)**0.5)
        if q.lower() in text.lower(): score += 0.8
        if score > 0:
            ranked.append((score, r))
    ranked.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], set()
    for score, r in ranked:
        vid = r.get("video_id")
        if not vid: continue
        key = (vid, int(r.get("start", 0)))
        if key in seen: continue
        seen.add(key)
        out.append({
            "video_title": r.get("title","TDS video"),
            "video_id": vid,
            "start": int(r.get("start",0)),
            "url": f"https://www.youtube.com/watch?v={vid}&t={int(r.get('start',0))}s",
            "score": round(score, 4),
            "text": r.get("text","")[:1200],
            "source": r.get("source","transcript")
        })
        if len(out) >= 10: break
    return jsonify({"question": q, "count": len(out), "results": out})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
