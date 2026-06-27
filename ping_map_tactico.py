#!/usr/bin/env python3
"""
Ping-Map Tactico — Herramienta de Visualización Geoespacial para Inteligencia Operativa.

Procesa registros de conexiones a antenas celulares (CDR) y genera un mapa
interactivo offline con ruta cronológica, predicción del siguiente ping,
edición en vivo y tutorial HUD estilo videojuego.

Requisitos:
    pip install pandas folium

Uso interactivo:
    python ping_map_tactico.py

Uso directo:
    python ping_map_tactico.py ruta/dataset.csv

Autor:    Open Intelligence Engineering
Version:  5.0.0
Licencia: GNU General Public License v3.0
"""

from __future__ import annotations

import json
import logging
import math
import os
import random
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import folium
import pandas as pd

# ---------------------------------------------------------------------------
# Configuracion global
# ---------------------------------------------------------------------------

__version__ = "5.0.0"

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("pingmap")

DEFAULT_COLOR_1 = "#FF073A"
DEFAULT_COLOR_2 = "#00FFFF"
DEFAULT_TILE_DARK = "CartoDB dark_matter"
DEFAULT_TILE_LIGHT = "CartoDB positron"
DEFAULT_LINE_WEIGHT = 4
DEFAULT_LINE_OPACITY = 0.85
DEFAULT_MARKER_RADIUS = 7
DEFAULT_MARKER_OPACITY = 0.9
PREDICT_COLOR = "#FFD700"

REQUIRED_COLUMNS = {"lat", "lon", "timestamp", "phone_number", "cell_id", "duration"}

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CIUDADES: Dict[str, Dict] = {
    "1": {"nombre": "Ciudad de Mexico",     "lat": 19.4326,  "lon": -99.1332,  "pais": "MX", "prefijo": "+52"},
    "2": {"nombre": "Bogota",               "lat": 4.7110,   "lon": -74.0721,  "pais": "CO", "prefijo": "+57"},
    "3": {"nombre": "Buenos Aires",         "lat": -34.6037, "lon": -58.3816,  "pais": "AR", "prefijo": "+54"},
    "4": {"nombre": "Santiago",             "lat": -33.4489, "lon": -70.6693,  "pais": "CL", "prefijo": "+56"},
    "5": {"nombre": "Lima",                 "lat": -12.0464, "lon": -77.0428,  "pais": "PE", "prefijo": "+51"},
    "6": {"nombre": "Sao Paulo",            "lat": -23.5505, "lon": -46.6333,  "pais": "BR", "prefijo": "+55"},
    "7": {"nombre": "Madrid",               "lat": 40.4168,  "lon": -3.7038,   "pais": "ES", "prefijo": "+34"},
    "8": {"nombre": "Personalizar",         "lat": None,     "lon": None,      "pais": "",  "prefijo": ""},
}

MOVEMENTS = [
    (0.0, 0.0, 0),
    (0.002, 0.001, 22),
    (-0.001, 0.003, 15),
    (0.003, -0.002, 30),
    (-0.002, 0.004, 18),
    (0.004, 0.001, 25),
    (-0.003, -0.003, 12),
    (0.001, 0.005, 20),
    (0.005, -0.001, 35),
    (-0.002, 0.002, 10),
    (0.002, -0.004, 28),
    (-0.004, 0.001, 16),
    (0.003, 0.003, 22),
    (-0.001, -0.002, 14),
    (0.001, 0.001, 19),
    (0.004, -0.003, 31),
    (-0.003, 0.002, 11),
    (0.002, 0.004, 24),
    (-0.002, -0.001, 17),
    (0.001, -0.003, 26),
    (0.003, 0.002, 13),
    (-0.004, -0.002, 29),
    (0.002, 0.001, 21),
    (0.001, -0.001, 15),
]

# ---------------------------------------------------------------------------
# Modelos de datos
# ---------------------------------------------------------------------------


@dataclass
class PingRecord:
    lat: float
    lon: float
    timestamp: datetime
    phone_number: str
    cell_id: str
    duration: float
    index: int = 0


@dataclass
class PredictedPing:
    lat: float
    lon: float
    confidence_radius: float
    delta_minutes: int
    source_count: int


@dataclass
class PingDataset:
    records: List[PingRecord] = field(default_factory=list)
    source_file: Optional[str] = None
    total_raw: int = 0
    total_after_clean: int = 0
    target_alias: str = "DESCONOCIDO"
    prediction: Optional[PredictedPing] = None

    @property
    def is_empty(self) -> bool:
        return len(self.records) == 0

    def centroid(self) -> Tuple[float, float]:
        if self.is_empty:
            return 0.0, 0.0
        lats = [r.lat for r in self.records]
        lons = [r.lon for r in self.records]
        return sum(lats) / len(lats), sum(lons) / len(lons)

    def to_dicts(self) -> List[dict]:
        return [
            {
                "lat": r.lat,
                "lon": r.lon,
                "timestamp": r.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "phone_number": r.phone_number,
                "cell_id": r.cell_id,
                "duration": r.duration,
                "index": r.index,
            }
            for r in self.records
        ]


@dataclass
class VisualConfig:
    color_principal: str = DEFAULT_COLOR_1
    color_secundario: str = DEFAULT_COLOR_2
    line_weight: int = DEFAULT_LINE_WEIGHT
    marker_radius: int = DEFAULT_MARKER_RADIUS
    tile_style: str = DEFAULT_TILE_DARK


# ---------------------------------------------------------------------------
# 1. INTERFAZ DE USUARIO
# ---------------------------------------------------------------------------


class CLI:
    """Menu interactivo para el usuario."""

    @staticmethod
    def mostrar_banner() -> None:
        banner = rf"""
{'=' * 58}
   PING-MAP TACTICO v{__version__:<38}
   Visualizacion Geoespacial de Inteligencia Operativa
{'=' * 58}
        """
        try:
            print(banner)
        except UnicodeEncodeError:
            print(banner.encode("ascii", "replace").decode())

    @staticmethod
    def pausa() -> None:
        input("\n   [ENTER] para continuar... ")

    @staticmethod
    def menu_principal() -> str:
        print("\n" + "-" * 58)
        print("   MENU PRINCIPAL")
        print("-" * 58)
        print("   [1] Cargar archivo CSV propio")
        print("   [2] Explorar carpeta data/")
        print("   [3] Generar datos de simulacion")
        print("   [4] Configurar colores y apariencia")
        print("   [5] Acerca de / Ayuda")
        print("   [0] Salir")
        print("-" * 58)
        return input("   >> Seleccione una opcion: ").strip()

    @staticmethod
    def solicitar_csv() -> Optional[str]:
        print("\n   Indique la ruta del archivo CSV:")
        print("   (ej: C:/datos/cdrs.csv  o  ./dataset.csv)")
        ruta = input("   >> ").strip().strip("\"'")
        if not ruta:
            print("   [!] Ruta vacia. Volviendo al menu.")
            return None
        if not os.path.exists(ruta):
            print(f"   [!] Archivo no encontrado: {ruta}")
            return None
        return ruta

    @staticmethod
    def explorar_data_dir() -> Optional[str]:
        data_path = Path(DATA_DIR)
        if not data_path.exists():
            print(f"\n   [!] La carpeta {DATA_DIR} no existe. Creandola...")
            data_path.mkdir(parents=True, exist_ok=True)
            print("   Carpeta creada. Coloque sus archivos CSV ahi y vuelva a intentarlo.")
            return None

        csvs = list(data_path.glob("*.csv"))
        if not csvs:
            print(f"\n   [!] No se encontraron archivos CSV en: {DATA_DIR}")
            resp = input("   Desea abrir la carpeta? (s/N): ").strip().lower()
            if resp == "s":
                os.startfile(DATA_DIR)
            return None

        print(f"\n   Archivos en {os.path.basename(DATA_DIR)}/:")
        print("-" * 58)
        for i, f in enumerate(csvs, 1):
            size = f.stat().st_size
            size_str = f"{size/1024:.1f} KB" if size > 1024 else f"{size} B"
            print(f"   [{i}] {f.name:<40} {size_str:>8}")
        print("   [0] Volver")
        print("-" * 58)

        op = input("   >> Seleccione archivo: ").strip()
        if op == "0" or not op:
            return None
        try:
            idx = int(op) - 1
            if 0 <= idx < len(csvs):
                return str(csvs[idx])
            print("   [!] Indice invalido.")
            return None
        except ValueError:
            print("   [!] Opcion invalida.")
            return None

    @staticmethod
    def seleccionar_ciudad() -> Optional[dict]:
        print("\n" + "-" * 58)
        print("   SELECCIONE CIUDAD PARA LA SIMULACION")
        print("-" * 58)
        for k, v in CIUDADES.items():
            nombre = v["nombre"]
            pais = v["pais"]
            print(f"   [{k}] {nombre:<22} ({pais})")
        print("-" * 58)
        op = input("   >> Ciudad: ").strip()

        if op not in CIUDADES:
            print("   [!] Opcion invalida. Se usara Ciudad de Mexico.")
            return CIUDADES["1"]

        if op == "8":
            print("\n   Ingrese coordenadas personalizadas:")
            try:
                lat = float(input("   Latitud: ").strip())
                lon = float(input("   Longitud: ").strip())
                nombre = input("   Nombre de la ubicacion: ").strip() or "Personalizada"
                return {"nombre": nombre, "lat": lat, "lon": lon, "pais": "?", "prefijo": "+00"}
            except ValueError:
                print("   [!] Coordenadas invalidas. Usando Ciudad de Mexico.")
                return CIUDADES["1"]

        return CIUDADES[op]

    @staticmethod
    def solicitar_alias() -> str:
        alias = input("   >> Alias / nombre del objetivo (opcional): ").strip()
        return alias if alias else "DESCONOCIDO"

    @staticmethod
    def configurar_visual() -> VisualConfig:
        cfg = VisualConfig()
        print("\n" + "-" * 58)
        print("   CONFIGURACION VISUAL")
        print("-" * 58)
        print("   Deje en blanco para usar valores por defecto.")
        print("   Colores: #FF073A (rojo), #00FFFF (cyan), #FFD700 (oro),")
        print("   #00FF00 (verde), #FF00FF (magenta), #FF8C00 (naranja)")
        print()

        c1 = input(f"   Color ruta principal [{cfg.color_principal}]: ").strip()
        if c1:
            cfg.color_principal = c1

        c2 = input(f"   Color secundario [{cfg.color_secundario}]: ").strip()
        if c2:
            cfg.color_secundario = c2

        w = input(f"   Grosor de linea ({cfg.line_weight}): ").strip()
        if w:
            try:
                cfg.line_weight = max(1, min(12, int(w)))
            except ValueError:
                pass

        r = input(f"   Radio de marcadores ({cfg.marker_radius}): ").strip()
        if r:
            try:
                cfg.marker_radius = max(3, min(20, int(r)))
            except ValueError:
                pass

        print(f"\n   Resumen: Color={cfg.color_principal} / {cfg.color_secundario}"
              f" | Grosor={cfg.line_weight} | Radio={cfg.marker_radius}")
        return cfg

    @staticmethod
    def mostrar_ayuda() -> None:
        print("""
   ==========================================================
   PING-MAP TACTICO v""" + __version__ + """ - AYUDA
   ==========================================================

   QUE HACE:
     Procesa registros de antenas celulares (CDR) y genera un
     mapa HTML interactivo con la ruta de un objetivo + prediccion.

   FORMATO CSV ESPERADO:
     lat,lon,timestamp,phone_number,cell_id,duration
     19.4326,-99.1332,2026-06-27 10:00:00,+52 555 1234,CELL-01,23.5

   COLUMNAS REQUERIDAS:
     lat          - Latitud (decimal)
     lon          - Longitud (decimal)
     timestamp    - Fecha y hora (YYYY-MM-DD HH:MM:SS)
     phone_number - Numero telefonico
     cell_id      - Identificador de antena
     duration     - Duracion en segundos

   CARPETA DATA/:
     Coloque sus archivos CSV en la carpeta 'data/' del proyecto
     y use la opcion [2] del menu para cargarlos rapidamente.

   PREDICCION:
     El sistema analiza los ultimos 3-5 pings y calcula el
     vector de desplazamiento para predecir la siguiente
     ubicacion probable del objetivo.

   MODO SIMULACION:
     Si no tiene datos reales, use la opcion [3] para generar
     un dataset ficticio en la ciudad que elija.

   OUTPUT:
     Archivo: ping_map_tactico.html
     Totalmente offline, compatible con cualquier navegador.
     Incluye modo edicion para agregar puntos manualmente.

   PRIVACIDAD:
     Todo el procesamiento es LOCAL. No se envian datos a
     ningun servidor externo. Sin APIs. Sin tracking.

   ==========================================================
        """)

    @staticmethod
    def resumen_final(output_path: str, dataset: PingDataset, elapsed: float) -> None:
        print()
        print("=" * 58)
        print("   OPERACION COMPLETADA")
        print("=" * 58)
        print(f"   Target:          {dataset.target_alias}")
        print(f"   Pings en mapa:   {dataset.total_after_clean}")
        if dataset.prediction:
            print(f"   Prediccion:      SI ({dataset.prediction.source_count} fuentes)")
        else:
            print(f"   Prediccion:      NO (minimo 3 pings)")
        print(f"   Tiempo total:    {elapsed:.2f}s")
        print(f"   Output:          {output_path}")
        print("=" * 58)
        print()


