"""Real German TSO redispatch event log (2020), replacing the old synthetic generator.

Source: netztransparenz.de (the four German TSOs: 50Hertz, Amprion, TenneT, TransnetBW),
"Redispatch Export 2013-2020", one row per redispatch / test-start measure (cross-border countertrades are excluded).
https://www.netztransparenz.de/en/Ancillary-Services/System-operations/Redispatch

`fetch_raw()` downloads the archive once and keeps the 2020 rows in `data/raw/redispatch_2020.csv`
(committed, so the app and tests need no network). `build_event_log()` maps them onto the
columns the reporting tool and the Power BI model expect:

    timestamp      start of the measure (UTC)
    substation     affected plant or asset as published by the TSO (BETROFFENE_ANLAGE);
                   "Exchange (market-based)" where the TSO bought/sold on the exchange
    event_type     reason of the measure + direction, e.g. "Current-driven redispatch (reduce)"
    severity       DERIVED, not in the source: INFO for test starts, CRITICAL for current- or
                   voltage-driven redispatch with a peak of >= 300 MW, otherwise WARNING
    feed_in_mw     peak power of the measure (MAXIMALE_LEISTUNG_MW)
    curtailed_mw   mean power actually reduced (MITTLERE_LEISTUNG_MW) when feed-in was reduced, else 0
    energy_mwh     total energy of the measure (GESAMTE_ARBEIT_MWH)
    curtailed_mwh  that energy when feed-in was reduced, else 0
"""
import io
import zipfile
from pathlib import Path

import pandas as pd

URL = ("https://www.netztransparenz.de/xspproxy/api/staticfiles/ntp-relaunch/dokumente/"
       "systemdienstleistungen/betriebsf%C3%BChrung/redispatch/archiv/"
       "2025-09-17%20redispatch%20export%202013-2020.zip")
ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "raw" / "redispatch_2020.csv"
LOG_PATH = ROOT / "grid_incident_logs.csv"
YEAR = 2020
CRITICAL_MW = 300

REASONS = {
    "Strombedingter Redispatch": "Current-driven redispatch",
    "Spannungsbedingter Redispatch": "Voltage-driven redispatch",
    "Strom- und Spannungsbedingter RD": "Current- and voltage-driven redispatch",
    "Probestart (NetzRes)": "Test start (grid reserve)",
    "Testfahrt (KapRes)": "Test run (capacity reserve)",
    "Funktionstest (KapRes)": "Function test (capacity reserve)",
}
REDUCE = "Wirkleistungseinspeisung reduzieren"


def fetch_raw() -> Path:
    import requests

    resp = requests.get(URL, timeout=300)
    resp.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
        df = pd.read_csv(z.open(z.namelist()[0]), sep=";", encoding="utf-8-sig", decimal=",")
    df = df[df["BEGINN_DATUM"].str.endswith(str(YEAR))]
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(RAW_PATH, index=False)
    print(f"Saved {len(df)} rows -> {RAW_PATH}")
    return RAW_PATH


def _severity(reason: str, peak_mw: float) -> str:
    if reason.startswith(("Test", "Probe", "Funktions")):
        return "INFO"
    return "CRITICAL" if peak_mw >= CRITICAL_MW else "WARNING"


def build_event_log(raw_path: Path = RAW_PATH, out_path: Path = LOG_PATH) -> pd.DataFrame:
    if not Path(raw_path).exists():
        fetch_raw()
    raw = pd.read_csv(raw_path).dropna(subset=["BETROFFENE_ANLAGE"])
    # Cross-border countertrades (DE-DK1/DK2/NO2) are market trades with no affected plant: leave them out.
    raw = raw[raw["GRUND_DER_MASSNAHME"].isin(REASONS)]
    reducing = raw["RICHTUNG"] == REDUCE
    peak = raw["MAXIMALE_LEISTUNG_MW"].round().astype(int)
    mean = raw["MITTLERE_LEISTUNG_MW"].round().astype(int).clip(upper=peak)
    energy = raw["GESAMTE_ARBEIT_MWH"].round().astype(int)
    direction = reducing.map({True: "reduce", False: "increase"})
    ts = pd.to_datetime(raw["BEGINN_DATUM"] + " " + raw["BEGINN_UHRZEIT"], format="%d.%m.%Y %H:%M")

    log = pd.DataFrame({
        "timestamp": ts,
        "substation": raw["BETROFFENE_ANLAGE"].str.strip().replace({"Börse": "Exchange (market-based)"}),
        "event_type": raw["GRUND_DER_MASSNAHME"].map(REASONS) + " (" + direction + ")",
        "severity": [_severity(r, p) for r, p in zip(raw["GRUND_DER_MASSNAHME"], peak)],
        "feed_in_mw": peak,
        "curtailed_mw": mean.where(reducing, 0),
        "energy_mwh": energy,
        "curtailed_mwh": energy.where(reducing, 0),
    }).sort_values("timestamp", kind="stable").reset_index(drop=True)
    log["timestamp"] = log["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    log.to_csv(out_path, index=False)
    print(f"Built {len(log)} events: {out_path}")
    return log


if __name__ == "__main__":
    import sys

    if "--refresh" in sys.argv:
        fetch_raw()
    build_event_log()
