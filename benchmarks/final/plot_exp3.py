import csv
from datetime import datetime
import matplotlib.pyplot as plt

csv_path = "benchmarks/results/worker_failure_corrected_stats_history.csv"

timestamps = []
requests_per_second = []
failures_per_second = []

with open(csv_path, newline="") as file:
    reader = csv.DictReader(file)

    for row in reader:
        timestamps.append(
            datetime.fromtimestamp(int(row["Timestamp"]))
        )
        requests_per_second.append(float(row["Requests/s"]))
        failures_per_second.append(float(row["Failures/s"]))

fig, ax1 = plt.subplots(figsize=(10, 5))

line1 = ax1.plot(
    timestamps,
    requests_per_second,
    label="Requests per second"
)

ax1.set_xlabel("Time")
ax1.set_ylabel("Requests per second")
ax1.tick_params(axis="x", rotation=30)

ax2 = ax1.twinx()

line2 = ax2.plot(
    timestamps,
    failures_per_second,
    label="Failures per second"
)

ax2.set_ylabel("Failures per second")

lines = line1 + line2
labels = [line.get_label() for line in lines]

ax1.legend(lines, labels, loc="upper left")

plt.title("Throughput and Failures During Worker Failure")
fig.tight_layout()

plt.savefig(
    "benchmarks/final/experiment3_worker_failure.png",
    dpi=300
)

plt.close()

print("Chart 3 saved successfully.")