# ---------------------------------------------------------------------------
# 2. CARGA DE DATOS
# ---------------------------------------------------------------------------


class DataLoader:
    """Ingesta y validacion de archivos CSV de CDR."""

    @staticmethod
    def validate_columns(columns: List[str]) -> None:
        missing = REQUIRED_COLUMNS - set(columns)
        if missing:
            raise ValueError(
                f"Columnas faltantes: {', '.join(sorted(missing))}. "
                f"Requeridas: {', '.join(sorted(REQUIRED_COLUMNS))}"
            )

    @staticmethod
    def from_csv(filepath: str, alias: str = "DESCONOCIDO") -> PingDataset:
        path = Path(filepath)
        if not path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

        log.info("Leyendo archivo: %s", filepath)
        try:
            df = pd.read_csv(path)
        except Exception as exc:
            raise ValueError(f"Error al leer el CSV: {exc}") from exc

        DataLoader.validate_columns(df.columns.tolist())
        dataset = DataLoader._df_to_dataset(df, source_file=filepath)
        dataset.target_alias = alias
        log.info("Cargadas %d filas desde %s", dataset.total_raw, filepath)
        return dataset

    @staticmethod
    def generate_mock(
        ciudad: dict,
        alias: str = "DESCONOCIDO",
        output_path: str = "mock_data.csv",
    ) -> PingDataset:
        log.info("Generando simulacion en: %s", ciudad["nombre"])

        base_lat = ciudad["lat"]
        base_lon = ciudad["lon"]

        prefijo = ciudad.get("prefijo", "+00")
        telefono = f"{prefijo} {random.randint(600, 699)} {random.randint(1000, 9999)}"

        records: List[dict] = []
        now = datetime.now().replace(second=0, microsecond=0)

        zonas = [
            "CENTRO", "NORTE", "SUR", "PONIENTE", "ORIENTE",
            "POLANCO", "CONDESA", "ROMITA", "NAPOLES", "DEL VALLE",
            "ANAHUAC", "ESCOLAN", "SAN RAFAEL", "JUAREZ", "CUAUHTEMOC",
        ]

        cumulative_lat = 0.0
        cumulative_lon = 0.0

        for i, (dlat, dlon, dur) in enumerate(MOVEMENTS):
            cumulative_lat += dlat
            cumulative_lon += dlon
            timestamp = now + timedelta(minutes=i * 20)
            zona = random.choice(zonas)
            cell_id = f"CELL-{ciudad['pais']}-{zona}-{random.randint(1, 99):02d}"

            records.append({
                "lat": round(base_lat + cumulative_lat, 6),
                "lon": round(base_lon + cumulative_lon, 6),
                "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "phone_number": telefono,
                "cell_id": cell_id,
                "duration": round(max(0.5, dur + random.uniform(-3, 3)), 1),
            })

        df = pd.DataFrame(records)
        df.to_csv(output_path, index=False)
        log.info("Simulacion guardada: %s (%d registros)", output_path, len(df))

        dataset = DataLoader._df_to_dataset(df, source_file=output_path)
        dataset.target_alias = alias
        return dataset

    @staticmethod
    def _df_to_dataset(df: pd.DataFrame, source_file: str) -> PingDataset:
        dataset = PingDataset(source_file=source_file, total_raw=len(df))

        for _, row in df.iterrows():
            try:
                lat = float(row["lat"])
                lon = float(row["lon"])
                if not (-90 <= lat <= 90) or not (-180 <= lon <= 180):
                    log.warning("Coordenada invalida ignorada: (%s, %s)", lat, lon)
                    continue

                ts = pd.to_datetime(row["timestamp"], errors="coerce")
                if pd.isna(ts):
                    log.warning("Timestamp invalido ignorado: %s", row["timestamp"])
                    continue

                record = PingRecord(
                    lat=lat,
                    lon=lon,
                    timestamp=ts.to_pydatetime(),
                    phone_number=str(row["phone_number"]),
                    cell_id=str(row["cell_id"]),
                    duration=float(row["duration"]),
                )
                dataset.records.append(record)
            except (ValueError, TypeError) as exc:
                log.warning("Fila corrupta ignorada: %s", exc)
                continue

        dataset.total_after_clean = len(dataset.records)
        return dataset


# ---------------------------------------------------------------------------
# 3. PROCESAMIENTO DE DATOS
# ---------------------------------------------------------------------------


class DataProcessor:
    """Limpieza, ordenamiento y preparacion del dataset."""

    @staticmethod
    def process(dataset: PingDataset) -> PingDataset:
        if dataset.is_empty:
            log.warning("Dataset vacio -- no hay datos para procesar.")
            return dataset

        dataset.records.sort(key=lambda r: r.timestamp)
        log.info("Registros ordenados cronologicamente.")

        seen: set = set()
        unique: List[PingRecord] = []
        for rec in dataset.records:
            key = (round(rec.lat, 5), round(rec.lon, 5), rec.timestamp)
            if key not in seen:
                seen.add(key)
                unique.append(rec)

        n_dupes = len(dataset.records) - len(unique)
        if n_dupes:
            log.info("Eliminados %d registros duplicados.", n_dupes)

        dataset.records = unique
        dataset.total_after_clean = len(unique)

        for i, rec in enumerate(dataset.records, start=1):
            rec.index = i

        log.info("Procesamiento completado: %d registros validos.", dataset.total_after_clean)
        return dataset


# ---------------------------------------------------------------------------
# 4. PREDICCION DE SIGUIENTE PING
# ---------------------------------------------------------------------------


