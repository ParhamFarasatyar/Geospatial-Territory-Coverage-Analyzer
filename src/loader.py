from shapely.geometry import Point
import geopandas as gpd
import json
from shapely.ops import transform
from geometry_utils import autodetect_point


def load_advances(path: str):
    gdf = gpd.read_file(path)
    if gdf is None:
        raise ValueError(f"gpd.read_file returned None for advances layer: {path}")
    if gdf.empty:
        return gdf
    
    if gdf.crs is None:
        gdf = gdf.set_crs(epsg=4326)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    
    def drop_z(geom):
        if geom is None:
            return None
        try:
            if geom.is_empty:
                return None
            if getattr(geom, "has_z", False):
                return transform(lambda x, y, z=None: (x, y), geom)
            return geom
        except Exception:
            return geom
    
    gdf["geometry"] = gdf.geometry.apply(drop_z)
    gdf = gdf[gdf["geometry"].notna()]
    
    return gdf


def load_points(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    
    if not isinstance(data, dict):
        raise ValueError("points.json must be a JSON object: {name: [lon, lat]} (lat/lon swap is auto-detected)")
    
    points = {}
    invalid = {}
    
    for name, coords in data.items():
        try:
            if (
                not isinstance(coords, (list, tuple)) or
                len(coords) != 2 or
                not all(isinstance(x, (int, float)) for x in coords)
            ):
                raise ValueError("expected [lat, lon] numeric array")
            
            points[name] = autodetect_point(coords)
        
        except Exception as e:
            invalid[name] = str(e)
    
    if invalid:
        print("[WARN] Invalid points:", invalid)
    
    return points, invalid


def load_admin_points(path: str):
    gdf = gpd.read_file(path)
    if gdf is None or gdf.empty:
        raise ValueError("admin layer is empty")
    
    if gdf.crs is None:
        gdf = gdf.set_crs(epsg=4326)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    
    if "admin_level" not in gdf.columns:
        raise ValueError("admin layer missing 'admin_level'")
    
    gdf = gdf[gdf["admin_level"] == 4].copy()
    if gdf.empty:
        raise ValueError("admin layer has no admin_level=4 features")
    
    if "adm4_name" in gdf.columns and gdf["adm4_name"].notna().any():
        gdf["name"] = gdf["adm4_name"]
    elif "name" in gdf.columns and gdf["name"].notna().any():
        gdf["name"] = gdf["name"]
    else:
        raise ValueError("admin layer has no usable city name field (adm4_name/name)")
    
    gdf = gdf[gdf["name"].notna()]
    gdf = gdf[gdf.geometry.type == "Point"]
    if gdf.empty:
        raise ValueError("admin layer has no Point geometries after filtering")
    
    gdf["admin_level"] = 4
    return gdf[["name", "admin_level", "geometry"]].reset_index(drop=True)


def load_admin_polygons(path: str):
    """
    Load ADM4 polygons (city boundaries) from GeoJSON.
    Expects admin4Name as display/name field. :contentReference[oaicite:4]{index=4}
    """
    gdf = gpd.read_file(path)
    
    if gdf.empty:
        raise ValueError("admin polygons layer is empty")
    
    if gdf.crs is None:
        gdf = gdf.set_crs(epsg=4326)
    elif gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(epsg=4326)
    
    if "admin4Name" in gdf.columns:
        gdf["name"] = gdf["admin4Name"]
    elif "a_4_1_eng" in gdf.columns:
        gdf["name"] = gdf["a_4_1_eng"]
    else:
        raise ValueError("No usable city name column found in admin polygons (expected admin4Name)")
    
    gdf = gdf[gdf["name"].notna()].copy()
    gdf["admin_level"] = 4
    
    return gdf[["name", "admin_level", "geometry"]].reset_index(drop=True)