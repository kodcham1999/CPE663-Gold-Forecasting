"""
Download gold news headlines + daily news tone from the GDELT DOC 2.0 API.

Run this on YOUR OWN computer (home or university internet), not on Colab:
Colab shares its IP with many users, so GDELT answers HTTP 429 ("too many requests").

    python download_gdelt_news.py                # 2019-12-01 -> today, saved in ./gdelt_out/
    python download_gdelt_news.py --out mydir    # choose the output folder

    python download_gdelt_news.py --start 2024-07-01   # only validation + test period first (~75 requests)
    python download_gdelt_news.py --chunk-days 14      # half the requests (set NEWS_CHUNK_DAYS = 14 in the notebook)

Several machines on DIFFERENT networks (e.g. each on its own phone hotspot) can share the work:
    machine 1:  python download_gdelt_news.py --part 1 --parts 3 --out part1
    machine 2:  python download_gdelt_news.py --part 2 --parts 3 --out part2
    machine 3:  python download_gdelt_news.py --part 3 --parts 3 --out part3
    then on one machine:  python download_gdelt_news.py --merge part1 part2 part3 --out gdelt_out

Needs only Python 3.8+ (no extra packages). About 40-50 minutes when GDELT is not rate-limiting your network.
Newest weeks are downloaded first, so the 2025-2026 test period is ready early.
If it stops (network, laptop sleep), run the same command again: finished weeks are skipped.

Output (upload BOTH to Google Drive: MyDrive/cpe663/data/, replacing the old files):
    gdelt_headlines.jsonl   one line per week: {"chunk": "YYYY-MM-DD", "articles": [...]}
    gdelt_tone.csv          daily average tone of gold news
"""
import argparse, csv, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta

GDELT = "https://api.gdeltproject.org/api/v2/doc/doc"
QUERY = '("gold price" OR "gold prices" OR "spot gold" OR bullion) sourcelang:english'   # same as the notebook
UA = {"User-Agent": "Mozilla/5.0 (CPE663 student research project)"}
CHUNK_DAYS = 7          # must match NEWS_CHUNK_DAYS in the notebook
PAUSE = 6.0             # GDELT allows one request every 5 seconds


def ts(d):
    return d.strftime("%Y%m%d%H%M%S")


STATE = {"pace": PAUSE, "n429": 0}


def call(params, tries=8):
    """GET the GDELT API. Adaptive pacing: slows down after a 429, speeds back up after successes.
    Returns dict, {} for 'no results', None on failure."""
    url = GDELT + "?" + urllib.parse.urlencode({**params, "format": "json"})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=45) as r:
                txt = r.read().decode("utf-8", errors="replace").strip()
            time.sleep(STATE["pace"])
            STATE["pace"] = max(PAUSE, STATE["pace"] * 0.9)      # recover speed after successes
            return json.loads(txt) if txt.startswith("{") else {}
        except urllib.error.HTTPError as e:
            if e.code == 429:
                STATE["n429"] += 1
                STATE["pace"] = min(STATE["pace"] * 1.5, 30)     # slow down a little, not exponentially
                wait = STATE["pace"] * 2
            else:
                wait = 5
            print(f"    HTTP {e.code} -> waiting {wait:.0f}s (pace now {STATE['pace']:.0f}s/request)")
            time.sleep(wait)
        except Exception as e:
            print(f"    {type(e).__name__} -> waiting 5s")
            time.sleep(5)
    return None


def all_chunks(start, end):
    chunks, d = [], start
    while d < end:                      # a chunk starting on `end` would be empty
        chunks.append(d); d += timedelta(days=CHUNK_DAYS)
    return chunks


def download_headlines(start, end, path, chunks=None):
    done = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            done = {json.loads(l)["chunk"] for l in fh if l.strip()}
    chunks = chunks if chunks is not None else all_chunks(start, end)
    todo = [c for c in chunks if c.isoformat() not in done][::-1]   # newest first: the 2025-2026 test period arrives first
    print(f"Headlines: {len(chunks) - len(todo)}/{len(chunks)} weeks already saved, {len(todo)} to download "
          f"(~{len(todo) * (PAUSE + 1) / 60:.0f} min)")
    t0, total, failed, recent = time.time(), 0, [], []
    with open(path, "a", encoding="utf-8") as fh:
        for k, c0 in enumerate(todo, 1):
            c1 = min(c0 + timedelta(days=CHUNK_DAYS), end)
            js = call({"query": QUERY, "mode": "artlist", "maxrecords": 250, "sort": "hybridrel",
                       "startdatetime": ts(c0), "enddatetime": ts(c1)})
            if js is None:
                failed.append(c0); print(f"  {c0}: FAILED (run the script again later)"); continue
            arts = [{"seendate": a.get("seendate"), "title": a.get("title", ""), "src": "gdelt"}
                    for a in js.get("articles", [])]
            fh.write(json.dumps({"chunk": c0.isoformat(), "articles": arts}, ensure_ascii=False) + "\n"); fh.flush()
            total += len(arts)
            recent.append(time.time()); recent[:] = recent[-20:]
            per = (recent[-1] - recent[0]) / max(len(recent) - 1, 1) if len(recent) > 1 else (time.time() - t0)
            print(f"  [{k}/{len(todo)}] {c0}: {len(arts):3d} headlines   (total {total:,}, "
                  f"~{per * (len(todo) - k) / 60:.0f} min left, 429s so far: {STATE['n429']})")
    return failed


