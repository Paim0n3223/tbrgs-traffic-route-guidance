import folium
import requests
from pathlib import Path

ROUTE_COLORS        = ["#0066FF", "#FF2222", "#00BB00", "#9933FF", "#FF8800"]
ROUTE_SHADOW_COLORS = ["#003399", "#991111", "#006600", "#551188", "#994400"]

OSRM_URL = "http://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}?overview=full&geometries=geojson"


_osrm_cache = {}


def _road_segment(lat1, lon1, lat2, lon2):
    """
    Trả về danh sách [lat, lon] theo đường thật (OSRM).
    Nếu OSRM thất bại, fallback về đường thẳng.
    """
    key = (round(lat1, 5), round(lon1, 5), round(lat2, 5), round(lon2, 5))
    if key in _osrm_cache:
        return _osrm_cache[key]
    try:
        url = OSRM_URL.format(lon1=lon1, lat1=lat1, lon2=lon2, lat2=lat2)
        resp = requests.get(url, timeout=5)
        data = resp.json()
        coords = data["routes"][0]["geometry"]["coordinates"]  # [[lon, lat], ...]
        result = [[c[1], c[0]] for c in coords]                # đổi thành [lat, lon]
    except Exception:
        result = [[lat1, lon1], [lat2, lon2]]                  # fallback thẳng
    _osrm_cache[key] = result
    return result                   # fallback thẳng


def _road_path(path, coords):
    """
    Ghép tất cả đoạn đường thật cho cả route, tránh trùng điểm nối.
    """
    full = []
    for i in range(len(path) - 1):
        a, b = path[i], path[i + 1]
        if a not in coords or b not in coords:
            continue
        lat1, lon1 = float(coords[a][0]), float(coords[a][1])
        lat2, lon2 = float(coords[b][0]), float(coords[b][1])
        segment = _road_segment(lat1, lon1, lat2, lon2)
        if full:
            segment = segment[1:]   # bỏ điểm đầu trùng với điểm cuối trước
        full.extend(segment)
    return full


def build_map(routes, locs, coords, origin, destination):
    """
    Tạo bản đồ folium với các routes được vẽ lên.

    Args:
        routes     : List of (path, total_sec) từ route_finder
        locs       : {scats_id: location_str}
        coords     : {scats_id: (lat, lon)}
        origin     : SCATS site number (int)
        destination: SCATS site number (int)

    Returns:
        folium.Map object
    """
    # ── Center map tại trung điểm O và D ─────────────────
    lat1, lon1 = coords[origin]
    lat2, lon2 = coords[destination]
    center_lat = (float(lat1) + float(lat2)) / 2
    center_lon = (float(lon1) + float(lon2)) / 2

    m = folium.Map(location=[center_lat, center_lon], zoom_start=14)

    # ── Vẽ tất cả SCATS sites (marker nhỏ) ───────────────
    for site, (lat, lon) in coords.items():
        is_origin = (site == origin)
        is_dest   = (site == destination)

        if is_origin or is_dest:
            continue  # vẽ riêng bên dưới

        folium.CircleMarker(
            location=[float(lat), float(lon)],
            radius=5,
            color="gray",
            fill=True,
            fill_color="white",
            fill_opacity=0.8,
            tooltip=f"Site {site}: {locs.get(site, '')}",
        ).add_to(m)

    # ── Vẽ các routes ─────────────────────────────────────
    for i, (path, total_sec) in enumerate(routes):
        color        = ROUTE_COLORS[i % len(ROUTE_COLORS)]
        shadow_color = ROUTE_SHADOW_COLORS[i % len(ROUTE_SHADOW_COLORS)]
        mins         = total_sec / 60
        tooltip      = f"Route {i+1}: {mins:.2f} min"
        is_best      = (i == 0)

        # Lấy tọa độ theo đường thật (OSRM), fallback thẳng nếu lỗi
        route_coords = _road_path(path, coords)

        weight  = 10 if is_best else 5
        opacity = 1.0 if is_best else 0.75

        # Lớp shadow (viền ngoài tối) để tạo hiệu ứng nổi bật
        folium.PolyLine(
            locations=route_coords,
            color=shadow_color,
            weight=weight + 4,
            opacity=opacity * 0.45,
            tooltip=tooltip,
        ).add_to(m)

        # Lớp chính
        folium.PolyLine(
            locations=route_coords,
            color=color,
            weight=weight,
            opacity=opacity,
            tooltip=tooltip,
        ).add_to(m)

        # Đánh số thứ tự route tại điểm giữa
        mid_idx = len(route_coords) // 2
        if route_coords:
            label_size  = "14px" if is_best else "12px"
            bg_color    = color
            folium.Marker(
                location=route_coords[mid_idx],
                icon=folium.DivIcon(
                    html=(
                        f'<div style="'
                        f'font-size:{label_size};font-weight:bold;color:white;'
                        f'background:{bg_color};border:2px solid white;'
                        f'border-radius:50%;width:24px;height:24px;'
                        f'display:flex;align-items:center;justify-content:center;'
                        f'box-shadow:1px 1px 4px rgba(0,0,0,0.6);'
                        f'">R{i+1}</div>'
                    ),
                    icon_size=(28, 28),
                    icon_anchor=(14, 14),
                ),
            ).add_to(m)

    # ── Marker Origin ─────────────────────────────────────
    folium.Marker(
        location=[float(lat1), float(lon1)],
        tooltip=f"Origin — Site {origin}: {locs.get(origin, '')}",
        icon=folium.Icon(color="green", icon="play", prefix="fa"),
    ).add_to(m)

    # ── Marker Destination ────────────────────────────────
    folium.Marker(
        location=[float(lat2), float(lon2)],
        tooltip=f"Destination — Site {destination}: {locs.get(destination, '')}",
        icon=folium.Icon(color="red", icon="flag", prefix="fa"),
    ).add_to(m)

    # ── Legend ────────────────────────────────────────────
    legend_html = _build_legend(routes, origin, destination, locs)
    m.get_root().html.add_child(folium.Element(legend_html))

    return m


