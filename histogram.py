#!/usr/bin/env python3
"""
Build a conductance histogram from multiple QC CSV files
(similar to the IGOR POCConductanceHist).

Usage example:
    python histogram.py --xmin 0.5 --xmax 2.0 --bins 400
"""

import argparse
import glob
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--xmin", type=float, required=True,
                        help="Lower bound of histogram window.")
    parser.add_argument("--xmax", type=float, required=True,
                        help="Upper bound of histogram window.")
    parser.add_argument("--bins", type=int, required=True,
                        help="Histogram bin sizing.")
    args = parser.parse_args()

    # Fixed inputs to keep CLI minimal
    data_dir = "data"
    pattern_glob = "*.csv"
    cutoff = 10000
    min_G = 0.0
    max_G = 10.0

    pattern = os.path.join(data_dir, pattern_glob)
    files = sorted(glob.glob(pattern))
    if not files:
        print("No CSV files found.")
        return

    print("Using data from:")
    for f in files:
        print("  ", f)

    all_vals = []
    trace_count = 0

    for path in files:
        df = pd.read_csv(path, header=None)
        df = df.iloc[:cutoff, :]

        # Flatten and convert to float
        arr = pd.to_numeric(df.values.reshape(-1), errors="coerce")

        # Absolute physical range
        arr = arr[(arr >= min_G) & (arr <= max_G)]

        if arr.size > 0:
            all_vals.append(arr)
            trace_count += df.shape[1]

    if not all_vals:
        print("No valid data found.")
        return

    all_vals = np.concatenate(all_vals)

    # -------- Apply histogram window -------
    windowed = all_vals[(all_vals >= args.xmin) & (all_vals <= args.xmax)]

    print(f"\nTotal traces: {trace_count}")
    print(f"Points in histogram window [{args.xmin}, {args.xmax}]: {windowed.size}")

    # -------- Plot histogram ----------
    plt.figure(figsize=(8, 5))
    plt.hist(
        windowed,
        bins=args.bins,
        range=(args.xmin, args.xmax),
        histtype="stepfilled",
        alpha=0.8,
        color="royalblue"
    )

    plt.xlabel(r"Conductance $G$ ($G_0$)")
    plt.ylabel("Counts")
    plt.title(f"Conductance Histogram  (N_traces={trace_count})")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()

    plt.show()


if __name__ == "__main__":
    main()
