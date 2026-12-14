#!/usr/bin/env bash
# Лр2: повний конвеєр  НБУ API → JSON → CSV → S3 → графік → S3
# Використання (на EC2-інстансі, у каталозі з кодом):
#   export LAB_BUCKET=<ім'я бакета>; bash run_pipeline.sh [рік]
set -euo pipefail
YEAR="${1:-2022}"
: "${LAB_BUCKET:?Задайте змінну LAB_BUCKET (назва бакета S3)}"
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"

echo "== 1. JSON з API НБУ ($YEAR) =="
"$PY" nbu_fetch.py --year "$YEAR" --currencies USD EUR --out-dir data/raw

echo "== 2. JSON → CSV =="
"$PY" json_to_csv.py data/raw/nbu_*_"$YEAR".json --out "data/nbu_rates_$YEAR"

echo "== 3. CSV (і сирі JSON) → S3 =="
"$PY" s3_upload.py "data/nbu_rates_${YEAR}_long.csv" "data/nbu_rates_${YEAR}_wide.csv" --prefix lab2/csv
"$PY" s3_upload.py data/raw/nbu_*_"$YEAR".json --prefix lab2/raw

echo "== 4–6. Читання з S3, графік, PNG → S3 =="
"$PY" plot_rates.py --year "$YEAR" --key "lab2/csv/nbu_rates_${YEAR}_wide.csv" \
  --out "data/plots/uah_usd_eur_${YEAR}.png"

echo "== Вміст бакета =="
aws s3 ls "s3://$LAB_BUCKET/lab2/" --recursive --human-readable || true