def _build_legend(routes, origin, destination, locs):
    """Tạo legend HTML hiển thị góc dưới phải bản đồ."""
    rows = ""
    for i, (path, total_sec) in enumerate(routes):
        color = ROUTE_COLORS[i % len(ROUTE_COLORS)]
        mins  = total_sec / 60
        hops  = len(path) - 1
        rows += f"""
        <tr>
            <td><span style="color:{color}; font-weight:bold; font-size:{'13px' if i==0 else '12px'};">Route {i+1}{'  ★' if i==0 else ''}</span></td>
            <td style="padding-left:10px;">{mins:.2f} min</td>
            <td style="padding-left:10px;">{hops} hops</td>
            <td style="padding-left:10px;">{"  →  ".join(str(s) for s in path)}</td>
        </tr>"""

    origin_name = locs.get(origin, str(origin))
    dest_name   = locs.get(destination, str(destination))

    return f"""
    <div style="
        position: fixed;
        bottom: 30px; right: 10px;
        background-color: white;
        border: 2px solid gray;
        border-radius: 8px;
        padding: 12px 16px;
        font-size: 12px;
        font-family: Arial, sans-serif;
        z-index: 9999;
        max-width: 600px;
        box-shadow: 2px 2px 6px rgba(0,0,0,0.3);
    ">
        <b>TBRGS Route Results</b><br>
        <span style="color:green;">⬤</span> Origin: {origin} — {origin_name}<br>
        <span style="color:red;">⬤</span> Destination: {destination} — {dest_name}<br>
        <br>
        <table>
            <tr>
                <th>Route</th>
                <th style="padding-left:10px;">Time</th>
                <th style="padding-left:10px;">Hops</th>
                <th style="padding-left:10px;">Path</th>
            </tr>
            {rows}
        </table>
    </div>
    """


def save_map(m, origin, destination, output_dir=None):
    """
    Lưu map ra file HTML.

    Returns:
        output_path (Path)
    """
    if output_dir is None:
        output_dir = Path(__file__).parent

    output_path = Path(output_dir) / f"route_{origin}_to_{destination}.html"
    m.save(str(output_path))
    return output_path