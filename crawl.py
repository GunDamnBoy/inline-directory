#!/usr/bin/env python3
"""inline 訂位餐廳名錄：抓 dining.inline.app 公開分類頁的 JSON-LD。"""
import argparse, csv, json, re, sys, time, urllib.request, urllib.error
from datetime import date
from pathlib import Path

SITEMAP = "https://dining.inline.app/sitemap.xml"
UA = "Mozilla/5.0 (compatible; inline-directory/0.1; personal weekly crawl)"
DATA = Path(__file__).parent / "data"

def get(url, tries=2):
    err = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                return e.code, ""
            err = e.code
        except Exception as e:
            err = str(e)
        time.sleep(5)
    return err, ""

def page_urls(xml):
    locs = re.findall(r"<loc>([^<]+)</loc>", xml)
    return [u for u in locs if "/zh-tw/" in u and ("/region/" in u or "/discover/" in u)]

def tags_of(url):
    p = url.split("/zh-tw/", 1)[1].strip("/").split("/")
    t = {}
    if p[0] == "region" and len(p) >= 3:
        t["city"] = p[2]
        rest = p[3:]
        if rest[:1] == ["d"] and len(rest) >= 2:
            t["district"] = rest[1]
            rest = rest[2:]
        if rest:
            t["category"] = rest[0]
    elif p[0] == "discover" and len(p) >= 2:
        if len(p) >= 3:
            t[{"awards-winning": "award", "marketing": "topic"}.get(p[1], "category")] = p[2]
        else:
            t["topic"] = p[1]
    return t

def restaurants_in(html):
    out = []
    for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        try:
            d = json.loads(block)
        except json.JSONDecodeError:
            continue
        if not isinstance(d, dict):
            continue
        for el in d.get("itemListElement", []):
            it = el.get("item", {})
            if it.get("@type") == "Restaurant" and "inline.app/booking/" in it.get("url", ""):
                out.append(it)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只抓前 N 頁（0＝全部）")
    ap.add_argument("--delay", type=float, default=2.0)
    a = ap.parse_args()
    DATA.mkdir(exist_ok=True)
    today = date.today().isoformat()
    db_path = DATA / "restaurants.json"
    db = json.loads(db_path.read_text("utf-8")) if db_path.exists() else {}

    code, xml = get(SITEMAP)
    if code != 200:
        sys.exit(f"sitemap 失敗：{code}")
    urls = page_urls(xml)
    if a.limit:
        urls = urls[:a.limit]
    print(f"要抓 {len(urls)} 頁")

    seen, fails, blocked = set(), [], False
    for i, u in enumerate(urls, 1):
        code, html = get(u)
        if code in (403, 429):
            print(f"被擋（{code}），停止：{u}")
            blocked = True
            break
        if code != 200:
            fails.append((u, code))
        else:
            for it in restaurants_in(html):
                key = it["url"].rstrip("/").split("/")[-1]
                r = db.setdefault(key, {"name": "", "url": "", "address": "", "first_seen": today, "tags": {}})
                if key not in seen:
                    r["tags"] = {}
                r["name"] = it.get("name", r["name"])
                r["url"] = it["url"]
                r["address"] = (it.get("address") or {}).get("streetAddress", r["address"])
                r["last_seen"] = today
                for k, v in tags_of(u).items():
                    if v not in r["tags"].setdefault(k, []):
                        r["tags"][k].append(v)
                seen.add(key)
        if i % 50 == 0 or i == len(urls):
            print(f"{i}/{len(urls)} 頁，累計 {len(seen)} 家")
        time.sleep(a.delay)

    db_path.write_text(json.dumps(db, ensure_ascii=False, indent=1), "utf-8")
    with open(DATA / "restaurants.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["店名", "縣市", "行政區", "類別", "獎項", "主題", "地址", "訂位連結", "首次出現", "最後出現"])
        for r in sorted(db.values(), key=lambda r: (",".join(r["tags"].get("city", [])), r["name"])):
            t = r["tags"]
            j = lambda k: ",".join(t.get(k, []))
            w.writerow([r["name"], j("city"), j("district"), j("category"), j("award"), j("topic"),
                        r["address"], r["url"], r["first_seen"], r.get("last_seen", "")])
    print(f"完成：本輪 {len(seen)} 家，資料庫共 {len(db)} 家，失敗 {len(fails)} 頁，被擋={blocked}")
    for u, c in fails[:10]:
        print("  失敗", c, u)

if __name__ == "__main__":
    main()
