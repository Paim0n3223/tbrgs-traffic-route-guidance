import pandas as pd
import numpy as np
from pathlib import Path
from travel_time import haversine_km

SAVED_MODELS_DIR = Path(__file__).parent / "saved_models"

# ── Road → Sites mapping (từ phân tích tên location) ─────
ROAD_TO_SITES = {
    'BALWYN_RD':     [3127, 3180, 4057, 4063],
    'BARKERS_RD':    [3001, 3002],
    'BULLEEN_RD':    [2827, 4051],
    'BURKE_RD':      [2825, 3120, 4030, 4032, 4034, 4035, 4040, 4043],
    'BURWOOD_RD':    [4262, 4263, 4264, 4266],
    'CANTERBURY_RD': [3120, 3122, 3126, 3127],
    'DONCASTER_RD':  [3180, 4030, 4051],
    'GLENFERRIE_RD': [4264, 4270, 4324],
    'HIGH_ST':       [2846, 3001, 3662, 4321, 4335],
    'PRINCESS_ST':   [2820, 3662],
    'RIVERSDALE_RD': [3682, 3804, 4040, 4270, 4272],
    'TOORAK_RD':     [2000, 4043, 4273],
    'TOORONGA_RD':   [4272, 4273],
    'TRAFALGAR_RD':  [3804, 3812],
    'WARRIGAL_RD':   [970,  2000, 3126, 3682, 3685],
    'WHITEHORSE_RD': [4034, 4063],
}

# Proximity threshold (km) — dùng cho isolated sites
PROXIMITY_THRESHOLD_KM = 2.0

# Max distance cho shared road name
MAX_ROAD_DISTANCE_KM = 5.0

# Fix tọa độ sai cho một số sites
COORD_FIXES = {
    4266: (-37.8225, 145.0317),  # AUBURN_RD N of BURWOOD_RD — tọa độ gốc = (0,0)
}


def load_site_coords(df_clean: pd.DataFrame) -> dict:
    """
    Trích xuất tọa độ (lat, lon) cho mỗi SCATS site từ df_clean.

    Returns:
        coords: {scats_id (int): (lat, lon)}
    """
    coords = {}
    for scats_id, group in df_clean.groupby("SCATS Number"):
        lat = group["NB_LATITUDE"].iloc[0]
        lon = group["NB_LONGITUDE"].iloc[0]
        coords[int(scats_id)] = (lat, lon)
    return coords


def load_site_locations(df_clean: pd.DataFrame) -> dict:
    """
    Trích xuất location string cho mỗi SCATS site.

    Returns:
        locations: {scats_id (int): location_str}
    """
    locations = {}
    for scats_id, group in df_clean.groupby("SCATS Number"):
        locations[int(scats_id)] = group["Location"].iloc[0]
    return locations


def build_graph(df_clean: pd.DataFrame) -> tuple:
    """
    Xây dựng graph từ SCATS data.

    Strategy:
    1. Fix tọa độ sai
    2. Lọc sites có tọa độ không hợp lệ
    3. Nối các sites có chung tên đường (shared road name, distance <= 5km)
    4. Nối isolated sites với site gần nhất (proximity)

    Returns:
        nodes : {scats_id: [lat, lon]}   — dùng cho Part A search
        edges : {scats_id: {neighbor_id: distance_km}}
        coords: {scats_id: (lat, lon)}
        locs  : {scats_id: location_str}
    """
    coords = load_site_coords(df_clean)
    locs   = load_site_locations(df_clean)

    # ── Fix tọa độ sai ────────────────────────────────────
    for site, (lat, lon) in COORD_FIXES.items():
        if site in coords:
            coords[site] = (lat, lon)
            print(f"[graph_builder] Fixed coords for site {site}: ({lat}, {lon})")

    # ── Lọc sites có tọa độ không hợp lệ ─────────────────
    invalid = [
        s for s, (lat, lon) in coords.items()
        if not (-38.5 < float(lat) < -37.0 and 144.5 < float(lon) < 146.0)
    ]
    if invalid:
        print(f"[graph_builder] ⚠️  Bỏ {len(invalid)} sites có tọa độ không hợp lệ: {invalid}")
        for s in invalid:
            coords.pop(s)
            locs.pop(s, None)

    all_sites = set(coords.keys())

    # ── Bước 1: Nối theo shared road name ────────────────
    edges = {s: {} for s in all_sites}

    for road, site_list in ROAD_TO_SITES.items():
        valid = [s for s in site_list if s in all_sites]
        for i in range(len(valid)):
            for j in range(len(valid)):
                if i == j:
                    continue
                s1, s2 = valid[i], valid[j]
                dist = haversine_km(*coords[s1], *coords[s2])

                # Bỏ qua nếu quá xa
                if dist > MAX_ROAD_DISTANCE_KM:
                    continue

                if s2 not in edges[s1] or dist < edges[s1][s2]:
                    edges[s1][s2] = dist

    # ── Bước 2: Tìm isolated sites ────────────────────────
    isolated = [s for s in all_sites if len(edges[s]) == 0]

    if isolated:
        print(f"[graph_builder] Isolated sites: {isolated} → dùng proximity")
        for iso in isolated:
            lat1, lon1 = coords[iso]
            nearby = []
            for other in all_sites:
                if other == iso:
                    continue
                dist = haversine_km(lat1, lon1, *coords[other])
                if dist <= PROXIMITY_THRESHOLD_KM:
                    nearby.append((dist, other))

            if not nearby:
                nearest = min(
                    [(haversine_km(lat1, lon1, *coords[o]), o) for o in all_sites if o != iso]
                )
                nearby = [nearest]

            for dist, other in nearby:
                edges[iso][other]  = dist
                edges[other][iso]  = dist

    # ── Bước 3: Đảm bảo tất cả edges là bidirectional ────
    for s1 in list(edges.keys()):
        for s2, dist in list(edges[s1].items()):
            if s1 not in edges[s2]:
                edges[s2][s1] = dist

    # ── Bước 4: Format nodes cho Part A ──────────────────
    nodes = {s: list(coords[s]) for s in all_sites}

    # ── Summary ───────────────────────────────────────────
    total_edges = sum(len(v) for v in edges.values())
    print(f"[graph_builder] Nodes: {len(nodes)}")
    print(f"[graph_builder] Edges: {total_edges} (directed)")

    return nodes, edges, coords, locs


def load_graph() -> tuple:
    """
    Hàm tiện dùng: load df_clean và build graph luôn.

    Returns:
        nodes, edges, coords, locs
    """
    df_clean = pd.read_csv(SAVED_MODELS_DIR / "df_clean.csv")
    return build_graph(df_clean)


# ── Quick test ────────────────────────────────────────────
if __name__ == "__main__":
    nodes, edges, coords, locs = load_graph()

    print("\n=== Sample nodes ===")
    for site in list(nodes.keys())[:5]:
        print(f"  {site}: {locs[site]} @ {coords[site]}")

    print("\n=== Sample edges ===")
    for site in list(edges.keys())[:5]:
        neighbors = edges[site]
        print(f"  {site} → {dict(list(neighbors.items())[:3])}")