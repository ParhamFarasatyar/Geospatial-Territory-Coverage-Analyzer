import json
import requests


def fetch_and_save(url: str, out_path: str, where: str = "1=1", out_fields: str = "*", page_size: int = 1000):
    """
    Fetch ArcGIS FeatureServer layer as GeoJSON with pagination.
    Many ArcGIS services cap max record count (here 1000). :contentReference[oaicite:2]{index=2}
    """
    
    features = []
    offset = 0
    
    while True:
        params = {
            "where": where,
            "outFields": out_fields,
            "f": "geojson",
            "returnGeometry": "true",
            "resultOffset": offset,
            "resultRecordCount": page_size,
        }
        
        r = requests.get(url, params=params, timeout=120)
        r.raise_for_status()
        
        data = r.json()
        batch = data.get("features", [])
        features.extend(batch)
        
        if len(batch) < page_size:
            if "error" in data:
                raise RuntimeError(f"ArcGIS error: {data['error']}")
            break
        
        offset += page_size
    
    out = {"type": "FeatureCollection", "features": features}
    
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)