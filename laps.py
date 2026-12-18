import time
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
import requests

BASE = "https://api.jolpi.ca/ergast/f1"
CACHE = Path("cache")
CHARTS = Path("charts")
CACHE.mkdir(exist_ok=True)
CHARTS.mkdir(exist_ok=True)


def to_seconds(t):
    """Turn '1:32.608' into 92.608."""
    if ":" in t:
        minutes, seconds = t.split(":")
        return int(minutes) * 60 + float(seconds)
    return float(t)


def fetch_laps(season, rnd):
    cache_file = CACHE / f"laps_{season}_{rnd}.csv"
    if cache_file.exists():
        return pd.read_csv(cache_file)

    rows = []
    offset = 0
    while True:
        url = f"{BASE}/{season}/{rnd}/laps.json?limit=100&offset={offset}"
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()
        data = resp.json()["MRData"]
        total = int(data["total"])

        races = data["RaceTable"]["Races"]
        if races:
            for lap in races[0]["Laps"]:
                for timing in lap["Timings"]:
                    rows.append({
                        "lap": int(lap["number"]),
                        "driver": timing["driverId"],
                        "position": int(timing["position"]),
                        "lap_time_s": to_seconds(timing["time"]),
                    })

        offset += 100
        if offset >= total:
            break
        time.sleep(0.5)  # be polite to a free service

    if not rows:
        raise ValueError(f"No lap data found for season {season}, round {rnd}.")

    df = pd.DataFrame(rows)
    df.to_csv(cache_file, index=False)
    return df


def fetch_pitstops(season, rnd):
    cache_file = CACHE / f"pitstops_{season}_{rnd}.csv"
    if cache_file.exists():
        return pd.read_csv(cache_file)

    url = f"{BASE}/{season}/{rnd}/pitstops.json?limit=100"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    races = resp.json()["MRData"]["RaceTable"]["Races"]

    rows = []
    if races:
        for stop in races[0]["PitStops"]:
            rows.append({
                "driver": stop["driverId"],
                "stop": int(stop["stop"]),
                "lap": int(stop["lap"]),
                "duration_s": to_seconds(stop["duration"]),
            })

    df = pd.DataFrame(rows, columns=["driver", "stop", "lap", "duration_s"])
    df.to_csv(cache_file, index=False)
    return df


def clean_laps(laps, pits):
    """Drop lap 1, each pit stop lap, and the lap right after it."""
    dirty = {(d, 1) for d in laps["driver"].unique()}
    for _, stop in pits.iterrows():
        for offset in (0, 1):
            dirty.add((stop["driver"], stop["lap"] + offset))

    keep = [(d, l) not in dirty for d, l in zip(laps["driver"], laps["lap"])]
    return laps[keep]

def fetch_results(season, rnd):
    cache_file = CACHE / f"results_{season}_{rnd}.csv"
    if cache_file.exists():
        return pd.read_csv(cache_file)

    url = f"{BASE}/{season}/{rnd}/results.json?limit=100"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    races = resp.json()["MRData"]["RaceTable"]["Races"]

    rows = []
    if races:
        for res in races[0]["Results"]:
            time_info = res.get("Time")
            rows.append({
                "driver": res["Driver"]["driverId"],
                "position": int(res["position"]),
                "status": res["status"],
                "race_time_s": int(time_info["millis"]) / 1000 if time_info else None,
            })

    df = pd.DataFrame(rows, columns=["driver", "position", "status", "race_time_s"])
    df.to_csv(cache_file, index=False)
    return df

def compare(season, rnd, driver_a, driver_b, show=False):
    """Compare two drivers in one race. Prints a summary and saves two charts."""
    laps = fetch_laps(season, rnd)
    pits = fetch_pitstops(season, rnd)

    available = sorted(laps["driver"].unique())
    for d in (driver_a, driver_b):
        if d not in available:
            raise ValueError(f"'{d}' not found. Drivers in this race: {available}")

    duo = [driver_a, driver_b]
    clean = clean_laps(laps, pits)

    summary = (
        clean[clean["driver"].isin(duo)]
        .groupby("driver")["lap_time_s"]
        .agg(["mean", "median", "std", "count"])
        .round(3)
        .loc[duo]
    )
    print(f"\n{season} round {rnd}: {driver_a} vs {driver_b}")
    print(summary)

    tag = f"{season}_r{rnd}_{driver_a}_vs_{driver_b}"
    lap_range = range(1, laps["lap"].max() + 1)

    # Chart 1: clean lap times (lines break where laps were removed)
    fig, ax = plt.subplots(figsize=(10, 5))
    for d in duo:
        series = clean[clean["driver"] == d].set_index("lap")["lap_time_s"]
        series = series.reindex(lap_range)
        ax.plot(series.index, series.values, label=d)
    ax.set_xlabel("Lap")
    ax.set_ylabel("Lap time (s)")
    ax.set_title(f"{season} round {rnd}: clean lap times")
    ax.legend()
    fig.savefig(CHARTS / f"{tag}_pace.png", dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)

    # Chart 2: running gap, using all laps so pit stops count
    raw = laps[laps["driver"].isin(duo)].pivot(
        index="lap", columns="driver", values="lap_time_s"
    )
    total_time = raw.cumsum()
    gap = total_time[driver_b] - total_time[driver_a]  # positive = driver_a ahead

    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(gap.index, gap.values, color="tab:blue")
    ax.axhline(0, color="gray", linewidth=1)
    ax.set_xlabel("Lap")
    ax.set_ylabel(f"Gap to {driver_a} (s)")
    ax.set_title(f"{driver_b} vs {driver_a}: running gap (positive = {driver_a} ahead)")
    fig.savefig(CHARTS / f"{tag}_gap.png", dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)

    final_gap = gap.dropna().iloc[-1]
     
    leader = driver_a if final_gap > 0 else driver_b
    print(f"Summed lap times: {leader} ahead by {abs(final_gap):.1f}s")

    results = fetch_results(season, rnd).set_index("driver")
    time_a = results.loc[driver_a, "race_time_s"]
    time_b = results.loc[driver_b, "race_time_s"]
    if pd.notna(time_a) and pd.notna(time_b):
        official_gap = time_b - time_a  # positive = driver_a ahead
        official_leader = driver_a if official_gap > 0 else driver_b
        print(f"Official result:  {official_leader} ahead by {abs(official_gap):.1f}s")
        print(f"Difference between the two: {abs(final_gap - official_gap):.2f}s")
    else:
        print("No official gap to check (one driver was lapped or did not finish).")

    print(f"Charts saved in the '{CHARTS}' folder.")

    return summary, gap


if __name__ == "__main__":
    matplotlib.use("Agg")
    compare(2024, 1, "hamilton", "russell")
    compare(2024, 1, "leclerc", "sainz")