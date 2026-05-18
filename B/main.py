import sys
import argparse
from datetime import datetime

from route_finder import find_routes
from visualizer import build_map, save_map
from graph_builder import load_graph


def parse_args():
    parser = argparse.ArgumentParser(
        prog="TBRGS",
        description="Traffic-Based Route Guidance System — COS30019 Assignment 2B"
    )
    parser.add_argument("origin",      type=int,   help="SCATS site number (origin)")
    parser.add_argument("destination", type=int,   help="SCATS site number (destination)")
    parser.add_argument("datetime",    type=str,   help="Datetime string, format: YYYY-MM-DD HH:MM")
    parser.add_argument("model",       type=str,   help="ML model: lstm | gru | transformer")
    parser.add_argument(
        "--algorithm", "-a",
        type=str, default="astar",
        choices=["astar", "ucs"],
        help="Search algorithm: astar | ucs (default: astar)"
    )
    parser.add_argument(
        "--top", "-k",
        type=int, default=5,
        help="Number of routes to return (default: 5)"
    )
    return parser.parse_args()


def print_results(origin, destination, dt, model_name, algorithm, routes, locs):
    print()
    print("=" * 65)
    print(f"  TBRGS — Traffic-Based Route Guidance System")
    print("=" * 65)
    print(f"  Origin      : {origin} ({locs.get(origin, '?')})")
    print(f"  Destination : {destination} ({locs.get(destination, '?')})")
    print(f"  Datetime    : {dt.strftime('%Y-%m-%d %H:%M')}")
    print(f"  Model       : {model_name.upper()}")
    print(f"  Algorithm   : {algorithm.upper()}")
    print("=" * 65)

    if not routes:
        print("\n  ❌ No route found between the two sites.")
        print("=" * 65)
        return

    print(f"\n  Found {len(routes)} route(s):\n")
    for i, (path, total_sec) in enumerate(routes, 1):
        mins     = total_sec / 60
        path_str = " → ".join(str(s) for s in path)
        hops     = len(path) - 1
        print(f"  Route {i}: {mins:.2f} min  ({hops} hop{'s' if hops > 1 else ''})")
        print(f"    Path : {path_str}")

    print()
    print("=" * 65)


def main():
    args = parse_args()

    # Parse datetime
    try:
        dt = datetime.strptime(args.datetime, "%Y-%m-%d %H:%M")
    except ValueError:
        print(f"[ERROR] Invalid datetime format: '{args.datetime}'")
        print("        Expected format: YYYY-MM-DD HH:MM  (e.g. 2006-10-15 08:00)")
        sys.exit(1)

    # Validate model
    valid_models = ("lstm", "gru", "transformer")
    if args.model.lower() not in valid_models:
        print(f"[ERROR] Invalid model: '{args.model}'")
        print(f"        Choose from: {' | '.join(valid_models)}")
        sys.exit(1)

    # Run
    try:
        routes, locs = find_routes(
            origin      = args.origin,
            destination = args.destination,
            dt          = dt,
            model_name  = args.model.lower(),
            algorithm   = args.algorithm,
            k           = args.top
        )
    except ValueError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

    print_results(
        args.origin, args.destination,
        dt, args.model, args.algorithm,
        routes, locs
    )

    if routes:
        _, _, coords, _ = load_graph()
        m = build_map(routes, locs, coords, args.origin, args.destination)
        output_path = save_map(m, args.origin, args.destination)
        print(f"\n  Map saved: {output_path}")
        print("=" * 65)


if __name__ == "__main__":
    main()