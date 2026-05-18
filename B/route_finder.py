import sys
import heapq
from pathlib import Path
from datetime import datetime
from math import radians, sin, cos, sqrt, atan2

# Import Part A
sys.path.append(str(Path(__file__).parent.parent / "A"))
from search import AStarSearch, UCSSearch

from graph_builder import load_graph
from travel_time import compute_travel_time
from predictor import predict_volume


# ── Build weighted edges (travel time) ───────────────────
def build_timed_edges(edges, coords, dt, model_name, locs):
    """Chuyển edges (km) → edges (giây) dùng predicted volume."""
    timed_edges = {}
    for site, neighbors in edges.items():
        timed_edges[site] = {}
        lat1, lon1 = coords[site]
        location   = locs[site]
        try:
            volume = predict_volume(int(site), location, dt, model_name)
        except Exception:
            volume = 30.0  # fallback
        for neighbor, dist_km in neighbors.items():
            lat2, lon2 = coords[neighbor]
            tt = compute_travel_time(lat1, lon1, lat2, lon2, volume)
            timed_edges[site][neighbor] = tt
    return timed_edges

    try:
        volume = predict_volume(int(site), location, dt, model_name)
        print(f"  Site {site}: volume={volume:.1f}")
    except Exception:
        volume = 30.0


# ── Wrapper gọi Part A search ─────────────────────────────
def _shortest_path(edges_int, nodes_coords, src, dst,
                   forbidden_nodes=set(), forbidden_edges=set(),
                   algorithm="astar"):
    """
    Wrapper gọi AStarSearch hoặc UCSSearch từ Part A.
    Forbidden nodes/edges được lọc trước khi truyền vào Part A.
    """
    # Bước 1: Lọc forbidden nodes/edges
    filtered_edges = {}
    for u, neighbors in edges_int.items():
        if u in forbidden_nodes:
            continue
        filtered_edges[u] = {}
        for v, w in neighbors.items():
            if v in forbidden_nodes:
                continue
            if (u, v) in forbidden_edges:
                continue
            filtered_edges[u][v] = w

    # Bước 2: Convert int → str (Part A dùng string keys)
    str_edges = {
        str(u): {str(v): w for v, w in nbrs.items()}
        for u, nbrs in filtered_edges.items()
    }
    str_nodes = {
        str(s): list(c) for s, c in nodes_coords.items()
    }
    str_src = str(src)
    str_dst = str(dst)

    # Bước 3: Gọi thuật toán từ Part A
    if algorithm == "astar":
        searcher = AStarSearch(str_nodes, str_edges, str_src, [str_dst])
    else:
        searcher = UCSSearch(str_nodes, str_edges, str_src, [str_dst])

    path_str, _ = searcher.search()

    if not path_str:
        return None, float("inf")

    # Bước 4: Convert path str → int, tính cost thực từ timed_edges
    path_int = [int(p) for p in path_str]
    cost = sum(
        edges_int[path_int[i]][path_int[i + 1]]
        for i in range(len(path_int) - 1)
    )
    return path_int, cost


