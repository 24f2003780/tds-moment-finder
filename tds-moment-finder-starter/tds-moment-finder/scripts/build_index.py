import os, re, json, time, hashlib
from urllib.parse import urljoin, urlparse, parse_qs
import requests
from bs4 import BeautifulSoup
from youtube_transcript_api import YouTubeTranscriptApi

BASES = [
    "https://tds.s-anand.net/",
    "https://tds.s-anand.net/live-sessions/",
    "https://tds.s-anand.net/2025-09/live-sessions/",
    "https://tds.s-anand.net/2025-01/live-sessions/",
    "https://tds.s-anand.net/2024-09/live-sessions/",
]
OUT = "data/index.jsonl"
HEADERS = {"User-Agent":"Mozilla/5.0 (compatible; TDSMomentFinder/1.0)"}
session = requests.Session()
session.headers.update(HEADERS)

def get(url):
    try:
        r = session.get(url, timeout=20)
        if r.ok and "text" in r.headers.get("content-type",""): return r.text
    except Exception as e: print("FETCH ERROR", url, str(e)[:120])
    return ""

def video_id(href):
    try:
        u = urlparse(href)
        if "youtu.be" in u.netloc: return u.path.strip("/").split("/")[0]
        if "youtube.com" in u.netloc or "youtube-nocookie.com" in u.netloc:
            if u.path == "/watch": return parse_qs(u.query).get("v", [None])[0]
            m = re.search(r"/(?:embed|shorts)/([A-Za-z0-9_-]{6,})", u.path)
            if m: return m.group(1)
    except: pass
    return None

def urls_from_sitemap():
    found = set()
    for base in BASES:
        for sm in [urljoin(base, "sitemap.xml"), urljoin(base, "sitemap_index.xml")]:
            xml = get(sm)
            for loc in re.findall(r"<loc>(.*?)</loc>", xml):
                found.add(loc.strip())
    # Always include known archive pages even if sitemap is absent.
    found.update(BASES)
    return sorted(found)

def extract_pages():
    pages, seen = [], set()
    queue = urls_from_sitemap()
    for url in queue[:2500]:
        if url in seen: continue
        seen.add(url)
        html = get(url)
        if not html: continue
        soup = BeautifulSoup(html, "html.parser")
        title = soup.title.get_text(" ", strip=True) if soup.title else url
        text = soup.get_text(" ", strip=True)
        vids = set()
        for a in soup.find_all(["a","iframe"]):
            href = a.get("href") or a.get("src") or ""
            v = video_id(href)
            if v: vids.add(v)
        pages.append((url,title,text,vids))
        # Discover internal TDS pages linked from course/archive pages.
        for a in soup.find_all("a", href=True):
            target = urljoin(url, a["href"]).split("#")[0]
            if urlparse(target).netloc == "tds.s-anand.net" and target not in seen and len(queue) < 4000:
                queue.append(target)
    return pages

def transcript_rows(vid, title):
    try:
        api = YouTubeTranscriptApi()
        transcript = api.fetch(vid, languages=["en"])
        items = transcript.to_raw_data()
        # Merge nearby caption lines into ~25-second searchable windows.
        rows, bucket, start = [], [], None
        for item in items:
            st = float(item.get("start",0))
            if start is None: start = st
            if st - start > 25 and bucket:
                rows.append({"video_id":vid,"title":title,"start":int(start),"text":" ".join(bucket),"source":"youtube-caption"})
                bucket, start = [], st
            bucket.append(item.get("text",""))
        if bucket: rows.append({"video_id":vid,"title":title,"start":int(start or 0),"text":" ".join(bucket),"source":"youtube-caption"})
        return rows
    except Exception as e:
        print("CAPTION UNAVAILABLE", vid, str(e)[:100])
        return []

def main():
    os.makedirs("data", exist_ok=True)
    pages = extract_pages()
    records, videos = [], {}
    for url,title,text,vids in pages:
        # Keep transcript-derived FAQ text searchable too. Associate it with a video on that page if possible.
        for vid in vids: videos.setdefault(vid, title)
        if vids and len(text) > 80:
            for vid in vids:
                records.append({"video_id":vid,"title":title,"start":0,"text":text[:5000],"source":"TDS-page-FAQ","page":url})
    print("Pages:",len(pages),"videos:",len(videos))
    for i,(vid,title) in enumerate(videos.items(),1):
        print(f"[{i}/{len(videos)}] captions {vid} {title[:70]}")
        records.extend(transcript_rows(vid,title))
        time.sleep(0.15)
    # Deduplicate and save compact JSONL.
    seen, final = set(), []
    for r in records:
        sig = hashlib.sha1((r.get("video_id","")+"|"+str(r.get("start",0))+"|"+r.get("text","")).encode()).hexdigest()
        if sig not in seen:
            seen.add(sig); final.append(r)
    with open(OUT,"w",encoding="utf-8") as f:
        for r in final: f.write(json.dumps(r,ensure_ascii=False)+"\n")
    print("Saved",len(final),"passages to",OUT,"bytes",os.path.getsize(OUT))
    if not final: print("WARNING: No data indexed. Check caption access and crawl output before deployment.")

if __name__ == "__main__": main()
