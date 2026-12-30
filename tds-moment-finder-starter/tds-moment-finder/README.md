# TDS Moment Finder

A starter project for the TDS video timestamp skill assignment.

## What it does
- `scripts/build_index.py` crawls the public TDS course site and live-session archive.
- It extracts YouTube video IDs and attempts to fetch English captions.
- It also indexes transcript-derived FAQ text found on TDS pages.
- `app.py` exposes a small `/search?q=...` JSON API and `/SKILL.md`.

## Important limitations
YouTube caption access can fail or be rate-limit some IPs. Check `data/index.jsonl` after building.
The public TDS site changes over time. Re-run the index builder before grading and commit updated data.
Render's free web services sleep after inactivity and can take about a minute to wake. This is not a guaranteed 120-second SLA.

## Build locally
Python 3.11+:
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python scripts/build_index.py
python app.py
```
Test:
```bash
curl "http://127.0.0.1:8000/search?q=Google%20Cloud%20deployment"
```

## Deploy
1. Create a GitHub repository and upload all files in this folder.
2. In Render, choose **New > Web Service**, connect that repository.
3. Runtime: Python; Build command: `pip install -r requirements.txt`; Start command: `gunicorn app:app --bind 0.0.0.0:$PORT`.
4. Choose Free and deploy.
5. Your skill URL is `https://YOUR-SERVICE.onrender.com/SKILL.md`.
6. Test the skill URL and API before submitting.

For updates, rebuild `data/index.jsonl` locally and push the updated file to GitHub. Do not rely on an empty index.