class Predictor:
    """Estima la siguiente ubicacion probable del objetivo mediante
    regresion lineal con termino de aceleracion (modelo cinematico de 2do orden).

    Usa:
      - Regresion lineal sobre las coordenadas (lat, lon) vs tiempo
      - Aceleracion estimada por diferencias finitas entre velocidades
      - Proyeccion: s(t) = s0 + v0*t + 0.5*a*t^2
      - R^2 como medida de confianza
    """

    @staticmethod
    def predict(records: List[PingRecord]) -> Optional[PredictedPing]:
        if len(records) < 3:
            return None

        n = min(6, len(records))
        samples = records[-n:]

        # Convertir a minutos desde el primer punto
        t0 = samples[0].timestamp
        X = [(s.timestamp - t0).total_seconds() / 60.0 for s in samples]
        Ylat = [s.lat for s in samples]
        Ylon = [s.lon for s in samples]

        np_pts = len(X)
        if np_pts < 2:
            return None

        # Regresion lineal para latitud
        sum_x = sum(X)
        sum_yl = sum(Ylat)
        sum_yln = sum(Ylon)
        sum_x2 = sum(x * x for x in X)
        sum_xyl = sum(X[i] * Ylat[i] for i in range(np_pts))
        sum_xyln = sum(X[i] * Ylon[i] for i in range(np_pts))

        pend_lat = (np_pts * sum_xyl - sum_x * sum_yl) / (np_pts * sum_x2 - sum_x * sum_x)
        pend_lon = (np_pts * sum_xyln - sum_x * sum_yln) / (np_pts * sum_x2 - sum_x * sum_x)

        # Aceleracion por diferencias finitas
        acc_lat = 0.0
        acc_lon = 0.0
        n_acc = 0
        for i in range(2, np_pts):
            dt1 = X[i] - X[i - 1]
            dt2 = X[i - 1] - X[i - 2]
            if dt1 <= 0 or dt2 <= 0:
                continue
            v1_lat = (Ylat[i] - Ylat[i - 1]) / dt1
            v0_lat = (Ylat[i - 1] - Ylat[i - 2]) / dt2
            v1_lon = (Ylon[i] - Ylon[i - 1]) / dt1
            v0_lon = (Ylon[i - 1] - Ylon[i - 2]) / dt2
            dt_avg = (dt1 + dt2) / 2.0
            acc_lat += (v1_lat - v0_lat) / dt_avg
            acc_lon += (v1_lon - v0_lon) / dt_avg
            n_acc += 1

        if n_acc > 0:
            acc_lat /= n_acc
            acc_lon /= n_acc

        # Proyeccion
        ult_t = X[-1]
        vel_lat = pend_lat
        vel_lon = pend_lon
        dt_proy = (X[-1] - X[0]) / (np_pts - 1) if np_pts > 1 else 20.0
        t_proy = ult_t + dt_proy

        pred_lat = Ylat[-1] + vel_lat * dt_proy + 0.5 * acc_lat * dt_proy ** 2
        pred_lon = Ylon[-1] + vel_lon * dt_proy + 0.5 * acc_lon * dt_proy ** 2

        # R^2 como medida de confianza
        media_lat = sum_yl / np_pts
        media_lon = sum_yln / np_pts
        ss_res = 0.0
        ss_tot = 0.0
        for i in range(np_pts):
            est_lat = (sum_yl - pend_lat * sum_x) / np_pts + pend_lat * X[i]
            est_lon = (sum_yln - pend_lon * sum_x) / np_pts + pend_lon * X[i]
            ss_res += (Ylat[i] - est_lat) ** 2 + (Ylon[i] - est_lon) ** 2
            ss_tot += (Ylat[i] - media_lat) ** 2 + (Ylon[i] - media_lon) ** 2

        r_sq = max(0.0, 1.0 - ss_res / ss_tot) if ss_tot > 0 else 0.5

        # Confianza basada en R^2 y desviacion estandar residual
        confianza = max(0.001, 0.03 * (1.0 - r_sq))
        confianza *= (1.0 + 0.5 * dt_proy / 60.0)

        if np_pts > 2:
            std_res = math.sqrt(ss_res / (np_pts - 2)) if np_pts > 2 else 0.002
            confianza = max(confianza, std_res * 2)

        confianza = min(confianza, 0.05)

        return PredictedPing(
            lat=pred_lat,
            lon=pred_lon,
            confidence_radius=confianza,
            delta_minutes=int(dt_proy),
            source_count=n,
        )


# ---------------------------------------------------------------------------
# 5. GENERACION DEL MAPA TACTICO
# ---------------------------------------------------------------------------


