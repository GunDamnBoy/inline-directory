#!/bin/bash
# 每週更新：抓 inline 名錄 → 比對 Google 代碼與座標 → 產生網頁 → 推上 GitHub Pages
set -euo pipefail
cd "$(dirname "$0")"
PY="${PY:-python3}"
mkdir -p logs
exec >> "logs/weekly-$(date +%F).log" 2>&1
echo "== $(date '+%F %T') 開始"

"$PY" -u crawl.py | tee logs/crawl-last.txt
if grep -q "被擋=True" logs/crawl-last.txt; then
  echo "被 inline 擋下，這週不發布"; exit 1
fi
"$PY" -u match.py
"$PY" build.py

git add docs/index.html
if git diff --cached --quiet; then
  echo "網頁沒有變更，不推送"
else
  git commit -q -m "每週更新 $(date +%F)"
  git push -q origin main
  echo "已推上 GitHub"
fi
echo "== $(date '+%F %T') 完成"
