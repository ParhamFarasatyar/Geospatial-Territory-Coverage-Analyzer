# Geospatial Territory Coverage Analyzer (CLI)

A Python-based GIS tool that evaluates wether a city or region is fully covered by specefic geospatial control layers.

The project is designed as command-line utility and leverages GeoPandas, Shapely and ArcGIS Feature Services.

---

## Key Features

- Automatic fetching of public ArcGIS FeatureServer layers
- CRS-safe spatial operations (EPSG:4326 --> EPSG:3857)
- City-level coverage estimation using buffered point geometry
- Binary output (fully covered / not fully covered)
- Debug-friendly CLI interface

---

## Example Use Case

```bash
python src/main.py --phase cities --cities data/points.sample.json --fetch
```

## Output

```bash
{
    "sample_test_1": False,
    "sample_test_2": False,
    "sample_test_3": True
}
```

## Data Sources

This project uses publicly available ArcGIS FeatureServer endpoints.
No proprietary or private datasets are included.

## Disclaimer

This Repository is published for technical demonstration purposes only.
All data sources are public and used without modification.

---