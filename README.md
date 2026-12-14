# SumDU ICS — Lab 2: NBU exchange rates pipeline

Конвеєр: API НБУ → JSON → CSV → Amazon S3 → графік (PNG) → Amazon S3.

| Файл | Призначення |
|---|---|
| `nbu_fetch.py` | завантаження офіційних курсів гривні (USD, EUR) за рік з API НБУ у JSON |
| `json_to_csv.py` | перетворення JSON у CSV (long і wide формати) |
| `s3_upload.py` | вивантаження файлів у бакет S3 (`LAB_BUCKET`) |
| `plot_rates.py` | читання CSV з S3 у pandas, побудова графіка, вивантаження PNG у S3 |
| `run_pipeline.sh` | запуск усіх кроків послідовно |
| `lab2_rates.ipynb` | той самий аналіз у Jupyter Notebook |

## Запуск на EC2 (Ubuntu)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export LAB_BUCKET=<ім'я бакета>
bash run_pipeline.sh 2022
```

Облікові дані AWS у коді не зберігаються: на EC2 використовується IAM-роль інстансу.
