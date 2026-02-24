# Liquidity Score â€“ Data Contract (DATA_CONTRACT.md)

This document defines **exact ingestion rules** for the 5 input datasets (2011 â†’ present).  
Purpose: prevent â€œ80% correctâ€ ingestion that silently breaks scoring.

---

## 0) Canonical Output Schema (per series)

All ingested series MUST be normalized to:

- `date` (ISO `YYYY-MM-DD`, **date only**)
- `series_id` (string)
- `value` (float)
- `freq` (`D` or `M`)
- `unit` (string)
- `source_file` (string)
- `ingested_at` (ISO timestamp)

General rules:
- Drop non-data rows (unit rows, metadata rows, empty rows).
- Deduplicate by `date` within a series using rule: **keep the last record after sorting by source order** (and log count).
- Store raw columns (optional) in `data/processed/raw_staging/<series_id>.parquet` for debugging.

---

## 1) FX USD/VND (Daily)

**Input file:** `FX_USD_VND_2011_2026.csv`  
**Observed header (UTF-8-SIG):** `"NgÃ y","Láº§n cuá»‘i","Má»Ÿ","Cao","Tháº¥p","KL","% Thay Ä‘á»•i"`  
**Frequency:** Daily (`D`)  
**Unit:** VND per USD

### Column mapping
- `NgÃ y` â†’ `date`
- `Láº§n cuá»‘i` â†’ `value` (**Close / Last**)

### Parsing rules
- Date format: `dd/mm/yyyy` (e.g., `19/02/2026`)
- Numeric format: strings like `"25,970.0"` â†’ float `25970.0`
  - Remove thousands separator `,`
- Ignore columns: `Má»Ÿ`, `Cao`, `Tháº¥p`, `KL`, `% Thay Ä‘á»•i` (not used in v1 score)

### Data rules
- Sort by `date` ascending after parsing.
- If `Láº§n cuá»‘i` missing, attempt fallback: `Má»Ÿ` else mark as missing.

---

## 2) VNIndex (Daily)

**Input file:** `VN_index_daily_2011_2026.csv`  
**Observed header (UTF-8-SIG):** `Date,Price,Open,High,Low,Vol.,Change %`  
**Frequency:** Daily (`D`)  
**Unit:** Index points

### Column mapping
- `Date` â†’ `date`
- `Price` â†’ `value` (**Close / Price**)

### Parsing rules
- Date format: `m/d/yyyy` (e.g., `2/13/2026`)
- Numeric format: `"1,824.09"` â†’ float `1824.09` (remove `,`)
- Volume column `Vol.` may contain suffix `M` (millions) and is **ignored** in v1.

### Data rules
- Sort by `date` ascending.
- If `Price` missing, attempt fallback: `Close` (if exists in future files) else mark missing.

---

## 3) VNIBOR ON (Daily)

**Input file:** `VNIBOR_ON_Daily_2011_2026.xlsx`  
**Sheet:** `Sheet1`  
**Frequency:** Daily (`D`)  
**Unit:** `%/nÄƒm` (percent per year)

### Table location
- Metadata occupies rows 1â€“4.
- Header row is row 5 with columns: `Thá»i gian`, `GiÃ¡ trá»‹`.

### Column mapping
- `Thá»i gian` â†’ `date`
- `GiÃ¡ trá»‹` â†’ `value`

### Parsing rules
- Drop the first data-like row where `Thá»i gian == "ÄÆ¡n vá»‹"`.
- Date format appears as `dd-mm-yyyy` string (e.g., `04-01-2011`).
- Value is numeric; keep as float **in percent units** (e.g., 11.34 means 11.34%/year).
  - Do NOT divide by 100 in v1 unless you standardize consistently across rate series.

---

## 4) VNIBOR 1W (Daily)

**Input file:** `VNIBOR_1W_Daily_2011_2026.xlsx`  
**Sheet:** `Sheet1`  
**Frequency:** Daily (`D`)  
**Unit:** `%/nÄƒm`

Same structure as VNIBOR ON.

### Column mapping
- `Thá»i gian` â†’ `date`
- `GiÃ¡ trá»‹` â†’ `value`

### Parsing rules
- Drop row where `Thá»i gian == "ÄÆ¡n vá»‹"`.
- Date format: `dd-mm-yyyy`
- Value: float in percent units.

---

## 5) M2 (Monthly)

**Input file:** `M2_monthly_2011_2026.xlsx`  
**Sheet:** `Sheet1`  
**Frequency:** Monthly (`M`)  
**Unit:** `Tá»‰ VND` (billion VND)

### Observed columns
- `Thá»i gian`
- `Tiá»n máº·t trong lÆ°u thÃ´ng (C)`
- `Tiá»n gá»­i trong há»‡ thá»‘ng ngÃ¢n hÃ ng (D)`

### Target series definition (v1)
- `series_id`: `M2`
- `value`: `M2_total = C + D`

(Optionally also store sub-series)
- `M2_CASH` = C
- `M2_DEPOSITS` = D

### Parsing rules
- Drop row where `Thá»i gian == "ÄÆ¡n vá»‹"`.
- Month label format: `T{m}-{yyyy}` (e.g., `T12-2011`, `T1-2012`).
- Convert monthly label to a **month-end date**:
  - `T12-2011` â†’ `2011-12-31`
  - `T1-2012` â†’ `2012-01-31`
- Values appear numeric; coerce to float.

---

## 6) Credit (Monthly)

**Input file:** `Credit_monthly_2011_2025.xlsx`  
**Sheet:** `Sheet1`  
**Frequency:** Monthly (`M`)  
**Unit:** `Tá»‰ VND`

### Observed columns
- `Thá»i gian`
- `Tá»•ng dÆ° ná»£ tÃ­n dá»¥ng ná»n kinh táº¿ `
- (other growth columns exist but are not required)

### Target series definition (v1)
- `series_id`: `CREDIT`
- `value`: use **level column** `Tá»•ng dÆ° ná»£ tÃ­n dá»¥ng ná»n kinh táº¿`

### Parsing rules
- Drop row where `Thá»i gian == "ÄÆ¡n vá»‹"`.
- Month label format: `T{m}-{yyyy}`.
- Convert to month-end date.
- Coerce value to float.

### Coverage rule
- File contains earlier history (e.g., 2004+).  
- The pipeline MUST support filtering by config:
  - default analysis window: start `2011-01-01`

---

## 7) Cross-series Alignment Rules

### Daily calendar
- Use **union** of available daily dates from FX / VNIndex / VNIBOR series.
- Do not assume weekends/holidays are present; keep as-is.

### Monthly to daily alignment (for scoring v1)
- Compute monthly signals (e.g., YoY) on month-end dates.
- Forward-fill monthly signals onto daily calendar until next month-end.

---

## 8) Required Ingestion Artifacts

For every ingestion run:
- `outputs/manifests/ingest_manifest.json` must include:
  - file hash (sha256)
  - rows read / rows kept
  - date min/max
  - missing ratio
  - duplicates resolved count
- `outputs/dq/dq_summary.json` must include:
  - missing blocks
  - outlier count
  - top outliers sample

---

## 9) Known Edge Cases (must handle)
- CSV encoding: UTF-8-SIG (BOM)
- Thousands separators in numeric strings
- Percent strings in â€œChange %â€ columns (ignored)
- Excel unit row (`ÄÆ¡n vá»‹`) embedded inside the table
- Month label format `T1-YYYY` (single digit month) and `T12-YYYY` (two digits)
