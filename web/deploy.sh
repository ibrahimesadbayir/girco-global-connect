#!/usr/bin/env bash
# CRM sayfasını yeniden üretir ve Vercel'e (halaskar-crm) yayınlar. Soru sormaz.
set -euo pipefail
cd "$(dirname "$0")/.."
.venv/bin/python -m web.build
DIR="${TMPDIR:-/tmp}/halaskar-crm-deploy"
mkdir -p "$DIR/.vercel"
# Bütün statik dosyalar (index.html, data.json, chart.umd.min.js, fonts/)
cp -R web/public/. "$DIR/"
# Proje bağlantısı repoda saklanır (web/vercel-project.json) → her seferinde aynı projeye gider
cp web/vercel-project.json "$DIR/.vercel/project.json"
cd "$DIR" && npx -y vercel@latest deploy --prod --yes >/dev/null
echo "yayında: https://halaskar-crm.vercel.app"
