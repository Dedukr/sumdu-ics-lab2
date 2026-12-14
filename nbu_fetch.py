#!/usr/bin/env python3
"""Лр2, п. 1 — програмне отримання офіційного курсу гривні (НБУ) у форматі JSON.

Джерело: відкритий API НБУ (https://bank.gov.ua/ua/open-data/api-dev).
  * курс за період:  https://bank.gov.ua/NBU_Exchange/exchange_site?start=YYYYMMDD&end=YYYYMMDD&valcode=usd&sort=exchangedate&order=asc&json
  * курс на дату:    https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode=USD&date=YYYYMMDD&json

Приклад:
    python3 nbu_fetch.py --year 2022 --currencies USD EUR --out-dir data/raw
Результат: data/raw/nbu_USD_2022.json, data/raw/nbu_EUR_2022.json
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import requests

PERIOD_URL = "https://bank.gov.ua/NBU_Exchange/exchange_site"
DAILY_URL = "https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange"
HEADERS = {"User-Agent": "sumdu-lab2-student-script/1.0"}
TIMEOUT = 30


def _get_json(session: requests.Session, url: str, params: dict) -> list:
    """GET-запит із трьома спробами; повертає розібраний JSON (список записів)."""
    # Прапорець `json` у API НБУ передається без значення: ...&json
    query = "&".join(f"{k}={v}" for k, v in params.items()) + "&json"
    last_error: Exception | None = None
    for attempt in range(1, 4):
        try:
            resp = session.get(f"{url}?{query}", headers=HEADERS, timeout=TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, list):
                raise ValueError(f"Неочікувана відповідь API: {str(data)[:200]}")
            return data
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            print(f"  спроба {attempt}/3 не вдалася: {exc}", file=sys.stderr)
            time.sleep(2 * attempt)
    raise RuntimeError(f"Не вдалося отримати дані з {url}: {last_error}")


def fetch_period(session: requests.Session, cc: str, start: date, end: date) -> list:
    """Курс валюти за період одним запитом (основний спосіб)."""
    params = {
        "start": start.strftime("%Y%m%d"),
        "end": end.strftime("%Y%m%d"),
        "valcode": cc.lower(),
        "sort": "exchangedate",
        "order": "asc",
    }
    return _get_json(session, PERIOD_URL, params)


def fetch_daily(session: requests.Session, cc: str, start: date, end: date, pause: float = 0.2) -> list:
    """Запасний спосіб: окремий запит на кожну дату (повільно, ~365 запитів на рік)."""
    records: list = []
    day = start
    while day <= end:
        records.extend(_get_json(session, DAILY_URL, {"valcode": cc.upper(), "date": day.strftime("%Y%m%d")}))
        day += timedelta(days=1)
        time.sleep(pause)
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description="Завантаження курсу гривні з API НБУ у JSON")
    parser.add_argument("--year", type=int, default=2022, help="рік (за замовчуванням 2022)")
    parser.add_argument("--currencies", nargs="+", default=["USD", "EUR"], help="коди валют ISO 4217")
    parser.add_argument("--out-dir", default="data/raw", help="тека для JSON-файлів")
    parser.add_argument("--daily", action="store_true", help="примусово використовувати поденні запити")
    args = parser.parse_args()

    start, end = date(args.year, 1, 1), date(args.year, 12, 31)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with requests.Session() as session:
        for cc in args.currencies:
            cc = cc.upper()
            print(f"[{cc}] {start} … {end}")
            records: list = []
            if not args.daily:
                try:
                    records = fetch_period(session, cc, start, end)
                except RuntimeError as exc:
                    print(f"  період недоступний ({exc}); перехід на поденні запити", file=sys.stderr)
            if not records:
                records = fetch_daily(session, cc, start, end)
            if not records:
                print(f"  [{cc}] API повернув порожній список", file=sys.stderr)
                return 1
            path = out_dir / f"nbu_{cc}_{args.year}.json"
            path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  збережено {len(records)} записів → {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
