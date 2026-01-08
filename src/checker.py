import geopandas as gpd


def check_point_against_union_proj(point_4326, union_3857):
    """
    Returns True if point is inside union (both in meters CRS 3857).
    point_4326: shapely Point (EPSG:4326)
    union_3857: shapely (EPSG:3857)
    """
    pt_3857 = gpd.GeoSeries([point_4326], crs=4326).to_crs(epsg=3857).iloc[0]
    return union_3857.contains(pt_3857)


def find_admin_by_point_proj(point_4326, admin_points_proj, max_dist_m=50000):
    """
    admin_points_proj: GeoDataFrame in EPSG:3857 with POINT geometries and columns: name, admin_level, geometry
    point_4326: shapely Point in EPSG:4326
    """
    if admin_points_proj is None or admin_points_proj.empty:
        return None
    
    pt_proj = gpd.GeoSeries([point_4326], crs=4326).to_crs(epsg=3857).iloc[0]
    
    gdf = admin_points_proj.copy()
    gdf["dist_m"] = gdf.geometry.distance(pt_proj)
    gdf = gdf.sort_values("dist_m")
    
    if float(gdf.iloc[0]["dist_m"]) > max_dist_m:
        return None
    
    row = gdf.iloc[0]
    return {
        "name": row.get("name"),
        "admin_level": int(row.get("admin_level", 4)),
        "distance_m": round(float(row["dist_m"]), 1),
        "geometry": row.geometry  # POINT (EPSG:3857)
    }


def coverage_ratio_pointbuffer_vs_union(point_proj, union_proj, radius_m=5000):
    """
    point_proj: shapely Point in EPSG:3857
    union_proj: shapely Polygon/MultiPolygon in EPSG:3857
    """
    if point_proj is None or union_proj is None or union_proj.is_empty:
        return 0.0
    
    buf = point_proj.buffer(radius_m)
    if buf.is_empty or buf.area == 0:
        return 0.0
    
    inter = buf.intersection(union_proj)
    inter_area = 0.0 if inter.is_empty else inter.area
    return inter_area / buf.area


def find_nearest_admin(point, admin_gdf, max_dist_m=50000):
    """
    Works with admin POINT dataset (cities/villages centroids).
    Finds nearest ADM4 point by distance (EPSG:3857).
    """
    if admin_gdf is None or admin_gdf.empty:
        return None
    
    gdf = admin_gdf.to_crs(epsg=3857).copy()
    pt = gpd.GeoSeries([point], crs=4326).to_crs(epsg=3857).iloc[0]
    
    gdf["dist_m"] = gdf.geometry.distance(pt)
    gdf = gdf.sort_values("dist_m")
    
    if gdf.iloc[0]["dist_m"] > max_dist_m:
        return None
    
    row = gdf.iloc[0]
    return {
        "name": row["name"],
        "admin_level": int(row["admin_level"]),
        "match_type": "nearest_point",
        "distance_m": round(float(row["dist_m"]), 1),
        "geometry": row.geometry  # POINT
    }


def point_status_vs_union_proj(pt_4326, union_proj_3857, border_m=200):
    pt = gpd.GeoSeries([pt_4326], crs=4326).to_crs(epsg=3857).iloc[0]
    
    if union_proj_3857.contains(pt):
        return "inside"
    dist = pt.distance(union_proj_3857)
    
    return "outside"


def occupation_from_ratio(ratio, fully_threshold=0.99, partial_threshold=0.01):
    if ratio >= fully_threshold:
        return "fully_occupied"
    if ratio > partial_threshold:
        return "partially_occupied"
    return "free"


def find_admin_polygon_by_point_proj(city_point_wgs84, admin_poly_proj: gpd.GeoDataFrame):
    """
    Find city polygon containing the point (preferred).
    If none contains, return nearest polygon (fallback).
    admin_poly_proj must be EPSG:3857.
    """
    pt = gpd.GeoSeries([city_point_wgs84], crs=4326).to_crs(epsg=3857).iloc[0]
    
    try:
        idxs = list(admin_poly_proj.sindex.query(pt, predicate="intersects"))
        if idxs:
            cand = admin_poly_proj.iloc[idxs]
            inside = cand[cand.geometry.contains(pt)]
            if not inside.empty:
                row = inside.iloc[0]
                return {"name": row["name"], "geometry": row.geometry}
    except Exception:
        pass
    
    admin_poly_proj = admin_poly_proj.copy()
    admin_poly_proj["dist_m"] = admin_poly_proj.geometry.distance(pt)
    row = admin_poly_proj.sort_values("dist_m").iloc[0]
    return {"name": row["name"], "geometry": row.geometry}


def coverage_ratio_polygon_vs_union(admin_polygon_proj, union_proj):
    """
    ratio = area(intersection) / area(polygon)
    Both inputs must be in a projected CRS (EPSG:3857).
    """
    area = admin_polygon_proj.area
    if area == 0:
        return 0.0
    
    inter = admin_polygon_proj.intersection(union_proj)
    if inter.is_empty:
        return 0.0
    
    return float(inter.area / area)