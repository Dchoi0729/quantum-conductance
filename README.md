# Quantum Conductance Lab Scripts

Small set of scripts to clean quantum-conductance CSVs, find good plateaus, plot single traces, and build histograms.

## 1) Setup
- Install Python 3 (3.9+ recommended).
- Create and activate a virtual environment:
  ```bash
  python -m venv venv
  source venv/bin/activate  # Windows: venv\Scripts\activate
  ```
- Install dependencies:
  ```bash
  pip install pandas numpy matplotlib
  ```

## 2) Data assumptions
- Place your CSV files in the `data/` folder. Sample data from our experiments are included.
- Files are typically numbered (e.g., `0.csv`, `1.csv`, `2.csv`, …).
- Each file is an IGOR PullOutConductanceBlock file (which you can copy and paste from tha lab computer into google sheets/excel then export as csv):
  - No header row, each row corresponds to a conductance value
  - Each column is one trace.
  - 10,000 valid rows per column (the IGOR script should produce this many).

## 3) Running the scripts

### a) Find top plateau-like traces
Shows the best traces across all CSVs and plots them with an Igor-style x axis.
```bash
python traces.py --top 5 --columns_per_nm 2000
```
- `--top`: how many best traces to plot.
- `--columns_per_nm`: columns per nanometer for the x axis.
  - Compute it as `10000 / excursion_length_nm` (since traces are ~10,000 rows).  
    Example: for a 5 nm excursion, use `--columns_per_nm 2000`.

### b) Build a conductance histogram
```bash
python histogram.py --xmin 0.5 --xmax 4.5 --bins 450
```
- `--xmin` / `--xmax`: conductance window to display.
- `--bins`: number of histogram bins (resolution).
