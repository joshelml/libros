"""
Sistema de segmentación de polígonos de carga y descarga para pilas de lixiviación
"""

import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
import plotly.graph_objects as go
from typing import Tuple, List


def segment_polygon(polygon, n_segments: int, direction: str = 'horizontal') -> List[Polygon]:
    """
    Divide un polígono en n segmentos

    Args:
        polygon: Polígono de Shapely a segmentar
        n_segments: Número de segmentos a crear
        direction: 'horizontal' o 'vertical'

    Returns:
        Lista de polígonos segmentados
    """
    minx, miny, maxx, maxy = polygon.bounds
    segments = []

    if direction == 'horizontal':
        step = (maxy - miny) / n_segments
        for i in range(n_segments):
            y_min = miny + i * step
            y_max = miny + (i + 1) * step
            segment_box = box(minx, y_min, maxx, y_max)
            segment = polygon.intersection(segment_box)
            if not segment.is_empty:
                segments.append(segment)
    else:  # vertical
        step = (maxx - minx) / n_segments
        for i in range(n_segments):
            x_min = minx + i * step
            x_max = minx + (i + 1) * step
            segment_box = box(x_min, miny, x_max, maxy)
            segment = polygon.intersection(segment_box)
            if not segment.is_empty:
                segments.append(segment)

    return segments


def create_rectangular_polygon(lons: np.ndarray, lats: np.ndarray) -> Polygon:
    """
    Crea un polígono rectangular (bounding box) a partir de coordenadas

    Args:
        lons: Array de longitudes
        lats: Array de latitudes

    Returns:
        Polígono rectangular que contiene todos los puntos
    """
    minx, maxx = lons.min(), lons.max()
    miny, maxy = lats.min(), lats.max()
    return box(minx, miny, maxx, maxy)


def segment_grid(polygon, nx: int, ny: int) -> List[Tuple[Polygon, int, int]]:
    """
    Divide un polígono en una grilla de nx x ny cuadrantes

    Args:
        polygon: Polígono a dividir
        nx: Número de divisiones en X
        ny: Número de divisiones en Y

    Returns:
        Lista de tuplas (polígono, índice_x, índice_y)
    """
    minx, miny, maxx, maxy = polygon.bounds
    step_x = (maxx - minx) / nx
    step_y = (maxy - miny) / ny

    grid_cells = []
    for i in range(nx):
        for j in range(ny):
            x_min = minx + i * step_x
            x_max = minx + (i + 1) * step_x
            y_min = miny + j * step_y
            y_max = miny + (j + 1) * step_y

            cell = box(x_min, y_min, x_max, y_max)
            cell_intersection = polygon.intersection(cell)

            if not cell_intersection.is_empty:
                grid_cells.append((cell_intersection, i, j))

    return grid_cells


def assign_points_to_grid(points_df: pd.DataFrame, grid_cells: List[Tuple[Polygon, int, int]],
                          lon_col: str, lat_col: str, value_cols: List[str]) -> pd.DataFrame:
    """
    Asigna puntos a cuadrantes de la grilla y calcula estadísticas

    Args:
        points_df: DataFrame con los puntos de carga
        grid_cells: Lista de tuplas (polígono, índice_x, índice_y)
        lon_col: Nombre de columna de longitud
        lat_col: Nombre de columna de latitud
        value_cols: Lista de columnas para calcular estadísticas

    Returns:
        DataFrame con estadísticas por cuadrante
    """
    results = []

    for cell_geom, idx_x, idx_y in grid_cells:
        # Filtrar puntos que caen dentro del cuadrante
        mask = points_df.apply(
            lambda row: cell_geom.contains(Point(row[lon_col], row[lat_col])),
            axis=1
        )

        cell_points = points_df[mask]

        stats = {
            'geometry': cell_geom,
            'grid_x': idx_x,
            'grid_y': idx_y,
            'point_count': len(cell_points)
        }

        # Calcular estadísticas para cada columna de valor
        for col in value_cols:
            if len(cell_points) > 0:
                stats[f'{col}_mean'] = cell_points[col].mean()
            else:
                stats[f'{col}_mean'] = np.nan

        results.append(stats)

    return pd.DataFrame(results)


