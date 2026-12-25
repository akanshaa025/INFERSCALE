import csv
import matplotlib.pyplot as plt

csv_path = "benchmarks/final/experiment_summary.csv"

conditions = []
p95_values = []

with open(csv_path, newline="") as file:
    for row in csv.DictReader(file):
        if row["Experiment"] == "2":
            conditions.append(row["Condition"])
            p95_values.append(float(row["Median_P95_TTFT_ms"]))

plt.figure(figsize=(8, 5))
bars = plt.bar(conditions, p95_values)

plt.title("P95 Time to First Token: Cache OFF vs Cache ON")
plt.xlabel("Cache Configuration")
plt.ylabel("Median P95 TTFT (ms)")
plt.bar_label(bars, fmt="%.0f ms", padding=4)
plt.tight_layout()
plt.savefig("benchmarks/final/experiment2_cache_comparison.png", dpi=300)
plt.close()

print("Chart 2 saved successfully.")
