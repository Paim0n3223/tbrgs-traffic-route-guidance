import math
from math import radians, sin, cos, sqrt, atan2


# ── Constants ────────────────────────────────────────────
SPEED_LIMIT_KMH   = 60.0   # km/h
INTERSECTION_DELAY = 30.0  # seconds per controlled intersection
CAPACITY_FLOW     = 1500.0 # vehicles/hour (turning point of parabola)
CAPACITY_SPEED    = 32.0   # km/h at capacity

# Quadratic coefficients: flow = A*speed^2 + B*speed
# A = -q / v^2 = -1500 / 32^2
# B = -2 * v * A = 93.75
A = -CAPACITY_FLOW / (CAPACITY_SPEED ** 2)   # -1.4648375
B = -2 * CAPACITY_SPEED * A                  # 93.75

# Flow threshold where speed hits the speed limit (60 km/h)
# flow = A*(60)^2 + B*(60)
FLOW_THRESHOLD = A * (SPEED_LIMIT_KMH ** 2) + B * SPEED_LIMIT_KMH  # ≈ 351 veh/hr


# ── Flow → Speed ─────────────────────────────────────────
def flow_to_speed(flow_per_hour: float) -> float:
    """
    Chuyển đổi traffic flow (veh/hr) → speed (km/h).

    Logic (theo PDF):
    - flow <= FLOW_THRESHOLD (~351)  → speed = 60 km/h (speed limit)
    - flow >  FLOW_THRESHOLD         → dùng nhánh đỏ (congested), nghiệm nhỏ hơn

    Công thức gốc: flow = A*speed^2 + B*speed
    Đảo ngược    : speed = (-B ± sqrt(B^2 + 4*A*flow)) / (2*A)
    """
    if flow_per_hour <= 0:
        return SPEED_LIMIT_KMH

    if flow_per_hour <= FLOW_THRESHOLD:
        return SPEED_LIMIT_KMH

    # Discriminant
    discriminant = B ** 2 + 4 * A * flow_per_hour
    if discriminant < 0:
        # Flow vượt quá capacity hoàn toàn → dùng tốc độ tối thiểu an toàn
        return CAPACITY_SPEED

    sqrt_disc = math.sqrt(discriminant)

    # Hai nghiệm
    speed_green = (-B + sqrt_disc) / (2 * A)  # nhánh xanh (trên capacity)
    speed_red   = (-B - sqrt_disc) / (2 * A)  # nhánh đỏ  (dưới capacity = congested)

    # Chọn nghiệm dương và nhỏ hơn (nhánh đỏ = congested)
    speed = speed_red if speed_red > 0 else speed_green
    return max(1.0, speed)  # tối thiểu 1 km/h để tránh chia cho 0


# ── Distance ─────────────────────────────────────────────
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Tính khoảng cách thực tế (km) giữa 2 tọa độ GPS bằng công thức Haversine.
    """
    R = 6371.0  # bán kính Trái Đất (km)

    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat / 2) ** 2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
    c = 2 * atan2(sqrt(a), sqrt(1 - a))

    return R * c


# ── Travel Time ───────────────────────────────────────────
def compute_travel_time(
    lat1: float, lon1: float,
    lat2: float, lon2: float,
    volume_15min: float
) -> float:
    """
    Tính travel time (giây) từ site A → site B.

    Args:
        lat1, lon1    : tọa độ site A (starting site)
        lat2, lon2    : tọa độ site B
        volume_15min  : predicted volume tại site A trong 15 phút

    Returns:
        travel_time (float) — giây
    """
    # Bước 1: volume 15 phút → flow veh/hr
    flow_per_hour = volume_15min * 4

    # Bước 2: flow → speed
    speed_kmh = flow_to_speed(flow_per_hour)

    # Bước 3: distance (km)
    distance_km = haversine_km(lat1, lon1, lat2, lon2)

    # Bước 4: travel time = distance / speed (giờ → giây)
    travel_time_sec = (distance_km / speed_kmh) * 3600

    # Bước 5: cộng thêm intersection delay tại site B
    travel_time_sec += INTERSECTION_DELAY

    return travel_time_sec


# ── Quick test ────────────────────────────────────────────
if __name__ == "__main__":
    # Test flow_to_speed
    print("=== Flow → Speed ===")
    for flow in [0, 100, 351, 500, 1000, 1500]:
        spd = flow_to_speed(flow)
        print(f"  flow={flow:5d} veh/hr → speed={spd:.2f} km/h")

    # Test travel time giữa 2 sites thực tế
    print("\n=== Travel Time Example ===")
    # Site 2000 (WARRIGAL_RD/TOORAK_RD) → Site 4043 (BURKE_RD/TOORAK_RD)
    lat1, lon1 = -37.82389, 145.03409
    lat2, lon2 = -37.84520, 145.01503
    volume = 50  # 50 xe / 15 phút

    tt = compute_travel_time(lat1, lon1, lat2, lon2, volume)
    dist = haversine_km(lat1, lon1, lat2, lon2)
    flow = volume * 4
    spd  = flow_to_speed(flow)
    print(f"  Distance : {dist:.3f} km")
    print(f"  Flow     : {flow} veh/hr")
    print(f"  Speed    : {spd:.2f} km/h")
    print(f"  Travel   : {tt:.1f} sec ({tt/60:.2f} min)")