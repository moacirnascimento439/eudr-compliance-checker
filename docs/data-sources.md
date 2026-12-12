# Reference data sources

The checker is dataset-agnostic: any polygon layer with a detection date or year can be loaded. For Brazil, two public sources fit well:

| Source | Coverage | Where |
|---|---|---|
| **PRODES** (INPE) | Annual clear-cut deforestation by biome (Amazon, Cerrado and others) | [TerraBrasilis](https://terrabrasilis.dpi.inpe.br) download area |
| **MapBiomas Alerta** | Validated deforestation alerts with detection dates, all Brazilian biomes | [alerta.mapbiomas.org](https://alerta.mapbiomas.org) (free account) |

Check each dataset's license and citation requirements before redistributing derived data.

## Loading steps

1. **Inspect the attributes** to find the date (or year) and id fields:

   ```bash
   ogrinfo -so yearly_deforestation.shp yearly_deforestation
   ```

2. **Convert to GeoJSON in EPSG:4326.** Clip to your area of interest first if the file is large:

   ```bash
   ogr2ogr -f GeoJSON -t_srs EPSG:4326 \
     -spat -48.5 -20.0 -46.0 -18.0 \
     prodes_triangulo.geojson yearly_deforestation.shp
   ```

3. **Load**, using `--date-field` when there is an exact date or `--year-field` for yearly products:

   ```bash
   cd backend
   python -m app.cli load-alerts prodes_triangulo.geojson --source PRODES --year-field <year field> --id-field <id field>
   python -m app.cli load-alerts mapbiomas.geojson       --source MAPBIOMAS --date-field <date field> --id-field <id field>
   ```

   Re-running the loader updates existing rows (upsert by `source` + `source_id`), so refreshing a dataset is safe.

4. **Check what is loaded:** `GET /datasets/deforestation`.

See [ADR 0002](adr/0002-cutoff-and-status-rules.md) for how yearly data is mapped to the cut-off.
