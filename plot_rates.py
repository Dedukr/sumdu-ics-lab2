#!/usr/bin/env python3
"""Лр2, пп. 4–6 — читання CSV з бакета S3, побудова графіка курсу гривні
до USD та EUR за 2022 рік і збереження графіка на S3.

Приклад:
    export LAB_BUCKET=<ім'я бакета>
    python3 plot_rates.py --key lab2/csv/nbu_rates_2022_wide.csv --out data/plots/uah_usd_eur_2022.png
"""
from __future__ import annotations

import argparse
import io
import os
import sys
from pathlib import Path

import boto3
import matplotlib

matplotlib.use("Agg")  # без графічного дисплея (EC2)
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from botocore.exceptions import ClientError, NoCredentialsError  # noqa: E402

DEFAULT_REGION = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
# Фіксовані кольори серій (категоріальна палітра): колір закріплений за валютою.
SERIES_COLORS = {"USD": "#257de0", "EUR": "#f47230"}
TEXT_PRIMARY, TEXT_SECONDARY, GRID = "#191919", "#666666", "#e6e6e6"


def read_csv_from_s3(bucket: str, key: str, region: str = DEFAULT_REGION) -> pd.DataFrame:
    s3 = boto3.client("s3", region_name=region)
    try:
        obj = s3.get_object(Bucket=bucket, Key=key)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code")
        if code in ("NoSuchKey", "404"):
            raise SystemExit(f"Об'єкт s3://{bucket}/{key} не знайдено") from exc
        if code == "NoSuchBucket":
            raise SystemExit(f"Бакет {bucket} не існує") from exc
        raise
    except NoCredentialsError as exc:
        raise SystemExit("Немає облікових даних AWS (IAM-роль інстансу або aws configure)") from exc
    df = pd.read_csv(io.BytesIO(obj["Body"].read()), parse_dates=["date"])
    return df.sort_values("date").reset_index(drop=True)


def plot_rates(df: pd.DataFrame, year: int, currencies: list[str], out_path: Path) -> Path:
    df = df[df["date"].dt.year == year]
    fig, ax = plt.subplots(figsize=(12, 5.5), dpi=150)
    for cc in currencies:
        if cc not in df.columns:
            print(f"Попередження: у даних немає стовпця {cc}", file=sys.stderr)
            continue
        series = df[["date", cc]].dropna()
        color = SERIES_COLORS.get(cc, "#6a4ce2")
        ax.plot(series["date"], series[cc], color=color, linewidth=1.6, label=f"{cc}/UAH")
        last = series.iloc[-1]
        # пряма підпис-назва серії біля кінця лінії (без числа на кожній точці)
        ax.annotate(f" {cc}", xy=(last["date"], last[cc]), color=TEXT_PRIMARY,
                    fontsize=10, va="center", ha="left", annotation_clip=False)

    ax.set_title(f"Офіційний курс гривні НБУ до долара США та євро, {year} рік",
                 color=TEXT_PRIMARY, fontsize=13, loc="left")
    ax.set_ylabel("грн за 1 одиницю валюти", color=TEXT_SECONDARY)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m.%Y"))
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    ax.legend(frameon=False, loc="upper left", labelcolor=TEXT_PRIMARY)
    fig.text(0.01, 0.01, "Джерело: API НБУ (bank.gov.ua), обробка — Лр2",
             color=TEXT_SECONDARY, fontsize=8)
    fig.tight_layout(rect=(0, 0.03, 0.97, 1))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path)
    plt.close(fig)
    return out_path


def upload_png(path: Path, bucket: str, key: str, region: str = DEFAULT_REGION) -> None:
    s3 = boto3.client("s3", region_name=region)
    s3.upload_file(str(path), bucket, key, ExtraArgs={"ContentType": "image/png"})
    print(f"Графік збережено на s3://{bucket}/{key}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Графік курсу гривні з CSV на S3")
    parser.add_argument("--bucket", default=os.environ.get("LAB_BUCKET"))
    parser.add_argument("--key", default="lab2/csv/nbu_rates_2022_wide.csv", help="ключ CSV (wide) у бакеті")
    parser.add_argument("--year", type=int, default=2022)
    parser.add_argument("--currencies", nargs="+", default=["USD", "EUR"])
    parser.add_argument("--out", default="data/plots/uah_usd_eur_2022.png")
    parser.add_argument("--plot-prefix", default="lab2/plots", help="префікс для PNG у бакеті")
    parser.add_argument("--no-upload", action="store_true", help="не вивантажувати графік на S3")
    parser.add_argument("--region", default=DEFAULT_REGION)
    args = parser.parse_args()
    if not args.bucket:
        parser.error("вкажіть --bucket або змінну оточення LAB_BUCKET")

    df = read_csv_from_s3(args.bucket, args.key, args.region)
    print(f"Прочитано {len(df)} рядків з s3://{args.bucket}/{args.key}")
    print(df.describe().round(4).to_string())
    monthly = df.set_index("date").resample("MS").mean(numeric_only=True).round(4)
    print("\nСередньомісячний курс:")
    print(monthly.to_string())

    out = plot_rates(df, args.year, [c.upper() for c in args.currencies], Path(args.out))
    print(f"Графік: {out}")
    if not args.no_upload:
        upload_png(out, args.bucket, f"{args.plot_prefix.strip('/')}/{out.name}", args.region)
    return 0


if __name__ == "__main__":
    sys.exit(main())
