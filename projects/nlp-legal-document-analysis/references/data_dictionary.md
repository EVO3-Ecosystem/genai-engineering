# Data dictionary: Congress.gov bills

Source file: `data/congress_bills.csv` (provenance, query and fetch time: `DATA_SOURCES.md`, `reports/metrics.json`).

| Column | Type | Description |
|---|---|---|
| `congress` | integer | Congress number (e.g. 119). |
| `number` | integer | Bill number within its type. |
| `type` | string | Bill type code (`HR`, `S`, `HRES`, `SRES`, `HJRES`, ...). (congress, type, number) is unique. |
| `origin_chamber` | string | Chamber of origin (`House` or `Senate`). |
| `title` | string | Bill title as listed by the API. |
| `latest_action_date` | date | Date of the most recent action. |
| `latest_action_text` | string | Text of the most recent action. |
| `update_date` | date | Date the record was last updated in Congress.gov; fetch sort key. |
| `url` | string | API URL of the bill record. |
| `fetched_at` | datetime (UTC) | Time the fetch started. |
