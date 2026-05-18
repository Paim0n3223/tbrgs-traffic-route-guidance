# Traffic-Based Route Guidance System (TBRGS)

A comprehensive pathfinding and traffic prediction system developed for **COS30019 — Introduction to AI** at **Swinburne University of Technology** (Semester 1, 2025).

> **Group project.** This repository contains my individual contributions to the group codebase.

## My Contributions (Pham Ho Quang Dung)

- **ML Models** (`B/models.py`, `B/predictor.py`): LSTM, GRU, and Transformer architectures for traffic volume prediction using SCATS sensor data. Includes feature engineering with sin/cos time encodings and per-site scalers.
- **Yen's K-Shortest Paths** (`B/route_finder.py`): Implementation of Yen's algorithm on top of Part A's A\*/UCS to find the top-K alternative routes ranked by predicted travel time.
- **Folium Map Visualization** (`B/visualizer.py`): Interactive HTML maps showing all returned routes with colour-coded paths, site markers, and travel time labels.

## Project Overview

| Part | Description |
|------|-------------|
| **A** | Classic search algorithms: DFS, BFS, UCS, A\*, GBFS, IDA\* |
| **B** | Traffic-Based Route Guidance using ML-predicted travel times |

## Setup

```bash
conda create -n tbrgs python=3.12 -y
conda activate tbrgs
pip install -r requirements.txt
```

> **Note:** `B/saved_models/df_clean.csv` (87 MB) and `B/dataset/` are excluded from this repo due to size.
> The trained model weights (`.pth`) are included and sufficient to run the system.

## Usage

### Part A — Search Algorithms

```bash
# python A/main.py <input_file> <method>
# Methods: dfs | bfs | ucs | astar | gbfs | idastar

python A/main.py A/testcase1.txt astar
```

### Part B — Traffic Route Guidance

```bash
# python B/main.py <origin> <destination> "<YYYY-MM-DD HH:MM>" <model> [--algorithm astar|ucs] [--top K]
# Models: lstm | gru | transformer

python B/main.py 2000 4043 "2006-10-15 08:00" lstm
python B/main.py 2000 4043 "2006-10-15 08:00" gru --algorithm ucs --top 3
```

## Project Structure

```
.
├── A/                        # Part A: Search Algorithms
│   ├── search.py             # DFS, BFS, UCS, A*, GBFS, IDA*
│   ├── priority_queue.py     # Generic min-heap wrapper
│   ├── input.py              # Input parser
│   ├── main.py               # CLI entry point
│   └── testcase*.txt         # Test cases
├── B/                        # Part B: TBRGS
│   ├── models.py             # LSTM / GRU / Transformer architectures
│   ├── predictor.py          # Traffic volume prediction
│   ├── route_finder.py       # Yen's K-shortest + A*/UCS integration
│   ├── graph_builder.py      # SCATS road network graph
│   ├── travel_time.py        # Haversine distance + flow-to-speed model
│   ├── visualizer.py         # Folium interactive map output
│   ├── main.py               # CLI entry point
│   ├── data_and_models.ipynb # ML training pipeline
│   └── saved_models/         # Trained weights (*.pth, artifacts.pkl)
└── requirements.txt
```

## Dependencies

```
pandas, numpy, torch, scikit-learn, folium, matplotlib, seaborn, xlrd
```
