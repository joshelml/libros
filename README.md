# Sistema de Segmentación de Polígonos para Pilas de Lixiviación

Sistema para segmentar y analizar polígonos de carga y descarga en pilas de lixiviación, con visualización interactiva.

## Instalación

```bash
pip install -r requirements.txt
```

## Funcionalidades

### 1. Segmentación de Polígonos de Descarga (Pilas)
- Divide cada pila de destino en **Y** segmentos
- Utiliza la geometría existente en `EntityHandle`

### 2. Creación y Segmentación de Polígonos de Carga
- Crea polígonos rectangulares a partir de puntos de geolocalización (`LOADING_LONG`, `LOADING_LAT`)
- Divide cada polígono de carga en una grilla de **X × Y** cuadrantes
- Asigna puntos a cada cuadrante
- Calcula estadísticas por cuadrante:
  - Media de `I2` y `NaNO3`
  - Conteo de puntos

### 3. Visualización Interactiva
- Gráfico interactivo con Plotly
- Permite visualizar todos los polígonos segmentados
- Polígonos de carga coloreados según densidad de puntos

## Uso

```python
import pandas as pd
from polygon_segmentation import process_all_piles, create_interactive_visualization

# 1. Cargar tus datos
df = pd.read_csv('tus_datos.csv')

# 2. Procesar todas las pilas
gdf_loads, gdf_dumps = process_all_piles(
    df,
    dump_location_col='DUMP_LOCATION_SNAME',  # Columna con nombre de pila
    dump_geometry_col='EntityHandle',          # Columna con geometría de pila
    n_dump_segments=5,                         # Dividir pila en 5 partes
    n_load_x=4,                                # Dividir carga en 4 columnas
    n_load_y=3                                 # Dividir carga en 3 filas
)

# 3. Visualizar resultados
fig = create_interactive_visualization(gdf_loads, gdf_dumps)
fig.show()

# 4. Guardar resultados
gdf_loads.to_file('carga_segmentada.geojson', driver='GeoJSON')
gdf_dumps.to_file('pilas_segmentadas.geojson', driver='GeoJSON')
fig.write_html('visualizacion.html')
```

## Estructura de Datos Esperada

Tu DataFrame debe contener las siguientes columnas:

- `DUMP_LOCATION_SNAME`: Nombre de la pila de destino
- `EntityHandle`: Geometría del polígono de la pila (objeto Shapely Polygon)
- `LOADING_LONG`: Longitud de punto de carga
- `LOADING_LAT`: Latitud de punto de carga
- `I2`: Valor de I2 (para cálculo de estadísticas)
- `NaNO3`: Valor de NaNO3 (para cálculo de estadísticas)

## Resultados

### GeoDataFrame de Carga (`gdf_loads`)
Contiene los polígonos de carga segmentados con:
- `geometry`: Geometría del cuadrante
- `grid_x`, `grid_y`: Índices de la grilla
- `point_count`: Número de puntos en el cuadrante
- `I2_mean`: Media de I2 (NaN si no hay puntos)
- `NaNO3_mean`: Media de NaNO3 (NaN si no hay puntos)
- `pile_name`: Nombre de la pila asociada
- `segment_id`: ID del segmento

### GeoDataFrame de Descarga (`gdf_dumps`)
Contiene los polígonos de pila segmentados con:
- `geometry`: Geometría del segmento
- `segment_id`: ID del segmento
- `pile_name`: Nombre de la pila
- `segment_type`: Tipo ('dump')

## Funciones Principales

### `process_all_piles()`
Procesa todas las pilas del dataset completo

### `process_pile()`
Procesa una pila individual

### `segment_polygon()`
Divide un polígono en N segmentos

### `create_rectangular_polygon()`
Crea polígono rectangular a partir de puntos

### `segment_grid()`
Divide polígono en grilla NxM

### `assign_points_to_grid()`
Asigna puntos a cuadrantes y calcula estadísticas

### `create_interactive_visualization()`
Genera visualización interactiva con Plotly