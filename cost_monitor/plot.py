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

# Calculate differences (consumption) between readings
df = df.merge(meters, on="serialnumber")
df["corrected_reading"] = df["reading"] + df["reading_correction"]
df["consumption"] = df["corrected_reading"].diff()
df["days"] = df["date"].diff().dt.days

# Ensure time differences and consumption are positive
df = df.dropna()

# Set date as index
df.set_index("date", inplace=True)

# Resample to yearly consumption
yearly_consumption = df["consumption"].resample("Y").sum()

pprint(yearly_consumption)

# plot yearly consumption
output_file = "yearly_gas_consumption_pandas.png"
ax = yearly_consumption.plot(kind="bar", figsize=(10, 6), color="skyblue", edgecolor="black", title="Yearly Gas Consumption")
ax.set_xlabel("Year")
ax.set_ylabel("Gas Consumption (units)")
ax.grid(axis="y", linestyle="--", alpha=0.7)
fig = ax.get_figure()
fig.savefig(output_file, dpi=600, bbox_inches="tight")
print(f"Plot saved to {output_file}")

# plot monthly consumption for 2021..2024 year
for year in range(2021, 2025):
    output_file = f"monthly_gas_consumption_{year}_pandas.png"
    monthly_consumption = df["consumption"].resample("M").mean()
    pprint(monthly_consumption)
    monthly_consumption = monthly_consumption[monthly_consumption.index.year == year]
    ax = monthly_consumption.plot(kind="bar", figsize=(10, 6), color="skyblue", edgecolor="black", title=f"Monthly Gas Consumption {year}")
    ax.set_xlabel("Month")
    ax.set_ylabel("Gas Consumption (units)")
    ax.grid(axis="y", linestyle="--", alpha=0.7)
    fig = ax.get_figure()
    fig.savefig(output_file, dpi=600, bbox_inches="tight")
    print(f"Plot saved to {output_file}")
