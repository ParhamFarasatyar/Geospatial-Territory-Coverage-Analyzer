from shapely.geometry import Point


def build_union_polygon(gdf):
    if gdf.empty:
        raise ValueError("Advances GeoJSON contains no geometries")
    
    return gdf.geometry.union_all()


from shapely.geometry import Point

def autodetect_point(coords):
    a, b = coords
    
    if -90 <= a <= 90 and -180 <= b <= 180:
        return Point(b, a)
    
    if -90 <= b <= 90 and -180 <= a <= 180:
        return Point(a, b)
    
    raise ValueError("Cannot autodetect lat/lon order")