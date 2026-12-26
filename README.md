# EarthScape Climate Portal

EarthScape Climate Portal is a role-based Streamlit application for climate data exploration, distributed-data concepts, environmental visualization, forecasting, anomaly detection, threshold alerts, and operational support workflows.

## Key features

- Role-based login for Administrator, Climate Analyst, and Stakeholder users.
- Executive climate dashboard with station filters, KPI cards, global station mapping, 3D anomaly visualization, time-series charts, regional comparisons, and a correlation matrix.
- AI Super Agent and Climate AI Copilot with local fallback analysis and optional OpenAI, DeepSeek, OpenRouter, Groq, or Google Gemini integration.
- CSV/JSON climate dataset upload and persistence.
- HDFS and Hadoop-style ingestion and MapReduce screens.
- Simulated real-time sensor packet streaming.
- Linear-regression temperature forecasting with confidence bands.
- Isolation Forest anomaly detection.
- Configurable temperature and CO2 threshold scans.
- Live-style incident center for Open, Acknowledged, and Resolved alerts.
- Support ticket submission and ticket history.
- Integration and runtime status checks.
- Multiple interface themes and EarthScape visual styling.

## Navigation

| Area | Description |
|---|---|
| Executive climate dashboard | Global telemetry, station drill-down, 3D signals, KPIs, maps, trends, comparisons, and correlation analysis |
| AI Super Agent | Portal-aware conversational analysis with suggested topics and optional external LLMs |
| Climate AI Copilot | Conversational climate and station analysis |
| HDFS data ingestion & storage | CSV/JSON upload, preview, export, and HDFS-style data lake information |
| Hadoop MapReduce & live stream | Simulated MapReduce execution and live sensor packet streaming |
| ML predictive & anomaly models | Station temperature forecast and Isolation Forest anomaly detection |
| Threshold alerts & notifications | Threshold configuration, breach scan, and incident management |
| Cluster health & documentation | Runtime, persistence, integration status, architecture, and FAQ |
| README | In-app link to this document |
| Feedback & support desk | Support-ticket submission and history |

## Demo accounts

| Role | Username | Default password |
|---|---|---|
| Administrator | `admin` | `admin123` |
| Climate Analyst | `analyst` | `analyst123` |
| Stakeholder | `viewer` | `viewer123` |

Override defaults with `EARTHSCAPE_*_PASSWORD` and `EARTHSCAPE_*_NAME` environment variables described below. Demo credentials are for development and demonstrations, not production security.

## Local setup

Requirements:

- Python 3.12 recommended
- Dependencies from `requirements.txt`

Windows PowerShell:

```powershell
cd "F:\E-Project-26K\New Project Climat\EarthScape_Climate_Portal\EarthScape_Climate_Portal"
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Open `http://localhost:8501`.

Docker Compose:

```powershell
docker compose up --build
```

The application is exposed on `http://localhost:8501`; Docker Compose also starts Redpanda.

## Persistence

By default, EarthScape uses local SQLite database `earthscape.db`.

If `MONGODB_URI` is set, the application attempts to use MongoDB. If initialization fails, it falls back to local SQLite behavior.

Local persistence covers climate readings, alerts, and support tickets.

## External integrations

HDFS and Hadoop checks are not proof of production connectivity until the corresponding endpoint responds successfully.

| Integration | Environment variables |
|---|---|
| HDFS (WebHDFS) | `HDFS_WEBHDFS_URL`, optionally `HDFS_USER` |
| Hadoop YARN | `YARN_RESOURCE_MANAGER_URL`, optionally `HADOOP_USER` |
| Kafka/Redpanda | `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_TOPIC`, optional SASL variables |
| MongoDB | `MONGODB_URI`, `MONGODB_DATABASE` |

See `INTEGRATIONS.md` for setup and collection guidance.

## LLM configuration

LLM keys can be placed in environment variables or `.streamlit/secrets.toml`. Do not commit real secrets.

| Provider | Key | API URL | Model |
|---|---|---|---|
| OpenAI | `OPENAI_API_KEY` | `OPENAI_API_URL` | `OPENAI_MODEL` |
| DeepSeek | `DEEPSEEK_API_KEY` | `DEEPSEEK_API_URL` | `DEEPSEEK_MODEL` |
| OpenRouter | `OPENROUTER_API_KEY` | `OPENROUTER_API_URL` | `OPENROUTER_MODEL` |
| Groq | `GROQ_API_KEY` | `GROQ_API_URL` | `GROQ_MODEL` |
| Google Gemini | `GOOGLE_API_KEY` | `GOOGLE_API_URL` | `GOOGLE_MODEL` |

If no key is configured or the provider call fails, the assistants use local dataset and portal-status logic where available.

## Account environment overrides

```text
EARTHSCAPE_ADMIN_PASSWORD
EARTHSCAPE_ADMIN_NAME
EARTHSCAPE_ANALYST_PASSWORD
EARTHSCAPE_ANALYST_NAME
EARTHSCAPE_VIEWER_PASSWORD
EARTHSCAPE_VIEWER_NAME
```

## Main project files

| Path | Purpose |
|---|---|
| `app.py` | Streamlit application, UI, authentication, dashboards, models, alerts, and assistants |
| `persistence.py` | SQLite and MongoDB storage |
| `integrations.py` | Integration configuration and endpoint probes |
| `mapreduce_job.py` | MapReduce-style helper/entry-point code |
| `earthscape.db` | Default local SQLite database |
| `data/climate_sample.csv` | Sample climate dataset |
| `assets/earthscape-globe.png` | Application icon/logo asset |
| `static/README.md` | README displayed from the in-app README page |
| `.streamlit/config.toml` | Streamlit theme and static-serving configuration |
| `Dockerfile` / `docker-compose.yml` | Container deployment |
| `INTEGRATIONS.md` | Integration setup details |
| `tests/test_persistence.py` | Persistence tests |

## Data and model behavior

The active dataset is initialized from `data/climate_sample.csv` when the local climate table is empty. Uploaded CSV/JSON data is added to the active climate frame and persisted.

- The forecasting view fits linear regression for temperature by day index and produces a requested 30–365-day forecast with an approximate residual-based confidence band.
- The anomaly view uses Isolation Forest over temperature and CO2 and allows contamination/sensitivity adjustment.

These are analytical demonstrations and should not be treated as an operational weather or safety forecast.

## Role behavior

| Capability | Administrator | Climate Analyst | Stakeholder |
|---|---|---|---|
| View dashboards and reports | Yes | Yes | Yes |
| Upload datasets | Yes | Yes | No |
| Run analytical demonstrations | Yes | Yes | Depends on available UI access |
| Submit support tickets | Yes | Yes | Yes |

Role checks in the UI are intended for demonstration and should be enforced on the server in a production deployment.

## Important implementation notes

- MapReduce and live sensor-stream screens are primarily simulations; external clusters are not assumed to be configured.
- HDFS upload UI behavior should not be interpreted as confirmed WebHDFS writes unless the integration has been configured and verified.
- Cluster health values shown in the documentation screen may be demonstration metrics.
- The login implementation is a demo, not a production identity-provider or authorization system.
- Integration status and live probes depend on environment variables and network reachability.

## Tests

```powershell
python -m pytest tests
```