class TacticalMapGenerator:
    """Construye el mapa interactivo con ruta, prediccion, edicion en vivo y tutorial HUD."""

    @staticmethod
    def generate(
        dataset: PingDataset,
        visual: VisualConfig = None,
        output: str = "ping_map_tactico.html",
    ) -> str:
        if dataset.is_empty:
            raise ValueError("Dataset vacio -- no se puede generar el mapa.")

        if visual is None:
            visual = VisualConfig()

        centroid = dataset.centroid()
        log.info("Centro del mapa: (%.6f, %.6f)", *centroid)
        log.info("Generando mapa tactico...")

        tactical_map = folium.Map(
            location=[centroid[0], centroid[1]],
            zoom_start=14,
            tiles=visual.tile_style,
            attr="CartoDB",
            control_scale=True,
        )

        coordinates = [(r.lat, r.lon) for r in dataset.records]

        # Linea principal
        folium.PolyLine(
            locations=coordinates,
            color=visual.color_principal,
            weight=visual.line_weight,
            opacity=DEFAULT_LINE_OPACITY,
            smooth_factor=1.2,
            tooltip="Ruta de desplazamiento",
        ).add_to(tactical_map)

        # Linea secundaria punteada
        folium.PolyLine(
            locations=coordinates,
            color=visual.color_secundario,
            weight=max(1, visual.line_weight - 2),
            opacity=0.3,
            dash_array="5, 10",
            smooth_factor=1.2,
            tooltip="Corredor de cobertura",
        ).add_to(tactical_map)

        # CircleMarkers
        for i, rec in enumerate(dataset.records):
            color = visual.color_principal if i % 2 == 0 else visual.color_secundario
            size = visual.marker_radius + (3 if i in (0, len(dataset.records) - 1) else 0)

            folium.CircleMarker(
                location=[rec.lat, rec.lon],
                radius=size,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=DEFAULT_MARKER_OPACITY,
                weight=1.5,
                popup=TacticalMapGenerator._build_popup(rec, visual),
                tooltip=f"Ping #{rec.index}",
            ).add_to(tactical_map)

        # Indices numerados
        for rec in dataset.records:
            folium.map.Marker(
                location=[rec.lat, rec.lon],
                icon=folium.DivIcon(
                    html=f"""<div style="
                        font-family: 'Courier New', monospace;
                        font-size: 12px; font-weight: bold;
                        color: {visual.color_secundario};
                        text-shadow: 0 0 8px {visual.color_secundario}cc, 0 0 3px #000;
                        transform: translate(-50%, -50%);
                        pointer-events: none;
                        background: rgba(13,13,13,0.7);
                        padding: 2px 6px; border-radius: 3px;
                        border: 1px solid {visual.color_secundario};
                    ">{rec.index:02d}</div>"""
                ),
            ).add_to(tactical_map)

        # Prediccion
        if dataset.prediction:
            last_rec = dataset.records[-1]
            TacticalMapGenerator._add_prediction(tactical_map, dataset.prediction, last_rec, visual)

        # Paneles
        legend_html = TacticalMapGenerator._build_legend(dataset, visual)
        tactical_map.get_root().html.add_child(folium.Element(legend_html))

        tutorial_html = TacticalMapGenerator._build_tutorial_hud(dataset, visual)
        tactical_map.get_root().html.add_child(folium.Element(tutorial_html))

        # Watermark
        tactical_map.get_root().html.add_child(folium.Element(
            f"""<div style="
                position: fixed; bottom: 30px; right: 30px; z-index: 9999;
                font-family: 'Courier New', monospace;
                font-size: 11px; color: #333; opacity: 0.4;
                letter-spacing: 1px; pointer-events: none;
            ">PING-MAP TACTICO v{__version__} | OSINT</div>"""
        ))

        tactical_map.save(output)
        # Post-procesamiento: inyectar JS de edicion en vivo y toolbar antes de </body>
        TacticalMapGenerator._inject_live_edit_js(output, dataset, visual)
        abs_path = os.path.abspath(output)
        log.info("Mapa generado exitosamente: %s", abs_path)
        return abs_path

    # ------------------------------------------------------------------
    # Prediccion
    # ------------------------------------------------------------------

    @staticmethod
    def _add_prediction(
        m: folium.Map, pred: PredictedPing, last_rec: PingRecord, visual: VisualConfig
    ) -> None:
        # Circulo de confianza
        folium.Circle(
            location=[pred.lat, pred.lon],
            radius=pred.confidence_radius * 111320,
            color=PREDICT_COLOR,
            fill=True,
            fill_color=PREDICT_COLOR,
            fill_opacity=0.08,
            weight=1.5,
            dash_array="4, 6",
            tooltip=f"Area de confianza (+/-{pred.confidence_radius*111320:.0f}m)",
        ).add_to(m)

        # Linea desde ultimo ping hasta prediccion
        folium.PolyLine(
            locations=[[last_rec.lat, last_rec.lon], [pred.lat, pred.lon]],
            color=PREDICT_COLOR,
            weight=2,
            opacity=0.5,
            dash_array="8, 8",
            tooltip="Proyeccion",
        ).add_to(m)

        # Marcador de prediccion
        folium.CircleMarker(
            location=[pred.lat, pred.lon],
            radius=10,
            color=PREDICT_COLOR,
            fill=True,
            fill_color=PREDICT_COLOR,
            fill_opacity=0.6,
            weight=2,
            popup=TacticalMapGenerator._build_prediction_popup(pred),
            tooltip="PREDICTED",
        ).add_to(m)

        # Etiqueta PREDICTED
        folium.map.Marker(
            location=[pred.lat, pred.lon],
            icon=folium.DivIcon(
                html=f"""<div style="
                    font-family: 'Courier New', monospace;
                    font-size: 11px; font-weight: bold;
                    color: {PREDICT_COLOR};
                    text-shadow: 0 0 8px #000, 0 0 4px {PREDICT_COLOR}aa;
                    transform: translate(-50%, -170%);
                    pointer-events: none;
                    background: rgba(0,0,0,0.75);
                    padding: 2px 7px; border-radius: 2px;
                    border: 1px solid {PREDICT_COLOR};
                    letter-spacing: 1px;
                ">PREDICTED</div>"""
            ),
        ).add_to(m)

    @staticmethod
    def _build_prediction_popup(pred: PredictedPing) -> str:
        radio_m = int(pred.confidence_radius * 111320)
        return f"""
        <div style="
            font-family: 'Courier New', monospace;
            background: #0D0D0D; color: #e0e0e0;
            padding: 12px 14px; min-width: 220px;
            border-left: 3px solid {PREDICT_COLOR};
            font-size: 13px;
        ">
            <div style="color: {PREDICT_COLOR}; font-weight: bold; font-size: 14px;
                        margin-bottom: 8px; letter-spacing: 1px;">
                PREDICCION
            </div>
            <table style="font-size: 12px; line-height: 1.8;">
                <tr><td style="color: #888; padding-right: 10px;">Latitud</td>
                    <td style="color: {PREDICT_COLOR};">{pred.lat:.6f}</td></tr>
                <tr><td style="color: #888;">Longitud</td>
                    <td style="color: {PREDICT_COLOR};">{pred.lon:.6f}</td></tr>
                <tr><td style="color: #888;">Radio confianza</td>
                    <td>+/- {radio_m}m</td></tr>
                <tr><td style="color: #888;">Ventana estimada</td>
                    <td>~{pred.delta_minutes} min</td></tr>
                <tr><td style="color: #888;">Muestras usadas</td>
                    <td>{pred.source_count} pings</td></tr>
            </table>
            <div style="margin-top: 6px; font-size: 10px; color: #555;">
                Basado en extrapolacion de movimiento
            </div>
        </div>
        """

    # ------------------------------------------------------------------
    # Popups
    # ------------------------------------------------------------------

    @staticmethod
    def _build_popup(record: PingRecord, visual: VisualConfig) -> str:
        ts = record.timestamp.strftime("%Y-%m-%d %H:%M:%S")
        dur = f"{record.duration:.1f}s" if record.duration < 60 else \
              f"{int(record.duration // 60)}m {record.duration % 60:.0f}s"

        return f"""
        <div style="
            font-family: 'Courier New', monospace;
            background: #0D0D0D; color: #e0e0e0;
            padding: 12px 14px; min-width: 220px;
            border-left: 3px solid {visual.color_principal};
            font-size: 13px;
        ">
            <div style="color: {visual.color_principal}; font-weight: bold; font-size: 14px;
                        margin-bottom: 8px; letter-spacing: 1px;">
                # PING #{record.index}
            </div>
            <table style="font-size: 12px; line-height: 1.8;">
                <tr><td style="color: #888; padding-right: 10px;">Timestamp</td>
                    <td style="color: {visual.color_secundario};">{ts}</td></tr>
                <tr><td style="color: #888;">Telefono</td>
                    <td>{record.phone_number}</td></tr>
                <tr><td style="color: #888;">Cell ID</td>
                    <td style="color: {visual.color_principal};">{record.cell_id}</td></tr>
                <tr><td style="color: #888;">Duracion</td>
                    <td>{dur}</td></tr>
                <tr><td style="color: #888;">Coordenadas</td>
                    <td style="font-size: 11px; color: #aaa;">
                        {record.lat:.6f}, {record.lon:.6f}</td></tr>
            </table>
        </div>
        """

    # ------------------------------------------------------------------
    # Leyenda inferior izquierda
    # ------------------------------------------------------------------

    @staticmethod
    def _build_legend(dataset: PingDataset, visual: VisualConfig) -> str:
        n = dataset.total_after_clean
        delta_str = TacticalMapGenerator._format_timespan(dataset.records)
        alias = dataset.target_alias.upper()

        return f"""
        <div style="
            position: fixed; bottom: 30px; left: 30px; z-index: 9999;
            background: rgba(13,13,13,0.88);
            padding: 16px 20px; border-radius: 6px;
            border: 1px solid {visual.color_principal};
            font-family: 'Courier New', monospace; color: #e0e0e0;
            font-size: 13px; min-width: 240px;
            box-shadow: 0 0 20px {visual.color_principal}33;
        ">
            <div style="color: {visual.color_principal}; font-weight: bold; font-size: 15px;
                        margin-bottom: 10px; letter-spacing: 1px;">
                TARGET: {alias}
            </div>
            <div style="margin-bottom: 5px;">
                <span style="color: {visual.color_principal};">---</span> Ruta principal
            </div>
            <div style="margin-bottom: 5px;">
                <span style="color: {visual.color_secundario};">- - -</span> Corredor de cobertura
            </div>
            <div style="margin-bottom: 5px;">
                <span style="color: {visual.color_principal};">*</span> Ping par
                <span style="color: {visual.color_secundario}; margin-left: 14px;">*</span> Ping impar
            </div>
            <div style="margin-bottom: 5px; color: {PREDICT_COLOR};">
                <span style="color: {PREDICT_COLOR};">o</span> Prediccion ML
            </div>
            <div style="margin-top: 10px; color: #888; font-size: 11px;">
                Puntos: {n} | dt: {delta_str}
            </div>
            <div style="margin-top: 4px; color: #555; font-size: 10px;">
                OFFLINE - NO TRACKING
            </div>
        </div>
        """

    # ------------------------------------------------------------------
    # Tutorial HUD estilo videojuego
    # ------------------------------------------------------------------

    @staticmethod
    def _build_tutorial_hud(dataset: PingDataset, visual: VisualConfig) -> str:
        alias = dataset.target_alias.upper()
        n = dataset.total_after_clean
        delta_str = TacticalMapGenerator._format_timespan(dataset.records)
        has_pred = "ACTIVA" if dataset.prediction else "N/A (min 3 pings)"

        return f"""
        <div style="
            position: fixed; top: 20px; right: 20px; z-index: 9999;
            background: rgba(8, 8, 12, 0.94);
            padding: 18px 20px; border-radius: 8px;
            border: 1px solid {visual.color_secundario};
            font-family: 'Courier New', monospace; color: #c8c8c8;
            font-size: 12px; width: 260px;
            box-shadow: 0 0 30px rgba(0, 255, 255, 0.08), inset 0 0 30px rgba(0, 0, 0, 0.5);
            line-height: 1.7;
        ">
            <div style="
                text-align: center; margin-bottom: 14px;
                border-bottom: 1px solid {visual.color_secundario}44;
                padding-bottom: 10px;
            ">
                <div style="
                    font-size: 11px; color: {visual.color_secundario};
                    letter-spacing: 3px; font-weight: bold;
                ">[ TUTORIAL TACTICO ]</div>
                <div style="font-size: 10px; color: #555; margin-top: 4px; letter-spacing: 1px;">
                    MAPA INTERACTIVO - v{__version__}
                </div>
            </div>

            <div style="margin-bottom: 12px;">
                <div style="color: {visual.color_secundario}; font-size: 11px;
                            letter-spacing: 2px; margin-bottom: 4px;">>> MISION</div>
                <div style="padding-left: 6px; font-size: 11px;">
                    Target: <span style="color: {visual.color_principal}; font-weight: bold;">{alias}</span><br>
                    Pings: <span style="color: #fff;">{n}</span><br>
                    Ventana: <span style="color: #fff;">{delta_str}</span><br>
                    Prediccion: <span style="color: {PREDICT_COLOR};">{has_pred}</span>
                </div>
            </div>

            <div style="margin-bottom: 12px;">
                <div style="color: {visual.color_secundario}; font-size: 11px;
                            letter-spacing: 2px; margin-bottom: 4px;">>> CONTROLES</div>
                <table style="font-size: 11px; line-height: 1.9;">
                    <tr><td style="color: #888; width: 70px;">Click</td>
                        <td>Abrir info del ping</td></tr>
                    <tr><td style="color: #888;">Rueda</td>
                        <td>Zoom in/out</td></tr>
                    <tr><td style="color: #888;">Arrastrar</td>
                        <td>Mover mapa</td></tr>
                    <tr><td style="color: #888;">Hover</td>
                        <td>Ver numero de ping</td></tr>
                    <tr><td style="color: #FFD700;">[EDITAR]</td>
                        <td>Click agrega ping en mapa</td></tr>
                    <tr><td style="color: #FFD700;">[MOVER]</td>
                        <td>Click ping, luego mapa</td></tr>
                    <tr><td style="color: #FFD700;">[PREDECIR]</td>
                        <td>Recalcula proyeccion manual</td></tr>
                    <tr><td style="color: #FFD700;">[RESET]</td>
                        <td>Restaura datos originales</td></tr>
                </table>
            </div>

            <div style="margin-bottom: 12px;">
                <div style="color: {visual.color_secundario}; font-size: 11px;
                            letter-spacing: 2px; margin-bottom: 4px;">>> SIMBOLOGIA</div>
                <div style="padding-left: 6px; font-size: 11px;">
                    <span style="color: {visual.color_principal};">---</span> Ruta del objetivo<br>
                    <span style="color: {visual.color_secundario};">- - -</span> Cobertura estimada<br>
                    <span style="color: {PREDICT_COLOR};">o--</span> Prediccion ML<br>
                    <span style="color: {visual.color_principal};">#01</span> Ping con indice<br>
                    <span style="color: #FF073A;">*</span> Inicio / Fin de ruta
                </div>
            </div>

            <div style="
                border-top: 1px solid {visual.color_secundario}33;
                padding-top: 8px;
            ">
                <div style="color: {visual.color_secundario}; font-size: 11px;
                            letter-spacing: 2px; margin-bottom: 4px;">>> TIP TACTICO</div>
                <div style="font-size: 11px; color: #888; padding-left: 6px; font-style: italic;">
                    "Use [MOVER] para reposicionar pings: active,
                    click sobre el ping, luego click en la nueva
                    ubicacion. Use [PREDECIR] tras cada cambio."
                </div>
            </div>

            <div style="
                margin-top: 12px; text-align: center;
                font-size: 9px; color: #333; letter-spacing: 1px;
                border-top: 1px solid #222; padding-top: 6px;
            ">
                OFFLINE - SIN TRACKING - DATOS LOCALES
            </div>
        </div>
        """

    # ------------------------------------------------------------------
    # JavaScript de edicion en vivo
    # ------------------------------------------------------------------

    @staticmethod
    def _build_live_edit_js(dataset: PingDataset, visual: VisualConfig) -> str:
        """Genera el bloque JavaScript para edicion en vivo en el mapa."""
        col1 = visual.color_principal
        col2 = visual.color_secundario
        data_json = json.dumps(dataset.to_dicts())
        alias = dataset.target_alias.upper()

        return f"""
<script>
// ================================================================
// PING-MAP TACTICO — MODO EDICION EN VIVO v{__version__}
// ================================================================

var PING_DATA = {data_json};
var NEXT_INDEX = PING_DATA.length + 1;
var EDIT_MODE = false;
var PREDICT_COLOR = "{PREDICT_COLOR}";
var COLOR_MAIN = "{col1}";
var COLOR_SEC = "{col2}";
var TARGET_ALIAS = "{alias}";
var predCircle = null, predMarker = null, predLine = null, predLabel = null;

// ---- Toggle modo edicion ----
function toggleEditMode() {{
    EDIT_MODE = !EDIT_MODE;
    var btn = document.getElementById("btn-editar");
    if (EDIT_MODE) {{
        btn.style.background = "{col1}";
        btn.style.borderColor = "{col1}";
        btn.innerHTML = "EDITANDO";
        document.getElementById("map").style.cursor = "crosshair";
    }} else {{
        btn.style.background = "rgba(13,13,13,0.85)";
        btn.style.borderColor = "{col2}";
        btn.innerHTML = "EDITAR";
        document.getElementById("map").style.cursor = "";
    }}
}}

// ---- Toggle tema ----
function toggleTheme() {{
    var btn = document.getElementById("btn-tema");
    var isDark = btn.getAttribute("data-theme") === "dark";
    var tiles = document.querySelectorAll("img.leaflet-tile-loaded");
    // Recargar pagina con nuevo tile
    var current = window.location.href.split("?")[0];
    var theme = isDark ? "light" : "dark";
    window.location.href = current + "?theme=" + theme;
}}

// Aplicar tema al cargar
(function() {{
    var params = new URLSearchParams(window.location.search);
    var theme = params.get("theme");
    if (theme === "light") {{
        // Cambiar tile layer via JS
        var mapEl = document.querySelector(".leaflet-container");
        if (mapEl && mapEl._leaflet_id) {{
            // Intentar cambiar tiles (requiere acceso a mapa)
            // Si no es posible, el usuario recarga manual
        }}
    }}
}})();

// ---- Prediccion en JavaScript ----
function predecir(puntos) {{
    if (puntos.length < 3) return null;

    var n = Math.min(5, puntos.length);
    var muestras = puntos.slice(-n);

    var vLats = [], vLons = [], deltas = [];
    for (var i = 1; i < muestras.length; i++) {{
        var dt = (new Date(muestras[i].timestamp) - new Date(muestras[i-1].timestamp)) / 60000;
        if (dt <= 0) continue;
        vLats.push((muestras[i].lat - muestras[i-1].lat) / dt);
        vLons.push((muestras[i].lon - muestras[i-1].lon) / dt);
        deltas.push(dt);
    }}
    if (vLats.length === 0) return null;

    var totalW = 0;
    for (var i = 0; i < vLats.length; i++) totalW += (i + 1);
    var avgVlat = 0, avgVlon = 0;
    for (var i = 0; i < vLats.length; i++) {{
        avgVlat += (i + 1) * vLats[i];
        avgVlon += (i + 1) * vLons[i];
    }}
    avgVlat /= totalW;
    avgVlon /= totalW;
    var avgDt = deltas.reduce(function(a,b){{return a+b;}}, 0) / deltas.length;

    var last = puntos[puntos.length - 1];
    return {{
        lat: last.lat + avgVlat * avgDt,
        lon: last.lon + avgVlon * avgDt,
        confidence: 0.005,
        deltaMin: Math.round(avgDt),
        n: muestras.length
    }};
}}

// ---- Dibujar prediccion en mapa ----
function dibujarPrediccion(mapa, pred, ultimo) {{
    // Limpiar anteriores
    if (predCircle) mapa.removeLayer(predCircle);
    if (predMarker) mapa.removeLayer(predMarker);
    if (predLine) mapa.removeLayer(predLine);
    if (predLabel) mapa.removeLayer(predLabel);

    if (!pred) return;

    var radioMts = pred.confidence * 111320;

    predCircle = L.circle([pred.lat, pred.lon], {{
        radius: radioMts,
        color: PREDICT_COLOR,
        fill: true,
        fillColor: PREDICT_COLOR,
        fillOpacity: 0.08,
        weight: 1.5,
        dashArray: "4,6"
    }}).addTo(mapa);

    predLine = L.polyline([
        [ultimo.lat, ultimo.lon],
        [pred.lat, pred.lon]
    ], {{
        color: PREDICT_COLOR,
        weight: 2,
        opacity: 0.5,
        dashArray: "8,8"
    }}).addTo(mapa);

    predMarker = L.circleMarker([pred.lat, pred.lon], {{
        radius: 10,
        color: PREDICT_COLOR,
        fill: true,
        fillColor: PREDICT_COLOR,
        fillOpacity: 0.6,
        weight: 2
    }}).bindPopup(
        '<div style="font-family:Courier New,monospace;background:#0D0D0D;color:#e0e0e0;padding:12px 14px;border-left:3px solid '+PREDICT_COLOR+';font-size:13px;">' +
        '<div style="color:'+PREDICT_COLOR+';font-weight:bold;font-size:14px;margin-bottom:8px;">PREDICCION</div>' +
        '<table style="font-size:12px;line-height:1.8;">' +
        '<tr><td style="color:#888;padding-right:10px;">Latitud</td><td style="color:'+PREDICT_COLOR+';">'+pred.lat.toFixed(6)+'</td></tr>' +
        '<tr><td style="color:#888;">Longitud</td><td style="color:'+PREDICT_COLOR+';">'+pred.lon.toFixed(6)+'</td></tr>' +
        '<tr><td style="color:#888;">Radio confianza</td><td>+/- '+Math.round(radioMts)+'m</td></tr>' +
        '<tr><td style="color:#888;">Ventana estimada</td><td>~'+pred.deltaMin+' min</td></tr>' +
        '<tr><td style="color:#888;">Muestras</td><td>'+pred.n+' pings</td></tr>' +
        '</table></div>'
    ).addTo(mapa);

    predLabel = L.marker([pred.lat, pred.lon], {{
        icon: L.divIcon({{
            className: "",
            html: '<div style="font-family:Courier New,monospace;font-size:11px;font-weight:bold;color:'+PREDICT_COLOR+';text-shadow:0 0 8px #000,0 0 4px '+PREDICT_COLOR+'aa;transform:translate(-50%,-170%);pointer-events:none;background:rgba(0,0,0,0.75);padding:2px 7px;border-radius:2px;border:1px solid '+PREDICT_COLOR+';letter-spacing:1px;">PREDICTED</div>'
        }})
    }}).addTo(mapa);
}}

// ---- Agregar ping manual ----
function agregarPing(lat, lng) {{
    var now = new Date();
    var ts = now.getFullYear() + "-" +
             String(now.getMonth()+1).padStart(2,"0") + "-" +
             String(now.getDate()).padStart(2,"0") + " " +
             String(now.getHours()).padStart(2,"0") + ":" +
             String(now.getMinutes()).padStart(2,"0") + ":00";

    var telefono = prompt("Telefono:", PING_DATA.length > 0 ? PING_DATA[0].phone_number : "+52 555 0000");
    if (!telefono) return;
    var cellId = prompt("Cell ID:", PING_DATA.length > 0 ? PING_DATA[0].cell_id : "CELL-MX-MANUAL-01");
    if (!cellId) return;
    var dur = prompt("Duracion (seg):", "15.0");
    if (!dur) return;
    dur = parseFloat(dur) || 15.0;

    var nuevo = {{
        lat: lat,
        lon: lng,
        timestamp: ts,
        phone_number: telefono,
        cell_id: cellId,
        duration: dur,
        index: NEXT_INDEX++
    }};
    PING_DATA.push(nuevo);
    actualizarMapa();
}}

// ---- Actualizar mapa completo ----
function actualizarMapa() {{
    var mapEl = document.querySelector(".leaflet-container");
    if (!mapEl || !mapEl._leaflet_id) return;
    var mapa = window._pingMap;
    if (!mapa) return;

    // Ordenar por timestamp
    PING_DATA.sort(function(a,b) {{
        return new Date(a.timestamp) - new Date(b.timestamp);
    }});
    for (var i = 0; i < PING_DATA.length; i++) PING_DATA[i].index = i + 1;

    // Limpiar capas anteriores (mantener tiles)
    mapa.eachLayer(function(layer) {{
        if (layer instanceof L.Polyline || layer instanceof L.CircleMarker ||
            layer instanceof L.Marker || layer instanceof L.Circle) {{
            mapa.removeLayer(layer);
        }}
    }});

    // Linea principal
    var coords = PING_DATA.map(function(p) {{ return [p.lat, p.lon]; }});
    L.polyline(coords, {{
        color: COLOR_MAIN, weight: 4, opacity: 0.85, smoothFactor: 1.2
    }}).addTo(mapa);

    // Linea secundaria
    L.polyline(coords, {{
        color: COLOR_SEC, weight: 2, opacity: 0.3, dashArray: "5,10", smoothFactor: 1.2
    }}).addTo(mapa);

    // Marcadores
    for (var i = 0; i < PING_DATA.length; i++) {{
        var p = PING_DATA[i];
        var color = (i % 2 === 0) ? COLOR_MAIN : COLOR_SEC;
        var size = 7 + ((i === 0 || i === PING_DATA.length - 1) ? 3 : 0);

        L.circleMarker([p.lat, p.lon], {{
            radius: size, color: color, fill: true,
            fillColor: color, fillOpacity: 0.9, weight: 1.5
        }}).bindPopup(
            '<div style="font-family:Courier New,monospace;background:#0D0D0D;color:#e0e0e0;padding:12px 14px;border-left:3px solid '+COLOR_MAIN+';font-size:13px;">' +
            '<div style="color:'+COLOR_MAIN+';font-weight:bold;font-size:14px;margin-bottom:8px;"># PING #' + p.index + '</div>' +
            '<table style="font-size:12px;line-height:1.8;">' +
            '<tr><td style="color:#888;padding-right:10px;">Timestamp</td><td style="color:'+COLOR_SEC+';">'+p.timestamp+'</td></tr>' +
            '<tr><td style="color:#888;">Telefono</td><td>'+p.phone_number+'</td></tr>' +
            '<tr><td style="color:#888;">Cell ID</td><td style="color:'+COLOR_MAIN+';">'+p.cell_id+'</td></tr>' +
            '<tr><td style="color:#888;">Duracion</td><td>'+p.duration+'s</td></tr>' +
            '<tr><td style="color:#888;">Coordenadas</td><td style="font-size:11px;color:#aaa;">'+p.lat.toFixed(6)+', '+p.lon.toFixed(6)+'</td></tr>' +
            '</table></div>'
        ).bindTooltip("Ping #" + p.index).addTo(mapa);

        // Indice numerado
        L.marker([p.lat, p.lon], {{
            icon: L.divIcon({{
                className: "",
                html: '<div style="font-family:Courier New,monospace;font-size:12px;font-weight:bold;color:'+COLOR_SEC+';text-shadow:0 0 8px '+COLOR_SEC+'cc,0 0 3px #000;transform:translate(-50%,-50%);pointer-events:none;background:rgba(13,13,13,0.7);padding:2px 6px;border-radius:3px;border:1px solid '+COLOR_SEC+';">' + String(p.index).padStart(2,"0") + '</div>'
            }})
        }}).addTo(mapa);
    }}

    // Prediccion
    var pred = predecir(PING_DATA);
    if (pred && PING_DATA.length >= 3) {{
        dibujarPrediccion(mapa, pred, PING_DATA[PING_DATA.length - 1]);
    }}

    // Actualizar HUD
    var hud = document.querySelector("[id^=html_]");
    // No reemplazamos todo el hud, solo actualizamos valores clave
    var spans = document.querySelectorAll("[style*='color: #fff']");
    // Si se quiere actualizar, se puede recargar (simple)
    // Por ahora, el usuario puede recargar pagina para ver cambios en HUD
}}

// ---- Inicializar ----
document.addEventListener("DOMContentLoaded", function() {{
    // Guardar referencia al mapa
    var mapEl = document.querySelector(".leaflet-container");
    if (mapEl) {{
        // Esperar a que leaflet inicialice
        var checkMap = setInterval(function() {{
            if (window._pingMap) {{
                clearInterval(checkMap);
                // Click handler para modo edicion
                window._pingMap.on("click", function(e) {{
                    if (EDIT_MODE) {{
                        agregarPing(e.latlng.lat, e.latlng.lng);
                    }}
                }});
            }}
        }}, 500);
    }}
}});

// Exponer mapa globalmente (folium lo asigna a variable global)
(function() {{
    var check = setInterval(function() {{
        for (var k in window) {{
            if (k.startsWith("map_") && window[k] instanceof L.Map) {{
                window._pingMap = window[k];
                clearInterval(check);
                break;
            }}
        }}
    }}, 300);
}})();
</script>

<!-- Barra de herramientas flotante -->
<div style="
    position: fixed; top: 20px; left: 50%; transform: translateX(-50%);
    z-index: 9999; display: flex; gap: 8px;
    font-family: 'Courier New', monospace;
">
    <button id="btn-editar" onclick="toggleEditMode()" style="
        background: rgba(13,13,13,0.85);
        color: #e0e0e0; border: 1px solid {col2};
        padding: 8px 18px; border-radius: 4px;
        font-family: 'Courier New', monospace;
        font-size: 12px; font-weight: bold;
        letter-spacing: 1px; cursor: pointer;
        text-transform: uppercase;
    ">EDITAR</button>

    <button id="btn-tema" data-theme="dark" onclick="toggleTheme()" style="
        background: rgba(13,13,13,0.85);
        color: #e0e0e0; border: 1px solid #888;
        padding: 8px 18px; border-radius: 4px;
        font-family: 'Courier New', monospace;
        font-size: 12px; font-weight: bold;
        letter-spacing: 1px; cursor: pointer;
        text-transform: uppercase;
    ">TEMA</button>

    <button onclick="window.location.reload()" style="
        background: rgba(13,13,13,0.85);
        color: #e0e0e0; border: 1px solid #555;
        padding: 8px 18px; border-radius: 4px;
        font-family: 'Courier New', monospace;
        font-size: 12px; font-weight: bold;
        letter-spacing: 1px; cursor: pointer;
        text-transform: uppercase;
    ">RECARGAR</button>
</div>
"""

    @staticmethod
    def _inject_live_edit_js(html_path: str, dataset: PingDataset, visual: VisualConfig) -> None:
        """Inyecta el bloque JS de edicion en vivo dentro del HTML generado."""
        import re
        col1 = visual.color_principal
        col2 = visual.color_secundario
        data_json = json.dumps(dataset.to_dicts())
        alias = dataset.target_alias.upper()
        n = dataset.total_after_clean

        js_block = TacticalMapGenerator._build_live_edit_js(data_json, col1, col2, alias, n)

        with open(html_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Insertar antes de </html> (despues del script de inicializacion de folium)
        modified = content.replace("</html>", js_block + "\n</html>", 1)

        with open(html_path, "w", encoding="utf-8") as f:
            f.write(modified)

    @staticmethod
    def _build_live_edit_js(
        data_json: str, col1: str, col2: str, alias: str, n_pings: int
    ) -> str:
        """Genera el bloque HTML+JS para edicion en vivo en el mapa."""
        return f"""
<!-- PING-MAP: Editor en vivo -->
<script>
// ================================================================
// PING-MAP TACTICO — MODO EDICION EN VIVO v{__version__}
// ================================================================
var PING_DATA = {data_json};
var INITIAL_DATA = JSON.parse(JSON.stringify({data_json}));
var NEXT_INDEX = PING_DATA.length + 1;
var EDIT_MODE = false;
var MOVE_MODE = false;
var MOVING_INDEX = -1;
var PRED_COLOR = "{PREDICT_COLOR}";
var COL1 = "{col1}";
var COL2 = "{col2}";
var TARGET = "{alias}";

function toggleEditMode() {{
    EDIT_MODE = !EDIT_MODE;
    MOVE_MODE = false; MOVING_INDEX = -1;
    if (document.getElementById("btn-mover")) document.getElementById("btn-mover").innerHTML = "[MOVER]";
    var btn = document.getElementById("btn-editar");
    if (EDIT_MODE) {{
        btn.style.background = COL1; btn.style.borderColor = COL1;
        btn.innerHTML = "[EDITANDO]";
        document.querySelector(".leaflet-container").style.cursor = "crosshair";
    }} else {{
        btn.style.background = "rgba(13,13,13,0.85)"; btn.style.borderColor = COL2;
        btn.innerHTML = "[EDITAR]";
        document.querySelector(".leaflet-container").style.cursor = "";
    }}
}}

function toggleMoveMode() {{
    MOVE_MODE = !MOVE_MODE;
    MOVING_INDEX = -1;
    EDIT_MODE = false;
    if (document.getElementById("btn-editar")) document.getElementById("btn-editar").innerHTML = "[EDITAR]";
    var btn = document.getElementById("btn-mover");
    if (MOVE_MODE) {{
        btn.style.background = "#FFD700"; btn.style.borderColor = "#FFD700"; btn.style.color = "#000";
        btn.innerHTML = "[MOVIENDO]";
        document.querySelector(".leaflet-container").style.cursor = "pointer";
    }} else {{
        btn.style.background = "rgba(13,13,13,0.85)"; btn.style.borderColor = "#FFD700"; btn.style.color = "#e0e0e0";
        btn.innerHTML = "[MOVER]";
        document.querySelector(".leaflet-container").style.cursor = "";
    }}
    actualizarMapa();
}}

// ---- PREDICCION AVANZADA ----
// Usa regresion lineal + aceleracion para estimar:
//   s(t) = s0 + v0*t + 0.5*a*t^2
// donde v0 = velocidad inicial, a = aceleracion
// El radio de confianza usa R^2 del ajuste lineal

function predecir(puntos) {{
    if (puntos.length < 3) return null;

    var n = Math.min(6, puntos.length);
    var m = puntos.slice(-n);

    // Convertir a segundos desde el primer punto
    var t0 = new Date(m[0].timestamp).getTime();
    var X = [], Ylat = [], Ylon = [];
    for (var i = 0; i < m.length; i++) {{
        var t = (new Date(m[i].timestamp).getTime() - t0) / 60000;
        X.push(t);
        Ylat.push(m[i].lat);
        Ylon.push(m[i].lon);
    }}

    if (X.length < 2) return null;

    // ---- Regresion lineal para latitud ----
    var nP = X.length;
    var sumX = 0, sumYl = 0, sumYln = 0, sumX2 = 0, sumXYl = 0, sumXYln = 0;
    for (var i = 0; i < nP; i++) {{
        sumX += X[i];
        sumYl += Ylat[i];
        sumYln += Ylon[i];
        sumX2 += X[i] * X[i];
        sumXYl += X[i] * Ylat[i];
        sumXYln += X[i] * Ylon[i];
    }}
    var pendLat = (nP * sumXYl - sumX * sumYl) / (nP * sumX2 - sumX * sumX);
    var pendLon = (nP * sumXYln - sumX * sumYln) / (nP * sumX2 - sumX * sumX);
    var intLat = (sumYl - pendLat * sumX) / nP;
    var intLon = (sumYln - pendLon * sumX) / nP;

    // ---- Calcular aceleracion (segunda derivada con diferencias finitas) ----
    var accLat = 0, accLon = 0, nAcc = 0;
    for (var i = 2; i < nP; i++) {{
        var dt1 = X[i] - X[i-1];
        var dt2 = X[i-1] - X[i-2];
        if (dt1 <= 0 || dt2 <= 0) continue;
        var v1_lat = (Ylat[i] - Ylat[i-1]) / dt1;
        var v0_lat = (Ylat[i-1] - Ylat[i-2]) / dt2;
        var v1_lon = (Ylon[i] - Ylon[i-1]) / dt1;
        var v0_lon = (Ylon[i-1] - Ylon[i-2]) / dt2;
        var dt_avg = (dt1 + dt2) / 2;
        accLat += (v1_lat - v0_lat) / dt_avg;
        accLon += (v1_lon - v0_lon) / dt_avg;
        nAcc++;
    }}
    if (nAcc > 0) {{ accLat /= nAcc; accLon /= nAcc; }}

    // ---- Proyectar ----
    var ultT = X[nP - 1];
    var ultLat = Ylat[nP - 1];
    var ultLon = Ylon[nP - 1];
    var velLat = pendLat;
    var velLon = pendLon;

    var dtProy = X.length > 1 ? (X[nP-1] - X[0]) / (nP - 1) : 20;
    var tProy = ultT + dtProy;

    var predLat = ultLat + velLat * dtProy + 0.5 * accLat * dtProy * dtProy;
    var predLon = ultLon + velLon * dtProy + 0.5 * accLon * dtProy * dtProy;

    // ---- R^2 como medida de confianza ----
    var mediaLat = sumYl / nP;
    var mediaLon = sumYln / nP;
    var ssRes = 0, ssTot = 0;
    for (var i = 0; i < nP; i++) {{
        var estLat = intLat + pendLat * X[i];
        var estLon = intLon + pendLon * X[i];
        ssRes += (Ylat[i] - estLat) * (Ylat[i] - estLat) + (Ylon[i] - estLon) * (Ylon[i] - estLon);
        ssTot += (Ylat[i] - mediaLat) * (Ylat[i] - mediaLat) + (Ylon[i] - mediaLon) * (Ylon[i] - mediaLon);
    }}
    var rSq = ssTot > 0 ? Math.max(0, 1 - ssRes / ssTot) : 0.5;

    // Confianza: si R^2 es alto (buen ajuste lineal), radio pequeno.
    // Si R^2 es bajo (trayectoria erratica), radio grande.
    // Rango: 0.001 (R^2=1) a 0.03 (R^2=0)
    var confianza = Math.max(0.001, 0.03 * (1 - rSq));
    // Factor de amplificacion por distancia proyectada
    confianza *= (1 + 0.5 * dtProy / 60);

    // Desviacion estandar residual para radio mas realista
    var stdRes = nP > 2 ? Math.sqrt(ssRes / (nP - 2)) : 0.002;
    confianza = Math.max(confianza, stdRes * 2);

    return {{
        lat: predLat,
        lon: predLon,
        conf: Math.min(confianza, 0.05),
        dm: Math.round(dtProy),
        n: n,
        rSq: rSq,
        vel: Math.sqrt(velLat*velLat + velLon*velLon) * 111320 * 60,
        acc: Math.sqrt(accLat*accLat + accLon*accLon) * 111320 * 3600
    }};
}}

// ---- DIBUJAR PREDICCION CON CONO DE INCERTIDUMBRE ----
function dibujarPred(mapa, pred, ult) {{
    // Limpiar capas anteriores
    if (window._predCapa) {{
        window._predCapa.eachLayer(function(l) {{ mapa.removeLayer(l); }});
    }}
    if (!pred) return;

    var capa = L.layerGroup();
    var rm = pred.conf * 111320;

    // Linea de proyeccion
    L.polyline([[ult.lat,ult.lon],[pred.lat,pred.lon]], {{
        color: PRED_COLOR, weight: 2, opacity: 0.6, dashArray: "6,6"
    }}).addTo(capa);

    // Cono de incertidumbre (dos lineas divergentes)
    var angle = Math.atan2(pred.lon - ult.lon, pred.lat - ult.lat);
    var spread = 0.3; // ~17 grados de apertura
    var coneLen = pred.conf * 111320 * 1.5;
    var leftLat = ult.lat + coneLen * Math.cos(angle - spread) / 111320;
    var leftLon = ult.lon + coneLen * Math.sin(angle - spread) / 111320;
    var rightLat = ult.lat + coneLen * Math.cos(angle + spread) / 111320;
    var rightLon = ult.lon + coneLen * Math.sin(angle + spread) / 111320;
    L.polyline([[ult.lat,ult.lon],[leftLat,leftLon]], {{
        color: PRED_COLOR, weight: 1, opacity: 0.25, dashArray: "2,4"
    }}).addTo(capa);
    L.polyline([[ult.lat,ult.lon],[rightLat,rightLon]], {{
        color: PRED_COLOR, weight: 1, opacity: 0.25, dashArray: "2,4"
    }}).addTo(capa);

    // Arco del cono
    var arcPoints = [];
    for (var a = -spread; a <= spread; a += 0.05) {{
        var pLat = ult.lat + coneLen * Math.cos(angle + a) / 111320;
        var pLon = ult.lon + coneLen * Math.sin(angle + a) / 111320;
        arcPoints.push([pLat, pLon]);
    }}
    if (arcPoints.length > 1) {{
        L.polyline(arcPoints, {{
            color: PRED_COLOR, weight: 1, opacity: 0.2, dashArray: "2,4"
        }}).addTo(capa);
    }}

    // Circulo de confianza en el punto estimado
    L.circle([pred.lat, pred.lon], {{
        radius: rm, color: PRED_COLOR, fill: true,
        fillColor: PRED_COLOR, fillOpacity: 0.06,
        weight: 1.5, dashArray: "4,6"
    }}).addTo(capa);

    // Marcador principal
    L.circleMarker([pred.lat, pred.lon], {{
        radius: 10, color: PRED_COLOR, fill: true,
        fillColor: PRED_COLOR, fillOpacity: 0.6, weight: 2
    }}).bindPopup(
        '<div style="font-family:Courier New,monospace;background:#0D0D0D;color:#e0e0e0;padding:12px 14px;border-left:3px solid '+PRED_COLOR+';font-size:13px;">' +
        '<div style="color:'+PRED_COLOR+';font-weight:bold;font-size:14px;margin-bottom:8px;">PREDICCION</div>' +
        '<table style="font-size:12px;line-height:1.8;">' +
        '<tr><td style="color:#888;padding-right:10px;">Latitud</td><td style="color:'+PRED_COLOR+';">'+pred.lat.toFixed(6)+'</td></tr>' +
        '<tr><td style="color:#888;">Longitud</td><td style="color:'+PRED_COLOR+';">'+pred.lon.toFixed(6)+'</td></tr>' +
        '<tr><td style="color:#888;">Radio confianza</td><td>+/- '+Math.round(rm)+'m</td></tr>' +
        '<tr><td style="color:#888;">Ventana</td><td>~'+pred.dm+' min</td></tr>' +
        '<tr><td style="color:#888;">Velocidad</td><td>'+(pred.vel>1000?(pred.vel/1000).toFixed(1)+' km/h':pred.vel.toFixed(0)+' m/min')+'</td></tr>' +
        '<tr><td style="color:#888;">Aceleracion</td><td>'+(pred.acc>1000?(pred.acc/1000).toFixed(2)+' km/h/min':pred.acc.toFixed(2)+' m/min/min')+'</td></tr>' +
        '<tr><td style="color:#888;">Ajuste R^2</td><td>'+(pred.rSq*100).toFixed(0)+'%</td></tr>' +
        '<tr><td style="color:#888;">Muestras</td><td>'+pred.n+' pings</td></tr>' +
        '</table>' +
        '<div style="margin-top:6px;font-size:10px;color:#555;">Regresion lineal + aceleracion</div></div>'
    ).addTo(capa);

    // Etiqueta PREDICTED
    L.marker([pred.lat, pred.lon], {{
        icon: L.divIcon({{
            className: "",
            html: '<div style="font-family:Courier New,monospace;font-size:11px;font-weight:bold;color:'+PRED_COLOR+';text-shadow:0 0 8px #000,0 0 4px '+PRED_COLOR+'aa;transform:translate(-50%,-170%);pointer-events:none;background:rgba(0,0,0,0.75);padding:2px 7px;border-radius:2px;border:1px solid '+PRED_COLOR+';letter-spacing:1px;">PREDICTED</div>'
        }})
    }}).addTo(capa);

    capa.addTo(mapa);
    window._predCapa = capa;
}}

// ---- AGREGAR PING MANUAL ----
function agregarPing(lat, lng) {{
    var now = new Date();
    var ts = now.getFullYear()+'-'+String(now.getMonth()+1).padStart(2,'0')+'-'+String(now.getDate()).padStart(2,'0')+' '+String(now.getHours()).padStart(2,'0')+':'+String(now.getMinutes()).padStart(2,'0')+':00';
    var tel = prompt("Telefono:", PING_DATA.length>0 ? PING_DATA[0].phone_number : "+52 555 0000");
    if (!tel) return;
    var cid = prompt("Cell ID:", PING_DATA.length>0 ? PING_DATA[0].cell_id : "CELL-MX-MANUAL-01");
    if (!cid) return;
    var d = prompt("Duracion (seg):", "15.0");
    if (!d) return;
    d = parseFloat(d) || 15;
    PING_DATA.push({{ lat:lat, lon:lng, timestamp:ts, phone_number:tel, cell_id:cid, duration:d, index:NEXT_INDEX++ }});
    actualizarMapa();
}}

// ---- RESET (restaura datos originales SIN recargar pagina) ----
function resetMapa() {{
    if (!confirm("Restaurar datos originales? Se perderan los pings agregados.")) return;
    PING_DATA = JSON.parse(JSON.stringify(INITIAL_DATA));
    NEXT_INDEX = PING_DATA.length + 1;
    actualizarMapa();
}}

// ---- ACTUALIZAR MAPA COMPLETO ----
function actualizarMapa() {{
    var mapa = window._pingMap;
    if (!mapa) return;

    PING_DATA.sort(function(a,b){{ return new Date(a.timestamp)-new Date(b.timestamp); }});
    PING_DATA.forEach(function(p,i){{ p.index=i+1; }});

    // Remover solo capas de datos (no tiles)
    mapa.eachLayer(function(l) {{
        if (l instanceof L.Polyline || l instanceof L.CircleMarker ||
            l instanceof L.Marker || l instanceof L.Circle)
            mapa.removeLayer(l);
    }});
    if (window._predCapa) {{
        window._predCapa.eachLayer(function(l) {{ mapa.removeLayer(l); }});
        delete window._predCapa;
    }}

    if (PING_DATA.length === 0) return;

    var coords = PING_DATA.map(function(p){{ return [p.lat,p.lon]; }});

    // Ruta principal
    L.polyline(coords, {{ color:COL1, weight:4, opacity:0.85, smoothFactor:1.2 }}).addTo(mapa);
    // Corredor de cobertura
    L.polyline(coords, {{ color:COL2, weight:2, opacity:0.3, dashArray:"5,10", smoothFactor:1.2 }}).addTo(mapa);

    // Marcadores
    PING_DATA.forEach(function(p,i) {{
        var c = (i%2===0)?COL1:COL2;
        var s = 7+((i===0||i===PING_DATA.length-1)?3:0);
        var isSelected = (MOVE_MODE && MOVING_INDEX === i);
        var markerColor = isSelected ? "#FFFFFF" : c;
        var markerSize = isSelected ? s + 4 : s;

        var cm = L.circleMarker([p.lat,p.lon], {{
            radius: markerSize, color: markerColor, fill: true,
            fillColor: markerColor, fillOpacity: 0.9, weight: isSelected ? 3 : 1.5
        }})
            .bindPopup(
                '<div style="font-family:Courier New,monospace;background:#0D0D0D;color:#e0e0e0;padding:12px 14px;border-left:3px solid '+COL1+';font-size:13px;">' +
                '<div style="color:'+COL1+';font-weight:bold;font-size:14px;margin-bottom:8px;"># PING #'+p.index+'</div>' +
                '<table style="font-size:12px;line-height:1.8;">' +
                '<tr><td style="color:#888;padding-right:10px;">Timestamp</td><td style="color:'+COL2+';">'+p.timestamp+'</td></tr>' +
                '<tr><td style="color:#888;">Telefono</td><td>'+p.phone_number+'</td></tr>' +
                '<tr><td style="color:#888;">Cell ID</td><td style="color:'+COL1+';">'+p.cell_id+'</td></tr>' +
                '<tr><td style="color:#888;">Duracion</td><td>'+p.duration+'s</td></tr>' +
                '<tr><td style="color:#888;">Coordenadas</td><td style="font-size:11px;color:#aaa;">'+p.lat.toFixed(6)+', '+p.lon.toFixed(6)+'</td></tr>' +
                '</table></div>'
            ).bindTooltip("Ping #"+p.index).addTo(mapa);

        // Click handler para MOVE mode (seleccionar punto)
        cm.on("click", function(idx) {{
            return function(e) {{
                if (MOVE_MODE) {{
                    MOVING_INDEX = idx;
                    L.DomEvent.stopPropagation(e);
                    actualizarMapa();
                }}
            }};
        }}(i));

        L.marker([p.lat,p.lon], {{
            icon: L.divIcon({{
                className: "",
                html: '<div style="font-family:Courier New,monospace;font-size:12px;font-weight:bold;color:'+COL2+';text-shadow:0 0 8px '+COL2+'cc,0 0 3px #000;transform:translate(-50%,-50%);pointer-events:none;background:rgba(13,13,13,0.7);padding:2px 6px;border-radius:3px;border:1px solid '+COL2+';">'+String(p.index).padStart(2,"0")+'</div>'
            }})
        }}).addTo(mapa);
    }});

    // Prediccion
    var pred = predecir(PING_DATA);
    dibujarPred(mapa, pred, PING_DATA[PING_DATA.length-1]);
}}

// ---- INICIALIZACION ----
(function() {{
    var chk = setInterval(function() {{
        for (var k in window) {{
            if (k.startsWith("map_") && window[k] instanceof L.Map) {{
                window._pingMap = window[k];
                window._pingMap.on("click", function(e) {{
                    if (EDIT_MODE) {{
                        agregarPing(e.latlng.lat, e.latlng.lng);
                    }} else if (MOVE_MODE && MOVING_INDEX >= 0) {{
                        PING_DATA[MOVING_INDEX].lat = e.latlng.lat;
                        PING_DATA[MOVING_INDEX].lon = e.latlng.lng;
                        MOVING_INDEX = -1;
                        actualizarMapa();
                    }}
                }});
                clearInterval(chk);
                break;
            }}
        }}
    }}, 300);
}})();
</script>

<div style="position:fixed;top:20px;left:50%;transform:translateX(-50%);z-index:9999;display:flex;gap:8px;font-family:'Courier New',monospace;">
    <button id="btn-editar" onclick="toggleEditMode()" style="background:rgba(13,13,13,0.85);color:#e0e0e0;border:1px solid {col2};padding:8px 18px;border-radius:4px;font-family:'Courier New',monospace;font-size:12px;font-weight:bold;letter-spacing:1px;cursor:pointer;text-transform:uppercase;">[EDITAR]</button>
    <button id="btn-mover" onclick="toggleMoveMode()" style="background:rgba(13,13,13,0.85);color:#e0e0e0;border:1px solid #FFD700;padding:8px 18px;border-radius:4px;font-family:'Courier New',monospace;font-size:12px;font-weight:bold;letter-spacing:1px;cursor:pointer;text-transform:uppercase;">[MOVER]</button>
    <button onclick="actualizarMapa()" style="background:rgba(13,13,13,0.85);color:#e0e0e0;border:1px solid {PREDICT_COLOR};padding:8px 18px;border-radius:4px;font-family:'Courier New',monospace;font-size:12px;font-weight:bold;letter-spacing:1px;cursor:pointer;text-transform:uppercase;">[PREDECIR]</button>
    <button onclick="resetMapa()" style="background:rgba(13,13,13,0.85);color:#e0e0e0;border:1px solid #888;padding:8px 18px;border-radius:4px;font-family:'Courier New',monospace;font-size:12px;font-weight:bold;letter-spacing:1px;cursor:pointer;text-transform:uppercase;">[RESET]</button>
</div>
"""

    @staticmethod
    def _format_timespan(records: List[PingRecord]) -> str:
        if len(records) < 2:
            return "N/A"
        delta = records[-1].timestamp - records[0].timestamp
        total_minutes = int(delta.total_seconds() // 60)
        hours, minutes = divmod(total_minutes, 60)
        if hours > 0:
            return f"{hours}h {minutes}m"
        return f"{minutes}m"


# ---------------------------------------------------------------------------
# 6. ORQUESTADOR PRINCIPAL
# ---------------------------------------------------------------------------


class PingMapTactico:
    """Orquestador principal del sistema."""

    @staticmethod
    def run_interactive() -> None:
        CLI.mostrar_banner()
        visual_config = VisualConfig()
        dataset: Optional[PingDataset] = None

        while True:
            opcion = CLI.menu_principal()

            if opcion == "1":
                ruta = CLI.solicitar_csv()
                if ruta is None:
                    continue
                alias = CLI.solicitar_alias()
                try:
                    dataset = DataLoader.from_csv(ruta, alias=alias)
                    print(f"\n   [+] CSV cargado: {dataset.total_raw} registros.")
                except (ValueError, FileNotFoundError) as e:
                    print(f"\n   [!] Error: {e}")
                    dataset = None
                    CLI.pausa()
                    continue
                break

            elif opcion == "2":
                ruta = CLI.explorar_data_dir()
                if ruta is None:
                    continue
                alias = CLI.solicitar_alias()
                try:
                    dataset = DataLoader.from_csv(ruta, alias=alias)
                    print(f"\n   [+] CSV cargado: {dataset.total_raw} registros desde data/.")
                except (ValueError, FileNotFoundError) as e:
                    print(f"\n   [!] Error: {e}")
                    dataset = None
                    CLI.pausa()
                    continue
                break

            elif opcion == "3":
                ciudad = CLI.seleccionar_ciudad()
                if ciudad is None:
                    continue
                alias = CLI.solicitar_alias()
                dataset = DataLoader.generate_mock(ciudad, alias=alias)
                print(f"\n   [+] Simulacion generada: {dataset.total_raw} pings en {ciudad['nombre']}.")
                break

            elif opcion == "4":
                visual_config = CLI.configurar_visual()
                CLI.pausa()

            elif opcion == "5":
                CLI.mostrar_ayuda()
                CLI.pausa()

            elif opcion == "0":
                print("\n   Saliendo...")
                sys.exit(0)

            else:
                print("\n   [!] Opcion invalida.")
                CLI.pausa()

        if dataset is None or dataset.is_empty:
            log.error("No hay datos para procesar. Abortando.")
            sys.exit(1)

        print("\n" + "-" * 58)
        log.info("Procesando datos...")
        dataset = DataProcessor.process(dataset)

        if dataset.is_empty:
            log.error("No hay datos validos para generar el mapa.")
            sys.exit(1)

        log.info("Calculando prediccion de siguiente ping...")
        dataset.prediction = Predictor.predict(dataset.records)

        start = time.time()
        log.info("Generando mapa tactico...")
        output_path = TacticalMapGenerator.generate(dataset, visual=visual_config)
        elapsed = time.time() - start

        CLI.resumen_final(output_path, dataset, elapsed)

    @staticmethod
    def run_directo(csv_path: str) -> None:
        CLI.mostrar_banner()
        alias = CLI.solicitar_alias()

        try:
            dataset = DataLoader.from_csv(csv_path, alias=alias)
        except (ValueError, FileNotFoundError) as e:
            log.error("Error al cargar CSV: %s", e)
            sys.exit(1)

        dataset = DataProcessor.process(dataset)
        if dataset.is_empty:
            log.error("No hay datos validos para generar el mapa.")
            sys.exit(1)

        dataset.prediction = Predictor.predict(dataset.records)

        start = time.time()
        output_path = TacticalMapGenerator.generate(dataset)
        elapsed = time.time() - start

        CLI.resumen_final(output_path, dataset, elapsed)


# ---------------------------------------------------------------------------
# 7. ENTRY POINT
# ---------------------------------------------------------------------------


def main() -> None:
    os.makedirs(DATA_DIR, exist_ok=True)

    if len(sys.argv) > 1:
        PingMapTactico.run_directo(sys.argv[1])
    else:
        PingMapTactico.run_interactive()


if __name__ == "__main__":
    main()
