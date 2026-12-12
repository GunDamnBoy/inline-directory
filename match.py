#!/usr/bin/env python3
"""把名錄店家比對到 Google place_id 並取座標。代碼永久保存；座標最多保留 30 天。"""
import argparse, collections, json, re, time, urllib.request, urllib.error
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
KEY = (Path.home() / ".config/inline-directory/places_server_key").read_text().strip()
API = "https://places.googleapis.com/v1"
CITIES = ["臺北市","新北市","桃園市","臺中市","臺南市","高雄市","基隆市","新竹市","新竹縣","苗栗縣","彰化縣",
          "南投縣","雲林縣","嘉義市","嘉義縣","屏東縣","宜蘭縣","花蓮縣","臺東縣","澎湖縣","金門縣","連江縣"]

def call(method, url, fieldmask, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": KEY, "X-Goog-FieldMask": fieldmask})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return 200, json.load(r)
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}

def search_id(q):
    code, d = call("POST", f"{API}/places:searchText", "places.id",
                   {"textQuery": q, "languageCode": "zh-TW", "regionCode": "TW"})
    if code != 200:
        return code, None
    p = d.get("places") or []
    return 200, (p[0]["id"] if p else None)

def details(pid):
    return call("GET", f"{API}/places/{pid}?languageCode=zh-TW", "formattedAddress,location")

def parts(addr):
    a = addr.replace("台", "臺").replace("巿", "市")
    for c in CITIES:
        i = a.find(c)
        if i >= 0:
            rest = a[i + len(c):]
            m = re.match(r"\s*(\S{1,3}?[區鄉鎮市])", rest)
            d = m.group(1) if m else ""
            r = re.search(r"([^\s\d區鄉鎮市里]{1,6}?[路街道])", rest[m.end():] if m else rest)
            return c, d, (r.group(1) if r else "")
    return "", "", ""

def verdict(a1, a2):
    c1, d1, r1 = parts(a1)
    c2, d2, _ = parts(a2)
    if not c1 or not c2:
        return "check"
    if c1 != c2:
        return "bad"
    if d1 and d2 and d1 != d2:
        return "check"
    if r1 and r1 not in a2.replace("台", "臺"):
        return "check"
    return "ok"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只處理前 N 家（0＝全部）")
    ap.add_argument("--max-details", type=int, default=3000, help="本輪最多查幾次座標")
    a = ap.parse_args()
    db = json.loads((ROOT / "data/restaurants.json").read_text("utf-8"))
    pp = ROOT / "data/places.json"
    places = json.loads(pp.read_text("utf-8")) if pp.exists() else {}
    today = date.today().isoformat()
    stale = (date.today() - timedelta(days=25)).isoformat()
    todo = [k for k in db if places.get(k, {}).get("checked", "") < stale]
    if a.limit:
        todo = todo[:a.limit]
    print(f"本輪要處理 {len(todo)} 家")
    stats, flagged, n_det = collections.Counter(), [], 0
    try:
        for i, k in enumerate(todo, 1):
            r = db[k]
            pid = places.get(k, {}).get("place_id")
            if not pid:
                code, pid = search_id(f'{r["name"]} {r["address"]}')
                if code in (401, 403, 429):
                    print("Google 拒絕或超量，停止：", code)
                    break
                if not pid:
                    places[k] = {"status": "none", "checked": today}
                    stats["none"] += 1
                    continue
            if n_det >= a.max_details:
                print("已達本輪座標查詢上限，停止")
                break
            code, d = details(pid)
            n_det += 1
            if code == 404:
                places[k] = {"status": "none", "checked": today}
                stats["gone"] += 1
                continue
            if code != 200:
                stats["err"] += 1
                print("座標查詢失敗", code, r["name"])
                if code in (401, 403, 429):
                    break
                continue
            g_addr = d.get("formattedAddress", "")
            v = verdict(r["address"], g_addr)
            loc = d.get("location", {})
            places[k] = {"place_id": pid, "status": v, "lat": loc.get("latitude"),
                         "lng": loc.get("longitude"), "checked": today}
            stats[v] += 1
            if v != "ok" and len(flagged) < 8:
                flagged.append((v, r["name"], r["address"], g_addr))
            if i % 100 == 0:
                print(f"{i}/{len(todo)}", dict(stats))
            time.sleep(0.2)
    finally:
        limit30 = (date.today() - timedelta(days=30)).isoformat()
        for p in places.values():
            if p.get("checked", "") < limit30:
                p.pop("lat", None)
                p.pop("lng", None)
        pp.write_text(json.dumps(places, ensure_ascii=False, indent=1), "utf-8")
    print(f"完成：{dict(stats)}，座標查詢 {n_det} 次")
    for v, n, a1, a2 in flagged:
        print(f"  [{v}] {n}\n      inline：{a1}\n      Google：{a2}")

if __name__ == "__main__":
    main()