# ── Yen's K-Shortest Paths ────────────────────────────────
def yen_k_shortest(nodes, timed_edges, origin, destination,
                   K=5, algorithm="astar"):
    """
    Tìm top-K shortest paths dùng Yen's Algorithm.
    Base search: AStarSearch hoặc UCSSearch từ Part A.

    Args:
        nodes      : {site: [lat, lon]}
        timed_edges: {site: {neighbor: travel_time_sec}}
        origin     : int
        destination: int
        K          : số routes tối đa
        algorithm  : "astar" | "ucs"
    """
    # Convert tất cả sang int + float (tránh np.float64)
    edges_int = {
        int(s): {int(n): float(w) for n, w in nbrs.items()}
        for s, nbrs in timed_edges.items()
    }
    nodes_coords = {
        int(s): (float(c[0]), float(c[1])) for s, c in nodes.items()
    }

    origin      = int(origin)
    destination = int(destination)

    # ── Path đầu tiên ────────────────────────────────────
    first_path, first_cost = _shortest_path(
        edges_int, nodes_coords,
        origin, destination,
        algorithm=algorithm
    )
    if first_path is None:
        return []

    A_paths = [(first_path, first_cost)]  # confirmed k-shortest paths
    B_heap  = []                          # candidate paths

    # ── Yen's main loop ───────────────────────────────────
    for k in range(1, K):
        prev_path, _ = A_paths[k - 1]

        for i in range(len(prev_path) - 1):
            spur_node = prev_path[i]
            root_path = prev_path[:i + 1]
            root_cost = sum(
                edges_int[root_path[j]][root_path[j + 1]]
                for j in range(len(root_path) - 1)
            )

            forbidden_edges = set()
            forbidden_nodes = set(root_path[:-1])  # trừ spur_node

            # Loại edges đã dùng bởi paths có cùng root
            for path_j, _ in A_paths:
                if len(path_j) > i and path_j[:i + 1] == root_path:
                    forbidden_edges.add((path_j[i], path_j[i + 1]))

            spur_path, spur_cost = _shortest_path(
                edges_int, nodes_coords,
                spur_node, destination,
                forbidden_nodes=forbidden_nodes,
                forbidden_edges=forbidden_edges,
                algorithm=algorithm
            )

            if spur_path is not None:
                total_path = root_path[:-1] + spur_path
                total_cost = root_cost + spur_cost
                entry = (total_cost, total_path)
                if entry not in B_heap:
                    heapq.heappush(B_heap, entry)

        if not B_heap:
            break

        best_cost, best_path = heapq.heappop(B_heap)
        A_paths.append((best_path, best_cost))

    return A_paths


# ── Main entry point ──────────────────────────────────────
def find_routes(origin, destination, dt, model_name,
                algorithm="astar", k=5):
    """
    Tìm top-K routes từ origin → destination.

    Args:
        origin      : SCATS site number (int)
        destination : SCATS site number (int)
        dt          : datetime object
        model_name  : "lstm" | "gru" | "transformer"
        algorithm   : "astar" | "ucs"
        k           : số routes tối đa (mặc định 5)

    Returns:
        routes: List of (path, total_time_sec)
        locs  : {scats_id: location_str}
    """
    if algorithm not in ("astar", "ucs"):
        raise ValueError(f"Algorithm '{algorithm}' không hợp lệ. Chọn: astar | ucs")

    nodes, edges, coords, locs = load_graph()

    if origin not in nodes:
        raise ValueError(f"Origin {origin} không tồn tại trong graph")
    if destination not in nodes:
        raise ValueError(f"Destination {destination} không tồn tại trong graph")

    print(f"[route_finder] Predicting traffic (model={model_name})...")
    timed_edges = build_timed_edges(edges, coords, dt, model_name, locs)

    print(f"[route_finder] Running Yen's K-Shortest (algo={algorithm.upper()}, K={k})...")
    routes = yen_k_shortest(
        nodes, timed_edges, origin, destination,
        K=k, algorithm=algorithm
    )
    return routes, locs


# ── Quick test ────────────────────────────────────────────
if __name__ == "__main__":
    origin      = 2000
    destination = 4043
    dt          = datetime(2006, 10, 15, 8, 0)
    model_name  = "lstm"
    algorithm   = "astar"

    routes, locs = find_routes(
        origin, destination, dt, model_name,
        algorithm=algorithm, k=5
    )

    print(f"\n{'='*60}")
    print(f"Origin     : {origin} ({locs[origin]})")
    print(f"Destination: {destination} ({locs[destination]})")
    print(f"Datetime   : {dt}")
    print(f"Model      : {model_name.upper()}")
    print(f"Algorithm  : {algorithm.upper()}")
    print(f"{'='*60}")

    if not routes:
        print("Không tìm được route nào!")
    else:
        for i, (path, total_sec) in enumerate(routes, 1):
            mins     = total_sec / 60
            path_str = " → ".join(str(s) for s in path)
            print(f"\nRoute {i}: {mins:.2f} min")
            print(f"  Path : {path_str}")
            print(f"  Stops: {len(path)} sites")