def download_tone(start, end, path):
    if os.path.exists(path):
        print("Daily tone: already saved (delete gdelt_tone.csv to download again)"); return
    days = {}
    q0 = start
    print("Daily tone (90-day blocks) ...")
    while q0 <= end:
        q1 = min(q0 + timedelta(days=90), end)
        js = call({"query": QUERY, "mode": "timelinetone", "startdatetime": ts(q0), "enddatetime": ts(q1)})
        for series in (js or {}).get("timeline", []):
            for p in series.get("data", []):
                d = datetime.strptime(p["date"], "%Y%m%dT%H%M%SZ").date().isoformat()
                days.setdefault(d, []).append(float(p["value"]))
        print(f"  {q0} -> {q1}: {'ok' if js is not None else 'FAILED'}")
        q0 = q1 + timedelta(days=1)
    if not days:
        print("  no tone data (the notebook will use 0 for gdelt_tone)"); return
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["date", "tone"])
        for d in sorted(days):
            w.writerow([d, round(sum(days[d]) / len(days[d]), 4)])
    print(f"  saved {len(days)} days of tone")


def merge(folders, out):
    """Combine the outputs of several machines: one line per week, keeping the version with most headlines."""
    best, tone = {}, None
    for f in folders:
        p = os.path.join(f, "gdelt_headlines.jsonl")
        if os.path.exists(p):
            with open(p, encoding="utf-8") as fh:
                for l in fh:
                    if l.strip():
                        r = json.loads(l)
                        if r["chunk"] not in best or len(r["articles"]) > len(best[r["chunk"]]["articles"]):
                            best[r["chunk"]] = r
        t = os.path.join(f, "gdelt_tone.csv")
        if tone is None and os.path.exists(t):
            tone = t
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "gdelt_headlines.jsonl"), "w", encoding="utf-8") as fh:
        for k in sorted(best):
            fh.write(json.dumps(best[k], ensure_ascii=False) + "\n")
    if tone:
        with open(tone, encoding="utf-8") as a, open(os.path.join(out, "gdelt_tone.csv"), "w", encoding="utf-8") as b:
            b.write(a.read())
    n = sum(len(r["articles"]) for r in best.values())
    print(f"Merged {len(best)} weeks, {n:,} headlines, tone: {'yes' if tone else 'missing'} -> '{out}'")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="gdelt_out")
    ap.add_argument("--start", default="2019-12-01")    # = NEWS_START in the notebook
    ap.add_argument("--end", default=date.today().isoformat())
    ap.add_argument("--chunk-days", type=int, default=CHUNK_DAYS,
                    help="days per request; must equal NEWS_CHUNK_DAYS in the notebook (7 or 14)")
    ap.add_argument("--part", type=int, default=1, help="this machine's part (1..parts)")
    ap.add_argument("--parts", type=int, default=1, help="number of machines sharing the download")
    ap.add_argument("--merge", nargs="+", metavar="FOLDER", help="merge output folders from several machines into --out")
    a = ap.parse_args()
    CHUNK_DAYS = a.chunk_days
    if a.merge:
        merge(a.merge, a.out); sys.exit(0)
    os.makedirs(a.out, exist_ok=True)
    start, end = date.fromisoformat(a.start), date.fromisoformat(a.end)
    chunks = all_chunks(start, end)
    if a.parts > 1:                                  # split the weeks into equal, contiguous parts
        size = -(-len(chunks) // a.parts)
        chunks = chunks[(a.part - 1) * size: a.part * size]
        print(f"Part {a.part}/{a.parts}: weeks {chunks[0]} .. {chunks[-1]} ({len(chunks)} requests)")
    failed = download_headlines(start, end, os.path.join(a.out, "gdelt_headlines.jsonl"), chunks)
    if a.part == 1:                                  # only one machine downloads the daily tone
        download_tone(start, end, os.path.join(a.out, "gdelt_tone.csv"))
    print("\nDone." if not failed else f"\nDone, but {len(failed)} weeks failed: run the script again to fill them.")
    if a.parts > 1:
        print(f"Copy the folder '{a.out}' to one machine, then run:  python download_gdelt_news.py --merge <all part folders> --out gdelt_out")
    else:
        print(f"Upload the two files in '{a.out}' to Google Drive: MyDrive/cpe663/data/")
    sys.exit(1 if failed else 0)
