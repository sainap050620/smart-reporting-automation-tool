# 📝 Automated Grid Incident Reporting

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://grid-incident-reporting.streamlit.app/)  
**Live demo:** https://grid-incident-reporting.streamlit.app/

Turns raw grid event logs into a **management-ready briefing** automatically: load and validate the data, compute KPIs, write an executive summary (optionally with an LLM), and export a Markdown report. Includes a **Streamlit** portal for interactive use.

> The event log is **real**: 6,053 redispatch measures ordered by the four German TSOs in 2020, from [netztransparenz.de](https://www.netztransparenz.de/en/Ancillary-Services/System-operations/Redispatch). Severity is derived by a rule (see below); everything else is as published.

![Streamlit portal with KPI cards, incidents by substation, executive summary and event table](docs/dashboard.png)

## 🗂️ Data

`data/raw/redispatch_2020.csv` is the 2020 slice of the TSOs' public "Redispatch Export 2013-2020" (UTC timestamps). `data/redispatch_log.py` maps it onto the event-log columns:

| Column | Meaning |
|---|---|
| `timestamp` | Start of the measure |
| `substation` | Affected plant or asset as published (e.g. a power plant), or `Exchange (market-based)` |
| `event_type` | Reason (current- or voltage-driven redispatch, reserve test) plus direction (increase / reduce) |
| `severity` | **Derived, not in the source:** `INFO` for reserve tests, `CRITICAL` for redispatch with a peak of 300 MW or more, otherwise `WARNING` |
| `feed_in_mw` / `curtailed_mw` | Peak power of the measure / mean power actually reduced (0 for increases) |
| `energy_mwh` / `curtailed_mwh` | Total energy of the measure / the part that was down-regulation |

Cross-border countertrades and two rows without a named plant are left out. The "substation" is a plant, not a grid node, because the TSOs publish no substation-level data. `python -m data.redispatch_log --refresh` re-downloads the source.

## ⚙️ How It Works

```
data/redispatch_log.py     real TSO redispatch log 2020 (data/raw → event-log CSV)
        │
        ▼
report_generator.py        load + schema check → KPIs → executive summary → Markdown report
        │
        ├──► output/executive_briefing.md
        └──► app.py        Streamlit portal (KPIs, charts, download button)
```

| Step | What happens |
|---|---|
| **Load & validate** | Reads the event log and checks that required columns exist |
| **KPIs** | Total events, critical alarms, warnings, curtailed energy (MWh), most stressed substation |
| **Summary** | If `OPENAI_API_KEY` is set, an LLM writes the executive bullet points; otherwise a rule-based template is used, so the tool always works offline |
| **Report** | Markdown briefing with status badge, KPI table and the top critical events |

See [`output/executive_briefing.md`](output/executive_briefing.md) for an example report.

## 📈 Power BI Version

[`GridIncidents_PowerBI/`](GridIncidents_PowerBI/) rebuilds the analysis as a Power BI Project (`.pbip`):

- **Data model:** event fact table with substation and event type dimensions
- **DAX:** 13 measures covering event counts, curtailed energy and an executive briefing
- **Report:** Operations Overview, Executive Briefing, Event Log, Data Quality

![Operations Overview page of the Power BI report](docs/powerbi/1-operations-overview.png)

Open `Grid_Incidents.pbip` in Power BI Desktop and click **Refresh**. See the
[Power BI guide](GridIncidents_PowerBI/README.md) for setup, expected figures and all report pages.
The committed CSVs in `data/processed/` can be rebuilt with `python -m data.export_powerbi`.

## 📚 Dataset

| | |
|---|---|
| **Name** | "Redispatch Export 2013-2020", the redispatch, reserve-test and countertrade measures ordered by the four German TSOs (50Hertz, Amprion, TenneT, TransnetBW) |
| **Source** | [netztransparenz.de, Redispatch](https://www.netztransparenz.de/en/Ancillary-Services/System-operations/Redispatch) |
| **Period used** | 1 Jan to 31 Dec 2020: 6,053 events after the exclusions described under Data above |
| **Terms** | Published openly by the TSOs; check netztransparenz.de for their current terms of use before reusing it |
| **In this repo** | `data/raw/redispatch_2020.csv` (the extract) and `data/processed/` (Power BI tables). Severity is derived by a rule. |

## 🚀 Quickstart

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

# generate a Markdown briefing
python report_generator.py --output output/executive_briefing.md

# or open the interactive portal
streamlit run app.py
```

Optional: `export OPENAI_API_KEY=...` to let an LLM write the summary.

Or run the dashboard with Docker, then open http://localhost:8501:

```bash
docker build -t grid-reporting .
docker run --rm -p 8501:8501 grid-reporting
```

## 🧪 Tests

```bash
pip install pytest
python -m pytest tests/
```

GitHub Actions runs the tests on pushes and pull requests to `main`.

## 🛠️ Tech Stack

Python · Pandas · Streamlit · OpenAI API (optional) · Markdown reporting · Power BI (DAX, Power Query) · Docker · pytest

## 📄 License

[MIT](LICENSE)
