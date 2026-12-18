# F1 Lap-Time Comparison Tool

Compare any two Formula 1 drivers in a race using only free, public data. The tool pulls lap times, pit stops and official results from the Jolpica F1 API, removes the laps that distort pace, and produces a summary table, a pace chart and a running-gap chart.

The full walkthrough is in [analysis.ipynb](analysis.ipynb).

## Example: Verstappen vs Norris, 2024 Bahrain GP

![Running gap](charts/2024_r1_max_verstappen_vs_norris_gap.png)

The line climbs as Verstappen pulls away. The humps are pit stops, not real gaps on track: whoever stops first briefly looks much further behind until the other driver pits too.

![Clean lap times](charts/2024_r1_max_verstappen_vs_norris_pace.png)

Pace on clean laps only (lap 1 and pit laps removed). Lines break where laps were dropped.

## Example: teammates, Hamilton vs Russell

![Running gap](charts/2024_r1_hamilton_vs_russell_gap.png)

Same car, much smaller gap: Russell finished 3.5 seconds ahead over the whole race.

## How it works

1. **Ingest.** Lap times, pit stops and official results come from the Jolpica API. Lap data is paged 100 records at a time and cached locally as CSV, so reruns are instant.
2. **Clean.** Lap 1 (standing start), each pit stop lap and the lap after it are dropped before computing pace stats.
3. **Analyse.** For each driver: mean, median, standard deviation and lap count on clean laps, plus a running gap in total race time using every lap.
4. **Validate.** The reconstructed gap is checked against the official finishing gap.

## Validation

For Hamilton vs Russell (3.5 s) and Leclerc vs Sainz (14.6 s) at the 2024 Bahrain GP, the gap rebuilt from lap times matched the official result to 0.00 s. This confirms no laps were lost or misread during ingestion. It does not test the cleaning step, which only affects the pace statistics.

## Limitations

- No car telemetry (speed, throttle, brake). F1's official timing feed now requires a paid F1TV login, so this project uses free lap-time data only.
- No tyre compound data. Stints are inferred from pit stop laps.
- Safety car laps are not filtered yet.
- The standard deviation is a rough consistency measure, since fuel burn and tyre wear make lap times drift.
- Tested on one race so far.

## Run it yourself

```
git clone https://github.com/Maximili1-verstaph/f1-lap-time-analyzer.git
cd f1-lap-time-analyzer
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Then open `analysis.ipynb`, or call the function directly:

```python
from laps import compare
compare(2024, 1, "max_verstappen", "norris", show=True)
```

## Data

[Jolpica F1 API](https://api.jolpi.ca/ergast/f1/): free and open, no login required.