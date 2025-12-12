#!/usr/bin/env python3
"""
Scan multiple QC CSV files, clean each trace, and find the global top-N
conductance plateaus across all files.

Assumptions:
    - Each CSV has NO header (first row is data).
    - Each column is one trial.
    - Values are conductance-like (to be trimmed to [0, 10]).

Cleaning per column:
    1. Trim values outside [min_G, max_G] to NaN.
    2. Find all contiguous non-NaN segments.
    3. For each segment, keep only those whose max value >= start_threshold (e.g. 1 G0).
    4. Among these, keep only the longest such segment if length >= min_len; drop others.

Then:
    - Compute a plateau_score for each cleaned trace.
    - Pick the best N traces across ALL files.
    - Plot those traces with an Igor-style x axis (index / columns_per_nm).

Usage:
    python traces.py --top 5 --columns_per_nm 2000
"""

import argparse
import glob
import os

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ---------- Cleaning logic per column ----------

def clean_column(col,
                 min_G=0.0,
                 max_G=10.0,
                 start_threshold=1.0,
                 min_len=30):
    """
    Clean a single trial (one column).

    Steps:
      1. Coerce to float.
      2. Trim outside [min_G, max_G] to NaN.
      3. Find all contiguous non-NaN segments.
      4. Among segments whose max >= start_threshold, keep the longest
         (if its length >= min_len). Everything else -> NaN.
    """
    s = pd.to_numeric(col, errors="coerce")

    # 1–2: physical range trim
    s = s.where((s >= min_G) & (s <= max_G), np.nan)

    valid = (~s.isna()).values
    idx_valid = np.where(valid)[0]
    if len(idx_valid) == 0:
        return s * np.nan

    # Find contiguous groups in idx_valid
    breaks = np.where(np.diff(idx_valid) > 1)[0]
    starts = np.insert(idx_valid[breaks + 1], 0, idx_valid[0])
    ends   = np.append(idx_valid[breaks], idx_valid[-1])

    best_start = None
    best_end = None
    best_len = 0

    # Examine each segment
    for st, en in zip(starts, ends):
        seg = s.iloc[st:en + 1]
        seg_len = en - st + 1
        seg_max = np.nanmax(seg.values)

        # Segment must reach at least start_threshold (e.g. 1 G0)
        if seg_max < start_threshold:
            continue

        # Keep the longest qualifying segment
        if seg_len > best_len:
            best_len = seg_len
            best_start = st
            best_end = en

    # No qualifying segment
    if best_start is None or best_len < min_len:
        return s * np.nan

    # Keep only best segment
    out = s.copy()
    mask = np.ones(len(out), dtype=bool)
    mask[best_start:best_end + 1] = False   # False => keep
    out[mask] = np.nan

    return out


# ---------- Plateau scoring ----------

def plateau_score(series,
                  smooth_window=9,
                  diff_thresh=0.02,
                  min_val=0.3,
                  max_val=8.0,
                  height_weight=0.2):
    """
    Plateau score:
      - Identify all plateau segments (low slope, within [min_val, max_val]).
      - For each segment, compute length and mean height.
      - Score = sum_over_segments( length * (1 + height_weight * mean_height) ).
    """

    s = series.values.astype(float)
    s = s[~np.isnan(s)]
    if len(s) < smooth_window + 2:
        return 0.0

    # Moving-average smoothing
    kernel = np.ones(smooth_window) / smooth_window
    s_smooth = np.convolve(s, kernel, mode="valid")

    diff = np.abs(np.diff(s_smooth))
    vals = s_smooth[1:]  # align with diff

    plateau_mask = (diff < diff_thresh) & (vals >= min_val) & (vals <= max_val)

    if not plateau_mask.any():
        return 0.0

    # Find all contiguous plateau segments
    idx = np.where(plateau_mask)[0]
    breaks = np.where(np.diff(idx) > 1)[0]
    starts = np.insert(idx[breaks + 1], 0, idx[0])
    ends   = np.append(idx[breaks], idx[-1])

    score = 0.0
    for st, en in zip(starts, ends):
        seg_vals = vals[st:en + 1]
        length = len(seg_vals)
        mean_h = np.mean(seg_vals)
        # weight slightly by height so e.g. 1–3 G₀ plateaus get more credit
        score += length * (1.0 + height_weight * mean_h)

    return float(score)


# ---------- Main script ----------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top", "-n", type=int, required=True,
                        help="Number of best traces to plot.")
    parser.add_argument("--columns_per_nm", type=float, required=True,
                        help="Columns per nm for Igor-style axis.")
    args = parser.parse_args()

    # Fixed parameters to keep CLI simple
    data_dir = "data"
    pattern_glob = "*.csv"
    cutoff = 10000
    min_G = 0.0
    max_G = 10.0
    start_threshold = 1.0
    min_len = 30

    # Find all CSV files matching pattern (any number, not assumed 10)
    pattern = os.path.join(data_dir, pattern_glob)
    files = sorted(glob.glob(pattern))
    if not files:
        print(f"No CSV files found matching {pattern}")
        return

    print("Scanning files:")
    for f in files:
        print("  ", f)

    candidates = []  # list of dicts with file, col, score

    # Pass 1: compute scores for all traces across all files
    for path in files:
        df_raw = pd.read_csv(path, header=None)
        df_raw = df_raw.iloc[:cutoff, :]   # truncate if longer

        for col in df_raw.columns:
            cleaned = clean_column(
                df_raw[col],
                min_G=min_G,
                max_G=max_G,
                start_threshold=start_threshold,
                min_len=min_len,
            )

            if cleaned.notna().sum() == 0:
                continue  # nothing usable

            score = plateau_score(cleaned)
            if score > 0:
                candidates.append({
                    "file": path,
                    "col": col,
                    "score": score
                })

    if not candidates:
        print("No plateau-like traces found.")
        return

    # Sort by score descending and pick top N
    candidates.sort(key=lambda x: x["score"], reverse=True)
    top_n = min(args.top, len(candidates))
    best = candidates[:top_n]

    print("\nTop plateau-like traces across all files:")
    for rank, c in enumerate(best, start=1):
        print(f"  Rank {rank}: file={os.path.basename(c['file'])}, "
              f"column={c['col']}, score={c['score']:.1f}")

    # Pass 2: re-load and plot the top-N traces, with proper nm scaling
    for rank, c in enumerate(best, start=1):
        path = c["file"]
        col = c["col"]

        df_raw = pd.read_csv(path, header=None)
        df_raw = df_raw.iloc[:cutoff, :]

        cleaned = clean_column(
            df_raw[col],
            min_G=min_G,
            max_G=max_G,
            start_threshold=start_threshold,
            min_len=min_len,
        )

        x_indices = cleaned.index.values.astype(float)
        x_nm_igor = x_indices / args.columns_per_nm
        plt.figure(figsize=(8, 4))
        plt.plot(x_nm_igor, cleaned.values, linewidth=1)
        plt.xlabel("Pull length (nm)")
        plt.ylabel(r"Conductance $G$ ($G_0$ units)")
        plt.title(f"Rank {rank}: {os.path.basename(path)} "
                  f"col {col} (score={c['score']:.1f})")
        plt.yticks(np.arange(0, 11, 1))
        plt.ylim(0, 10)
        plt.grid(axis="both", which="major", alpha=0.3)
        plt.tight_layout()

    plt.show()


if __name__ == "__main__":
    main()
