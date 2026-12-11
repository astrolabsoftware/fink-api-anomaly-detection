# Data

The ZTF dataset contains Nginx access, error, and geo logs ; it also contains Hystory system metrics (from ztf.api server) . This inventory reflects the files currently present under `data/ztf/`; 

> **The LSST dataset is not yet available**

## Data Privacy and Repository Policy

The raw logs are excluded from git through the project `.gitignore` file and are not intended to be published on GitHub. Depending on their format and content, these logs contain sensitive information, including client IP addresses. Notebooks can document analysis without publishing the raw logs. If data sharing is required in the future, an appropriate anonymization process and the necessary permissions must be established before publication.

---

## Nginx log Dataset

Both `nginx_history_logs/` and `nginx_test_logs/` are organized into three categories:

- `access-logs/`: HTTP full access request logs recorded by Nginx.
- `error-logs/`: Nginx error logs.
- `geo-logs/`: geographical ( user country) information associated with requests.

Generic directory and filename structure (ex. ZTF Api):

```text
data/
└── ztf/
	├── nginx_history_logs/
	│   ├── access-logs/access.log-YYYYMMDD.gz
	│   ├── error-logs/error.log-YYYYMMDD.gz
	│   └── geo-logs/geo.log-YYYYMMDD.gz
	└── nginx_test_logs/
		├── access-logs/access.log-YYYYMMDD.gz
		├── error-logs/error.log-YYYYMMDD.gz
		└── geo-logs/geo.log-YYYYMMDD.gz
```

Each category has one compressed `.gz` file for every filename date listed below. The dates are aligned across access, error, and geo logs.

| Directory | raw logs dates | Files per category | Total files |
|---|---|---:|---:|
| `nginx_history_logs/` | Oct 4-19, Oct 28-Nov 5, and Nov 28-Dec 4, 2026 | 32 | 96 |
| `nginx_test_logs/` | Dec 5-6, 2026 | 2 | 6 |

The history data has no log files dated **Oct 20-27** or **Nov 6-27, 2026**. These are collection gaps, not dates with zero traffic. The test data is stored separately and should not be added to the training set when it is being used for final evaluation.


### Potentially Useful Information

Depending on the actual log formats, the data provide information about:

- Request volumes and traffic patterns.
- HTTP status codes and error rates.
- Request timestamps and temporal variations.
- Client IP addresses, countries, and user agents.
- Nginx errors and upstream communication failures.

The access, geo, and error logs use different formats and timestamp representations. The preprocessing code parses each source separately; consult the data exploration notebooks for field-level analysis.

---

## System Metrics Dataset

ZTF system metrics are collected from Prometheus to provide infrastructure signals for the outage-forecasting work. The history metrics dataset  is stored in CSV files are stored under `data/ztf/sys_metrics_history/`.

CPU and RAM metrics are collected directly from the ZTF API server (via Prometheus) over a 30-day period. Both metrics are aggregated into average values over consecutive 5-minute windows, with timestamps aligned to UTC 5-minute boundaries. The dataset contains timestamps for which both CPU and RAM measurements are available.

| CSV column | Meaning | Unit / sampling |
|---|---|---|
| `timestamp` | UTC time of the metric sample | ISO 8601 timestamp; one sample per 5-minute step |
| `cpu_rate` | CPU usage averaged over the preceding 5 minutes | Percent |
| `ram_rate` | RAM usage averaged over the preceding 5 minutes | Percent |

Example:

```csv
timestamp,cpu_rate,ram_rate
2026-11-24T00:05:00+00:00,8.3697,76.2922
```

--- 

## Current Limitations

The dataset has the following limitations:
- **Unknown incident labels:** historical outage timestamps have not been established as part of the dataset.
--- 

# Note for LSST

LSST logs will be collected later, separately under `data/lsst/nginx_history_logs/`; the counts and date ranges above describe ZTF only.