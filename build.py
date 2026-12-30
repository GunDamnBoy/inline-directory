#!/usr/bin/env python3
"""把 data/restaurants.json＋data/places.json 轉成可搜尋的單頁網站 site/index.html。"""
import json, re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
CITIES = ["臺北市","新北市","桃園市","臺中市","臺南市","高雄市","基隆市","新竹市","新竹縣","苗栗縣","彰化縣",
          "南投縣","雲林縣","嘉義市","嘉義縣","屏東縣","宜蘭縣","花蓮縣","臺東縣","澎湖縣","金門縣","連江縣"]
EN = [("New Taipei","新北市"),("Taipei","臺北市"),("Taoyuan","桃園市"),("Taichung","臺中市"),("Tainan","臺南市"),
      ("Kaohsiung","高雄市"),("Keelung","基隆市"),("Hsinchu City","新竹市"),("Hsinchu County","新竹縣"),
      ("Miaoli","苗栗縣"),("Changhua","彰化縣"),("Nantou","南投縣"),("Yunlin","雲林縣"),("Chiayi City","嘉義市"),
      ("Chiayi County","嘉義縣"),("Pingtung","屏東縣"),("Yilan","宜蘭縣"),("Hualien","花蓮縣"),("Taitung","臺東縣"),
      ("Penghu","澎湖縣"),("Kinmen","金門縣"),("Lienchiang","連江縣")]
SLUG = {"taipei":"臺北市","new-taipei":"新北市","taoyuan":"桃園市","taichung":"臺中市","tainan":"臺南市",
        "kaohsiung":"高雄市","keelung":"基隆市","hsinchu-city":"新竹市","hsinchu-county":"新竹縣",
        "miaoli-county":"苗栗縣","changhua-county":"彰化縣","nantou-county":"南投縣","yunlin-county":"雲林縣",
        "chiayi-city":"嘉義市","chiayi-county":"嘉義縣","pingtung-county":"屏東縣","yilan-county":"宜蘭縣",
        "hualien-county":"花蓮縣","taitung-county":"臺東縣","penghu-county":"澎湖縣","kinmen-county":"金門縣",
        "lienchiang-county":"連江縣"}
CAT = {"hot-pot":"火鍋","hotPot":"火鍋","yakiniku":"燒肉","buffet":"吃到飽","omakase":"無菜單","fineDining":"精緻餐飲",
       "fine-dining":"精緻餐飲","izakaya":"居酒屋","steakhouse":"牛排","vegetarianRestaurant":"蔬食","vegetarian":"蔬食",
       "japanese":"日式","chinese":"中式","american":"美式","cafe":"咖啡廳","ramen":"拉麵","date-night":"約會",
       "bar":"酒吧","korean":"韓式","italian":"義式","thai":"泰式","brunch":"早午餐","dessert":"甜點","seafood":"海鮮",
       "all-you-can-eat":"吃到飽","barbecue":"燒烤","bistro":"餐酒館","business-lunch":"商務午餐",
       "family-with-kids":"親子","fathers-day":"父親節","mothers-day":"母親節","pet-friendly":"寵物友善",
       "pet-friendly-cafe":"寵物友善","solo-yakiniku":"一人燒肉","taiwanese-stir-fry":"台式熱炒","teppanyaki":"鐵板燒",
       "trendy-cafe":"特色咖啡廳","valentines-day":"情人節","vegan-buffet":"蔬食吃到飽","vegetarian-restaurant":"蔬食"}
AWARD = {"michelin":"米其林星級","bib-gourmand":"必比登","asia-50-best":"亞洲50最佳餐廳",
         "asia-50-best-bar":"亞洲50最佳酒吧","tatler-taiwan":"Tatler 台灣","50-top-pizza-asia-pacific":"50 Top Pizza 亞太"}

def city_district(addr, tag_cities):
    a = addr.replace("台", "臺").replace("巿", "市")
    for c in CITIES:
        i = a.find(c)
        if i >= 0:
            m = re.match(r"\s*(\S{1,3}?[區鄉鎮市])", a[i + len(c):])
            return c, (m.group(1) if m else "")
    for en, c in EN:
        if en in addr:
            return c, ""
    if tag_cities:
        return SLUG.get(tag_cities[0], ""), ""
    return "", ""

db = json.loads((ROOT / "data" / "restaurants.json").read_text("utf-8"))
pp = ROOT / "data" / "places.json"
places = json.loads(pp.read_text("utf-8")) if pp.exists() else {}
fresh = (date.today() - timedelta(days=30)).isoformat()
maps_key = (Path.home() / ".config/inline-directory/browser_key").read_text().strip()

latest = max((r.get("last_seen", "") for r in db.values()), default="")
keep_from = (date.fromisoformat(latest) - timedelta(days=56)).isoformat() if latest else ""
rows, unknown, unmapped, dropped = [], [], set(), 0
for key, r in db.items():
    if r.get("last_seen", "") < keep_from:
        dropped += 1  # 連續 8 週沒出現在 inline 公開頁面，視為下架（分類頁每週輪替，短期沒出現不代表下架）
        continue
    t = r["tags"]
    city, dist = city_district(r["address"], t.get("city", []))
    if not city:
        unknown.append(r["name"])
        continue
    cats = []
    for s in t.get("category", []):
        if s not in CAT:
            unmapped.add(s)
        if CAT.get(s, s) not in cats:
            cats.append(CAT.get(s, s))
    awards = [AWARD.get(s, s) for s in t.get("award", [])]
    p = places.get(key, {})
    ok = p.get("status") in ("ok", "check")
    has_loc = ok and p.get("lat") is not None and p.get("checked", "") >= fresh
    rows.append({"name": r["name"], "city": city, "dist": dist, "addr": r["address"], "url": r["url"],
                 "cats": cats, "awards": awards, "pid": p.get("place_id") if ok else None,
                 "lat": round(p["lat"], 6) if has_loc else None,
                 "lng": round(p["lng"], 6) if has_loc else None})
rows.sort(key=lambda x: (x["city"], x["name"]))
updated = max((r.get("last_seen", "") for r in db.values()), default="")

page = (ROOT / "template.html").read_text("utf-8")
page = page.replace("__MAPS_KEY__", maps_key).replace("__UPDATED__", updated).replace("__TOTAL__", f"{len(rows):,}")
page = page.replace("__DATA__", json.dumps(rows, ensure_ascii=False).replace("</", "<\\/"))
for out in ("docs", "site"):  # docs 給 GitHub Pages，site 給本機預覽
    (ROOT / out).mkdir(exist_ok=True)
    (ROOT / out / "index.html").write_text(page, "utf-8")
for f in ("stage.css", "skin.css", "stage.js", "scene.js", "fallback.jpg", "icon-180.png"):  # 首屏造型與圖示放在 docs，複製一份給本機預覽
    if (ROOT / "docs" / f).exists():
        (ROOT / "site" / f).write_bytes((ROOT / "docs" / f).read_bytes())
print(f"輸出 {len(rows)} 家；排除非台灣 {len(unknown)} 家；下架 {dropped} 家")
print(f"有 Google 代碼 {sum(1 for x in rows if x['pid'])} 家；有座標 {sum(1 for x in rows if x['lat'] is not None)} 家")
print(f"未翻譯的類別代碼 {len(unmapped)} 個：{' '.join(sorted(unmapped))}")
