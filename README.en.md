# Demain en Mégawatts (Tomorrow in Megawatts)

[Version française](README.md) · [**Video, in French with French subtitles (1 min 54)**](docs/video/demain-en-megawatts.mp4)

**How much electricity will France use tomorrow, and can the forecast be trusted?** Every day, the project forecasts the next 24 hours, gives an error margin, and compares itself with a simple rule and with the forecast from RTE, the French grid operator.

![Tomorrow's forecast](docs/images/prevision_demain.png)

## Result

Tested on a held-out year, November 2025 to October 2026 (8,754 hours):

| Method | Mean absolute error | In % |
|---|---|---|
| Simple rule: same hour, one week earlier | 3,489 MW | 6.50% |
| RTE, raw | 1,398 MW | 2.75% |
| **This model** | **1,098 MW** | **2.13%** |
| **RTE, corrected for its usual offset** | **901 MW** | **1.78%** |

- **Useful:** 68.5% less error than the simple rule (the target set beforehand was 20%).
- **Close to RTE.** Its raw forecast and the final consumption figures do not seem to be counted the same way. Once that offset is removed, RTE stays ahead: this model's error is 22% higher.
- **Honest margin:** the true value fell inside the 80% range 83.6% of the time.
- **Next improvement, severe cold:** below 2 °C, the error doubles (2,331 MW), and the range is right 66 times out of 100.

## How it works

Airflow (in Docker) runs the pipeline daily at 12:15 Paris time. Databricks (PySpark, Delta) builds Bronze, Silver and Gold tables, and 12 data checks stop the run if anything fails. A per-hour linear regression followed by LightGBM makes the forecast, with experiments logged in MLflow. Power BI shows three pages: tomorrow's forecast, forecast quality and error analysis.

- **No data leakage:** only information known by noon the day before is used, including weather forecasts issued 48 hours ahead.
- **Splits by date**, never at random. The model was frozen before the final test.
- **Checked:** 15 out of 15 Power BI figures match a separate SQL calculation, and 31 tests run on every change.

**Why Spark for about 26,000 hours of data?** To work the way a company data platform does.

## Scope and next steps

- **Scope:** the whole of France, hour by hour, for the next day. Live tracking started on 29 December 2026.
- **Next:** seven days of tracking without a gap, then more winters to learn from.

Detailed documentation is in French, in [docs](docs/). See also [scope and next steps](docs/perimetre.md).

## Sources

RTE éCO2mix via ODRÉ and data.gouv.fr (Licence Ouverte 2.0). [Weather data by Open-Meteo.com](https://open-meteo.com/) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).

Personal project, not affiliated with RTE, Open-Meteo or data.gouv.fr.
