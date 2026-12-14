#!/usr/bin/env python3
"""Лр2, п. 2 — конвертація JSON-відповідей НБУ у CSV.

Створює два файли:
  * <out>_long.csv — «довгий» формат: date, cc, r030, txt, enname, units, rate
    (зручний для DynamoDB у Лр3: ключ cc + date);
  * <out>_wide.csv — «широкий» формат: date, USD, EUR, … (зручний для графіка).

Приклад:
    python3 json_to_csv.py data/raw/nbu_*_2022.json --out data/nbu_rates_2022
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

LONG_FIELDS = ["date", "cc", "r030", "txt", "enname", "units", "rate"]


def normalize(rec: dict) -> dict:
    """Приводить запис API до єдиного вигляду; курс — за 1 одиницю валюти."""
    raw_date = rec["exchangedate"]  # формат API: ДД.ММ.РРРР
    iso_date = datetime.strptime(raw_date, "%d.%m.%Y").date().isoformat()
    units = int(rec.get("units") or 1)
    rate = rec.get("rate_per_unit")
    if rate is None:
        rate = float(rec["rate"]) / units
    return {
        "date": iso_date,
        "cc": rec["cc"],
        "r030": rec.get("r030", ""),
        "txt": rec.get("txt", ""),
        "enname": rec.get("enname", ""),
        "units": units,
        "rate": float(rate),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="JSON (НБУ) → CSV")
    parser.add_argument("inputs", nargs="+", help="JSON-файли, отримані nbu_fetch.py")
    parser.add_argument("--out", default="data/nbu_rates_2022", help="префікс шляху вихідних CSV")
    args = parser.parse_args()

    rows: dict[tuple[str, str], dict] = {}
    for name in args.inputs:
        path = Path(name)
        try:
            records = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Пропущено {path}: {exc}", file=sys.stderr)
            continue
        for rec in records:
            try:
                row = normalize(rec)
            except (KeyError, ValueError) as exc:
                print(f"Пропущено некоректний запис у {path}: {exc}", file=sys.stderr)
                continue
            rows[(row["date"], row["cc"])] = row  # усунення дублікатів

    if not rows:
        print("Немає даних для запису", file=sys.stderr)
        return 1

    ordered = sorted(rows.values(), key=lambda r: (r["date"], r["cc"]))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)

    long_path = out.with_name(out.name + "_long.csv")
    with long_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=LONG_FIELDS)
        writer.writeheader()
        writer.writerows(ordered)

    currencies = sorted({r["cc"] for r in ordered})
    by_date: dict[str, dict] = {}
    for r in ordered:
        by_date.setdefault(r["date"], {"date": r["date"]})[r["cc"]] = r["rate"]
    wide_path = out.with_name(out.name + "_wide.csv")
    with wide_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=["date", *currencies])
        writer.writeheader()
        writer.writerows(by_date[d] for d in sorted(by_date))

    print(f"{len(ordered)} рядків → {long_path}")
    print(f"{len(by_date)} дат × {len(currencies)} валют → {wide_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
