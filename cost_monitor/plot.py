"""
Cost_monitor plotting script

This module reads meter configuration and gas consumption data from
CSV files, computes corrected readings and consumption, and generates
bar charts for yearly and monthly gas usage.  Gaps in the monthly
series are filled by linear interpolation so that the bar charts show
continuous trends instead of isolated zeros.  Future months (beyond the
last reading) are excluded from plots to avoid extrapolated forecasts.

Usage:
    Place `meters.csv` and `gas.csv` in the same directory as this
    script (usually `cost_monitor/`). Activate the repo virtual
    environment before running to ensure dependencies are available, e.g.

        cd /path/to/scripts
        source .venv/bin/activate          # macOS/Linux
        # or `.venv\Scripts\activate` on Windows
        cd cost_monitor
        python plot.py

    (alternatively run directly via the venv interpreter:
        ../.venv/bin/python3 plot.py
)

    The script will produce:
      * `yearly_gas_consumption_pandas.png` - a bar plot with consumption
        aggregated by year.
      * `monthly_gas_consumption_<year>_pandas.png` - one plot per
        calendar year from 2021 through 2025, showing monthly totals.

    Adjust the year range in the script or filter the data if needed.

Requirements:
    Dependencies are listed in `requirements.txt` of the workspace
    (pandas and matplotlib, which pandas uses for plotting).

"""

from pprint import pprint
import pandas as pd

# Read meter configs from meter.csv
meters = pd.read_csv("meters.csv")

# Read timeseries data from gas.csv
data = pd.read_csv("gas.csv")

# Convert data to a DataFrame
df = pd.DataFrame(data)
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date")

# interpolate to daily measurements
df = df.set_index("date").resample("D").interpolate(method="linear").reset_index()

# Calculate differences (consumption) between readings
df = df.merge(meters, on="serialnumber")
df["corrected_reading"] = df["reading"] + df["reading_correction"]
df["consumption"] = df["corrected_reading"].diff()
df["days"] = df["date"].diff().dt.days

# Ensure time differences and consumption are positive
df = df.dropna()

# Set date as index
df.set_index("date", inplace=True)

# Resample to yearly consumption (use YE to avoid future deprecation)
yearly_consumption = df["consumption"].resample("YE").sum()

pprint(yearly_consumption)

# plot yearly consumption
output_file = "yearly_gas_consumption_pandas.png"
ax = yearly_consumption.plot(kind="bar", figsize=(10, 6), color="skyblue", edgecolor="black", title="Yearly Gas Consumption")
# ensure x-ticks show only the year number by using the index values
years = [str(y) for y in yearly_consumption.index.year]
ax.set_xticklabels(years)
ax.set_xlabel("Year")
ax.set_ylabel("Gas Consumption (units)")
ax.grid(axis="y", linestyle="--", alpha=0.7)
# annotate bars with their total
for p in ax.patches:
    height = p.get_height()
    if height != 0:
        ax.annotate(f"{height:.0f}",
                    (p.get_x() + p.get_width() / 2, height),
                    ha="center", va="bottom", fontsize=8, rotation=0)
fig = ax.get_figure()
fig.savefig(output_file, dpi=600, bbox_inches="tight")
ax.clear()
print(f"Plot saved to {output_file}")

# plot monthly consumption by year.  We generate a full
# January–December index for each year so all months appear as bars.
# Interpolation is restricted to months "inside" the range of actual
# readings to avoid predicting future values; months after the last
# reading will remain NaN and then be filled with zero.
monthly_consumption = df["consumption"].resample("ME").sum()
last_date = df.index.max()
first_date = df.index.min()
start_year = first_date.year
end_year = last_date.year

for year in range(start_year, end_year + 1):
    # build full month-end index for the calendar year
    year_index = pd.date_range(start=f"{year}-01-01", end=f"{year}-12-31", freq="ME")
    plot_data = monthly_consumption[monthly_consumption.index.year == year]
    # reindex to include missing months
    plot_data = plot_data.reindex(year_index)
    # interpolate only between existing data points (no extrapolation)
    plot_data = plot_data.interpolate(method="linear", limit_direction="both", limit_area="inside")
    plot_data = plot_data.fillna(0)  # zeros for fully missing months

    # convert index to month names (Jan, Feb, …) for labeling
    # (year is already in the title, so ticks just need month names)
    plot_data.index = plot_data.index.strftime("%b")

    output_file = f"monthly_gas_consumption_{year}_pandas.png"
    ax = plot_data.plot(kind="bar", figsize=(10, 6), color="skyblue", edgecolor="black",
                        title=f"Monthly Gas Consumption {year}")
    ax.set_xlabel("Month")
    ax.set_ylabel("Gas Consumption (units)")
    ax.grid(axis="y", linestyle="--", alpha=0.7)

    # annotate bars with their values
    for p in ax.patches:
        height = p.get_height()
        if height != 0:
            ax.annotate(f"{height:.0f}",
                        (p.get_x() + p.get_width() / 2, height),
                        ha="center", va="bottom", fontsize=8, rotation=0)

    fig = ax.get_figure()
    fig.savefig(output_file, dpi=600, bbox_inches="tight")
    ax.clear()
    print(f"Plot saved to {output_file}")