def process_pile(data: pd.DataFrame, pile_name: str, dump_polygon,
                 n_dump_segments: int, n_load_x: int, n_load_y: int,
                 load_lon_col: str = 'LOADING_LONG',
                 load_lat_col: str = 'LOADING_LAT',
                 value_cols: List[str] = ['I2', 'NaNO3']) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Procesa una pila individual: segmenta polígonos y calcula estadísticas

    Args:
        data: DataFrame con datos de la pila
        pile_name: Nombre de la pila
        dump_polygon: Polígono de la pila de descarga
        n_dump_segments: Número de segmentos para dividir la pila de descarga
        n_load_x: Número de divisiones en X para polígono de carga
        n_load_y: Número de divisiones en Y para polígono de carga
        load_lon_col: Columna de longitud de carga
        load_lat_col: Columna de latitud de carga
        value_cols: Columnas para calcular estadísticas

    Returns:
        Tupla (gdf_carga, gdf_descarga) con geodataframes segmentados
    """
    # 1. Segmentar polígono de descarga
    dump_segments = segment_polygon(dump_polygon, n_dump_segments)
    gdf_dump = gpd.GeoDataFrame({
        'geometry': dump_segments,
        'segment_id': range(len(dump_segments)),
        'pile_name': pile_name,
        'segment_type': 'dump'
    })

    # 2. Crear polígono rectangular de carga
    load_lons = data[load_lon_col].values
    load_lats = data[load_lat_col].values
    load_polygon = create_rectangular_polygon(load_lons, load_lats)

    # 3. Segmentar polígono de carga en grilla
    load_grid = segment_grid(load_polygon, n_load_x, n_load_y)

    # 4. Asignar puntos a cuadrantes y calcular estadísticas
    load_stats = assign_points_to_grid(data, load_grid, load_lon_col, load_lat_col, value_cols)

    # 5. Crear geodataframe de carga
    gdf_load = gpd.GeoDataFrame(load_stats, geometry='geometry')
    gdf_load['pile_name'] = pile_name
    gdf_load['segment_type'] = 'load'
    gdf_load['segment_id'] = gdf_load.apply(lambda row: f"{row['grid_x']}_{row['grid_y']}", axis=1)

    return gdf_load, gdf_dump


def process_all_piles(df: pd.DataFrame,
                      dump_location_col: str = 'DUMP_LOCATION_SNAME',
                      dump_geometry_col: str = 'EntityHandle',
                      n_dump_segments: int = 5,
                      n_load_x: int = 3,
                      n_load_y: int = 3) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """
    Procesa todas las pilas del dataset

    Args:
        df: DataFrame con todos los datos
        dump_location_col: Columna con nombre de pila de descarga
        dump_geometry_col: Columna con geometría de pila de descarga
        n_dump_segments: Número de segmentos para pilas de descarga
        n_load_x: Número de divisiones en X para polígonos de carga
        n_load_y: Número de divisiones en Y para polígonos de carga

    Returns:
        Tupla (gdf_all_loads, gdf_all_dumps) con todos los polígonos segmentados
    """
    all_loads = []
    all_dumps = []

    # Agrupar por pila
    for pile_name, pile_data in df.groupby(dump_location_col):
        # Obtener polígono de descarga (asumiendo que es el mismo para toda la pila)
        dump_polygon = pile_data[dump_geometry_col].iloc[0]

        # Procesar pila
        gdf_load, gdf_dump = process_pile(
            pile_data, pile_name, dump_polygon,
            n_dump_segments, n_load_x, n_load_y
        )

        all_loads.append(gdf_load)
        all_dumps.append(gdf_dump)

    # Combinar todos los geodataframes
    gdf_all_loads = pd.concat(all_loads, ignore_index=True)
    gdf_all_dumps = pd.concat(all_dumps, ignore_index=True)

    return gdf_all_loads, gdf_all_dumps


def create_interactive_visualization(gdf_loads: gpd.GeoDataFrame,
                                    gdf_dumps: gpd.GeoDataFrame,
                                    title: str = "Segmentación de Polígonos - Pilas de Lixiviación") -> go.Figure:
    """
    Crea visualización interactiva con Plotly donde se pueden mover los polígonos

    Args:
        gdf_loads: GeoDataFrame con polígonos de carga segmentados
        gdf_dumps: GeoDataFrame con polígonos de descarga segmentados
        title: Título del gráfico

    Returns:
        Figura de Plotly interactiva
    """
    fig = go.Figure()

    # Función para extraer coordenadas de un polígono
    def get_polygon_coords(geom):
        if geom.geom_type == 'Polygon':
            coords = list(geom.exterior.coords)
            x, y = zip(*coords)
            return list(x), list(y)
        return [], []

    # Agregar polígonos de descarga (pilas)
    for idx, row in gdf_dumps.iterrows():
        x, y = get_polygon_coords(row['geometry'])
        if x and y:
            fig.add_trace(go.Scatter(
                x=x, y=y,
                mode='lines',
                fill='toself',
                name=f"Pila {row['pile_name']} - Seg {row['segment_id']}",
                line=dict(color='blue', width=2),
                fillcolor='rgba(0, 100, 255, 0.2)',
                hovertemplate=f"<b>Pila: {row['pile_name']}</b><br>" +
                              f"Segmento: {row['segment_id']}<br>" +
                              "<extra></extra>"
            ))

    # Agregar polígonos de carga con estadísticas
    for idx, row in gdf_loads.iterrows():
        x, y = get_polygon_coords(row['geometry'])
        if x and y:
            # Color basado en el conteo de puntos
            color_intensity = min(row['point_count'] / gdf_loads['point_count'].max(), 1.0) if row['point_count'] > 0 else 0

            hover_text = f"<b>Carga - {row['pile_name']}</b><br>" + \
                        f"Grid: ({row['grid_x']}, {row['grid_y']})<br>" + \
                        f"Puntos: {row['point_count']}<br>"

            if 'I2_mean' in row and not pd.isna(row['I2_mean']):
                hover_text += f"I2 promedio: {row['I2_mean']:.2f}<br>"
            if 'NaNO3_mean' in row and not pd.isna(row['NaNO3_mean']):
                hover_text += f"NaNO3 promedio: {row['NaNO3_mean']:.2f}<br>"

            fig.add_trace(go.Scatter(
                x=x, y=y,
                mode='lines',
                fill='toself',
                name=f"Carga {row['pile_name']} - {row['segment_id']}",
                line=dict(color='red', width=1),
                fillcolor=f'rgba(255, {int(255*(1-color_intensity))}, 0, 0.4)',
                hovertemplate=hover_text + "<extra></extra>",
                dragmode='pan'
            ))

    fig.update_layout(
        title=title,
        xaxis_title="Longitud",
        yaxis_title="Latitud",
        hovermode='closest',
        showlegend=True,
        width=1200,
        height=800,
        dragmode='pan',
        xaxis=dict(scaleanchor="y", scaleratio=1),
        yaxis=dict(scaleanchor="x", scaleratio=1)
    )

    return fig


# Ejemplo de uso
if __name__ == "__main__":
    """
    Ejemplo de uso del sistema de segmentación

    # Cargar datos
    df = pd.read_csv('datos_pilas.csv')

    # Procesar todas las pilas
    gdf_loads, gdf_dumps = process_all_piles(
        df,
        dump_location_col='DUMP_LOCATION_SNAME',
        dump_geometry_col='EntityHandle',
        n_dump_segments=5,  # Dividir pilas en 5 partes
        n_load_x=4,         # Dividir carga en 4 columnas
        n_load_y=3          # Dividir carga en 3 filas
    )

    # Guardar resultados
    gdf_loads.to_file('load_segments.geojson', driver='GeoJSON')
    gdf_dumps.to_file('dump_segments.geojson', driver='GeoJSON')

    # Crear visualización interactiva
    fig = create_interactive_visualization(gdf_loads, gdf_dumps)
    fig.show()

    # O guardar como HTML
    fig.write_html('visualization.html')
    """
    pass
