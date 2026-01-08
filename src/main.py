import argparse
import json
import sys
import geopandas as gpd

from loader import load_advances, load_points, load_admin_points, load_admin_polygons
from geometry_utils import build_union_polygon
from checker import (
    point_status_vs_union_proj,
    occupation_from_ratio,
    find_admin_polygon_by_point_proj,
    coverage_ratio_polygon_vs_union,
)
from fetch_layer import fetch_and_save


URL_24H = (
    "https://services5.arcgis.com/SaBe5HMtmnbqSWlu/arcgis/rest/services"
    "/Assessed_Russian_Gains_in_the_Past_24_Hours_view/FeatureServer/0/query"
)
URL_ASSESSED = (
    "https://services5.arcgis.com/SaBe5HMtmnbqSWlu/arcgis/rest/services"
    "/AssessedRussianAdvanceInUkraine_V2_view/FeatureServer/0/query"
)

URL_ADM4_POLY = (
    "https://services.arcgis.com/qovwaCdMoEzUUFzS/arcgis/rest/services"
    "/UKR_adm4_2022_07/FeatureServer/0/query"
)


def parse_args():
    p = argparse.ArgumentParser(description="ArcGIS CLI checker (no GUI)")
    
    p.add_argument("--fetch", action="store_true",
                help="Fetch latest layers from ArcGIS before running")
    
    p.add_argument("--assessed", default="./data/russian_assessed.geojson",
                help="Path to assessed (cumulative) GeoJSON")
    p.add_argument("--adv24h", default="./data/russian_advances_24h.geojson",
                help="Path to 24h advances GeoJSON (may be empty)")
    
    p.add_argument("--admin-points", default="./data/ukraine_adm4.geojson",
                help="Path to ADM points GeoJSON (optional/fallback)")
    
    p.add_argument("--admin-polygons", default="./data/ukr_adm4_polygons.geojson",
                help="Path to ADM4 polygons GeoJSON (downloaded from FeatureServer)")
    
    p.add_argument("--points", default="./data/points.json",
                help="Path to points.json for phase 1")
    p.add_argument("--cities", default="./data/cities.json",
                help="Path to cities.json for phase 2")
    
    p.add_argument("--phase", choices=["points", "cities", "all"], default="all",
                help="What to run: points, cities, or all (default: all)")
    
    p.add_argument("--fully-threshold", type=float, default=0.95,
                help="Coverage ratio threshold for fully occupied (default 0.95)")
    
    p.add_argument("--partial-threshold", type=float, default=0.01,
                help="Coverage ratio threshold for partially occupied (default 0.01)")
    
    p.add_argument("--debug", action="store_true", default=True,
                help="Print [DEBUG] coverage lines (default true)")
    p.add_argument("--no-debug", dest="debug", action="store_false",
                help="Disable debug lines")
    
    return p.parse_args()


def main():
    args = parse_args()
    
    try:
        if args.fetch:
            fetch_and_save(URL_24H, "./data/russian_advances_24h.geojson")
            fetch_and_save(URL_ASSESSED, "./data/russian_assessed.geojson")
            
            fetch_and_save(URL_ADM4_POLY, args.admin_polygons)
        
        gdf_assessed = load_advances(args.assessed)
        if gdf_assessed.empty:
            raise ValueError("assessed layer is empty")
        
        union_assessed = build_union_polygon(gdf_assessed)
        if union_assessed is None or union_assessed.is_empty:
            raise ValueError("assessed union is empty")
        
        union_24h = None
        try:
            gdf_24h = load_advances(args.adv24h)
            if not gdf_24h.empty:
                union_24h = build_union_polygon(gdf_24h)
        except Exception:
            union_24h = None
        
        union_assessed_proj = gpd.GeoSeries([union_assessed], crs=4326).to_crs(epsg=3857).iloc[0]
        union_24h_proj = None
        if union_24h is not None and not union_24h.is_empty:
            union_24h_proj = gpd.GeoSeries([union_24h], crs=4326).to_crs(epsg=3857).iloc[0]
        
        admin_poly = load_admin_polygons(args.admin_polygons)
        admin_poly_proj = admin_poly.to_crs(epsg=3857)
        
        try:
            _admin_points = load_admin_points(args.admin_points)
        except Exception:
            _admin_points = None
        
        if args.phase in ("points", "all"):
            points, _invalid = load_points(args.points)
            if not points:
                raise ValueError("no valid points provided")
            
            if union_24h_proj is None or union_24h_proj.is_empty:
                out_points = {k: False for k in points.keys()}
            else:
                out_points = {k: bool(point_status_vs_union_proj(pt, union_24h_proj) == "inside")
                            for k, pt in points.items()}
                
            if args.phase == "points":
                print(json.dumps(out_points, indent=2, ensure_ascii=False))
                return
            
            print("\n[POINT ASSESSMENT]")
            print(json.dumps(out_points, indent=2, ensure_ascii=False))
        
        if args.phase in ("cities", "all"):
            cities, _invalid = load_points(args.cities)
            if not cities:
                raise ValueError("no valid cities provided (cities.json)")
            
            out_cities = {}
            
            for key, city_point in cities.items():
                admin = find_admin_polygon_by_point_proj(city_point, admin_poly_proj)
                if not admin:
                    out_cities[key] = {"error": "city_not_found"}
                    continue
                
                city_name = admin["name"]
                city_polygon_proj = admin["geometry"]
                
                assessed_status = point_status_vs_union_proj(city_point, union_assessed_proj)
                if union_24h_proj is None or union_24h_proj.is_empty:
                    advance_status = "outside"
                else:
                    advance_status = point_status_vs_union_proj(city_point, union_24h_proj)
                
                assessed_ratio = coverage_ratio_polygon_vs_union(city_polygon_proj, union_assessed_proj)
                assessed_occupation = occupation_from_ratio(
                    assessed_ratio,
                    fully_threshold=args.fully_threshold,
                    partial_threshold=args.partial_threshold,
                )
                
                if union_24h_proj is None or union_24h_proj.is_empty:
                    advance_ratio = 0.0
                    advance_occupation = "free"
                else:
                    advance_ratio = coverage_ratio_polygon_vs_union(city_polygon_proj, union_24h_proj)
                    advance_occupation = occupation_from_ratio(
                        advance_ratio,
                        fully_threshold=args.fully_threshold,
                        partial_threshold=args.partial_threshold,
                    )
                
                if args.debug:
                    print(f"[DEBUG] {city_name} assessed coverage: {assessed_ratio*100:.2f}%")
                    if union_24h_proj is not None:
                        print(f"[DEBUG] {city_name} 24h coverage: {advance_ratio*100:.2f}%")
                
                is_fully_occupied = (
                    assessed_occupation == "fully_occupied"
                    or advance_occupation == "fully_occupied"
                    )
                out_cities[key] = is_fully_occupied
            
            print(json.dumps(out_cities, indent=2, ensure_ascii=False))
            return
    
    except Exception as e:
        print(f"[ERROR] {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()