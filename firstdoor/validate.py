"""Modelled travel times against real rides."""
from statistics import mean, median

from firstdoor import data

GROUPS = (
    ("All rides", lambda r: True),
    ("Day", lambda r: r["period"] == "day"),
    ("Night", lambda r: r["period"] == "night"),
    ("Dry", lambda r: r["weather"] == "dry"),
    ("Rain", lambda r: r["weather"] == "rain"),
    ("Urban", lambda r: r["setting"] == "urban"),
    ("Rural", lambda r: r["setting"] == "rural"),
)


def usable(drives, table):
    """(rides with a modelled and a real time, number of rows that could not be used)."""
    rides, skipped = [], 0
    for row in drives:
        try:
            actual = float(row.get("actual_minutes", ""))
            period = data.period_of(row.get("start_time", ""))
        except (ValueError, data.DataError):
            skipped += 1
            continue
        a, b = row.get("from_id", ""), row.get("to_id", "")
        if actual <= 0 or a == b or not table.has(a, b):
            skipped += 1
            continue
        rides.append(dict(route=row.get("route_id", ""), actual=actual,
                          model=table.minutes(a, b), source=table.source(a, b), period=period,
                          weather=row.get("weather", "").lower(),
                          setting=row.get("setting", "").lower()))
    return rides, skipped


def report(drives, table, synthetic):
    rides, skipped = usable(drives, table)
    lines = ["# Travel-time check", ""]
    if synthetic:
        lines += ["**SYNTHETIC data. These numbers are invented and are not findings.**", ""]
    lines += ["| Rides | n | Mean absolute error (min) | Median absolute % error |",
              "| --- | --- | --- | --- |"]
    for name, keep in GROUPS:
        group = [r for r in rides if keep(r)]
        if not group:
            lines.append(f"| {name} | 0 | not tested | not tested |")
            continue
        errors = [abs(r["model"] - r["actual"]) for r in group]
        percent = [e * 100 / r["actual"] for e, r in zip(errors, group)]
        lines.append(f"| {name} | {len(group)} | {mean(errors):.1f} | {median(percent):.0f}% |")
    lines.append("")
    if rides:
        bias = mean(r["model"] - r["actual"] for r in rides)
        lines.append(f"On average the modelled time is {abs(bias):.1f} min "
                     f"{'shorter' if bias < 0 else 'longer'} than the ride.")
        estimated = sum(r["source"] == "estimate" for r in rides)
        lines += [f"Modelled times: {len(rides) - estimated} routed by OSRM, "
                  f"{estimated} straight-line estimates.", "",
                  "| Ride | When | Weather | Area | Modelled min | Actual min |",
                  "| --- | --- | --- | --- | --- | --- |"]
        lines += [f"| {r['route']} | {r['period']} | {r['weather'] or '-'} | "
                  f"{r['setting'] or '-'} | {r['model']:.1f} | {r['actual']:.1f} |"
                  for r in rides]
    else:
        lines.append("No rides recorded: travel times are not tested against the road.")
    if skipped:
        lines += ["", f"{skipped} {'row' if skipped == 1 else 'rows'} could not be used "
                      "(unknown id, or no real time or start time)."]
    return "\n".join(lines) + "\n"
