#!/usr/bin/env python3
"""
WormEye — Visualizacion geoespacial de registros de antenas celulares (CDR).

Procesa archivos CSV con conexiones a antenas y genera un mapa interactivo
HTML con la ruta cronologica de un telefono y prediccion del siguiente punto.
Funciona 100% offline.

Requerimientos:
    pip install pandas folium

Uso:
    python ping_map_tactico.py
    python ping_map_tactico.py -i data/registros.csv
    python ping_map_tactico.py -i datos.csv -o ruta.html
    python ping_map_tactico.py --ciudad santiago --seed 42

Columnas requeridas en el CSV:
    lat, lon, timestamp, phone_number, cell_id, duration
"""

from __future__ import annotations

import argparse
import csv
import logging
import math
import os
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import folium
import pandas as pd

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------
COLUMNAS_REQUERIDAS: tuple[str, ...] = (
    "lat", "lon", "timestamp", "phone_number", "cell_id", "duration"
)

TILE: str = "CartoDB dark_matter"
COLOR_RUTA: str = "#2563EB"
COLOR_PREDICCION: str = "#F59E0B"
GROSOR_RUTA: int = 4
OPACIDAD_RUTA: float = 0.8
RADIO_MARCADOR: int = 7
OPACIDAD_MARCADOR: float = 0.85
VENTANA_PREDICCION: int = 5
ARCHIVO_SALIDA: str = "wormeye_map.html"
ARCHIVO_MOCK: str = "mock_data.csv"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("wormeye")


# ---------------------------------------------------------------------------
# Ciudades para simulacion
# ---------------------------------------------------------------------------
CIUDADES: dict[str, dict[str, Any]] = {
    "concepcion": {
        "nombre": "Concepcion, Chile",
        "ruta": [
            (-36.8269, -73.0503),
            (-36.8280, -73.0470),
            (-36.8285, -73.0431),
            (-36.8300, -73.0380),
            (-36.8250, -73.0360),
            (-36.8194, -73.0458),
            (-36.8160, -73.0500),
            (-36.8119, -73.0564),
            (-36.8150, -73.0620),
            (-36.8250, -73.0620),
            (-36.8305, -73.0650),
            (-36.8270, -73.0550),
            (-36.8220, -73.0420),
        ],
        "phone_numbers": [
            "+56912345678", "+56987654321", "+56944332211",
            "+56978899001", "+56961234567", "+56933445566",
        ],
        "cell_ids": [
            "ENTEL_CONCE_001", "ENTEL_CONCE_002",
            "MOVISTAR_CONCE_001", "MOVISTAR_CONCE_002",
            "CLARO_CONCE_001", "CLARO_CONCE_002",
            "WOM_CONCE_001", "WOM_CONCE_002",
        ],
    },
    "santiago": {
        "nombre": "Santiago, Chile",
        "ruta": [
            (-33.4378, -70.6504),
            (-33.4400, -70.6480),
            (-33.4450, -70.6420),
            (-33.4500, -70.6350),
            (-33.4550, -70.6280),
            (-33.4600, -70.6200),
            (-33.4650, -70.6150),
            (-33.4700, -70.6100),
            (-33.4750, -70.6050),
        ],
        "phone_numbers": [
            "+56911223344", "+56955667788", "+56999001122",
            "+56933445566", "+56977889900", "+56922334455",
        ],
        "cell_ids": [
            "ENTEL_STGO_001", "MOVISTAR_STGO_001",
            "CLARO_STGO_001", "WOM_STGO_001",
            "ENTEL_STGO_002", "MOVISTAR_STGO_002",
        ],
    },
    "valparaiso": {
        "nombre": "Valparaiso, Chile",
        "ruta": [
            (-33.0472, -71.6127),
            (-33.0440, -71.6180),
            (-33.0400, -71.6240),
            (-33.0360, -71.6300),
            (-33.0320, -71.6360),
            (-33.0300, -71.6400),
            (-33.0350, -71.6450),
            (-33.0400, -71.6400),
            (-33.0450, -71.6300),
            (-33.0500, -71.6200),
        ],
        "phone_numbers": [
            "+56912345678", "+56987654321", "+56944332211",
            "+56978899001", "+56961234567",
        ],
        "cell_ids": [
            "ENTEL_VALPO_001", "MOVISTAR_VALPO_001",
            "CLARO_VALPO_001", "WOM_VALPO_001",
        ],
    },
}


# ---------------------------------------------------------------------------
# Generador de datos de simulacion
# ---------------------------------------------------------------------------
class SimuladorDatos:
    """Genera datasets sinteticos para pruebas sin datos reales."""

    CIUDADES: dict[str, dict[str, Any]] = CIUDADES

    @classmethod
    def listar_ciudades(cls) -> list[str]:
        return list(cls.CIUDADES.keys())

    @classmethod
    def _jitter(cls, lat: float, lon: float, radio: float = 0.0015) -> tuple[float, float]:
        lat = lat + random.uniform(-radio, radio)
        lon = lon + random.uniform(-radio, radio)
        return round(lat, 6), round(lon, 6)

    @classmethod
    def generar(
        cls,
        ciudad: str = "concepcion",
        num_puntos: int = 40,
        archivo_salida: str = ARCHIVO_MOCK,
        fecha_base: datetime | None = None,
    ) -> str:
        """
        Genera un CSV simulado.

        Args:
            ciudad: Clave de ciudad en CIUDADES.
            num_puntos: Numero de registros.
            archivo_salida: Ruta de salida del CSV.
            fecha_base: Fecha/hora base para los timestamps.

        Returns:
            Ruta al archivo generado.
        """
        if ciudad not in cls.CIUDADES:
            msg = f"Ciudad no disponible: {ciudad}. Opciones: {', '.join(cls.listar_ciudades())}"
            raise ValueError(msg)

        cfg = cls.CIUDADES[ciudad]
        ruta_base = cfg["ruta"]
        phone = random.choice(cfg["phone_numbers"])
        base = fecha_base or datetime(2026, 6, 27, 8, 0, 0)

        log.info(
            "Generando simulacion: %s | %d registros | %s",
            cfg["nombre"], num_puntos, archivo_salida,
        )

        registros: list[dict[str, Any]] = []
        for i in range(num_puntos):
            idx = min(i // 3, len(ruta_base) - 1)
            lat, lon = cls._jitter(ruta_base[idx][0], ruta_base[idx][1])
            ts = base + timedelta(minutes=i * 3 + random.randint(0, 2))
            registros.append({
                "lat": lat,
                "lon": lon,
                "timestamp": ts.strftime("%Y-%m-%d %H:%M:%S"),
                "phone_number": phone,
                "cell_id": random.choice(cfg["cell_ids"]),
                "duration": round(random.uniform(3, 300), 1),
            })

        with Path(archivo_salida).open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(COLUMNAS_REQUERIDAS))
            writer.writeheader()
            writer.writerows(registros)

        log.info("Simulacion generada: %s", archivo_salida)
        return archivo_salida


# ---------------------------------------------------------------------------
# Carga y validacion de datos
# ---------------------------------------------------------------------------
class CargadorDatos:
    """Lee y valida el archivo CSV de entrada."""

    @staticmethod
    def cargar(ruta: str) -> pd.DataFrame:
        """
        Carga un CSV y verifica las columnas requeridas.

        Args:
            ruta: Ruta al archivo CSV.

        Returns:
            DataFrame con los datos cargados.

        Raises:
            FileNotFoundError: Si el archivo no existe.
            ValueError: Si faltan columnas obligatorias o el archivo es ilegible.
        """
        path = Path(ruta)
        if not path.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {ruta}")

        log.info("Cargando: %s", ruta)

        try:
            df = pd.read_csv(path, dtype={"phone_number": str, "cell_id": str, "duration": float})
        except Exception as exc:
            raise ValueError(f"Error al leer CSV: {exc}") from exc

        columnas_presentes = set(df.columns)
        faltantes = [c for c in COLUMNAS_REQUERIDAS if c not in columnas_presentes]
        if faltantes:
            raise ValueError(
                f"Columnas requeridas faltantes: {faltantes}. "
                f"Debe incluir: {', '.join(COLUMNAS_REQUERIDAS)}"
            )

        log.info("Registros cargados: %d", len(df))
        return df


# ---------------------------------------------------------------------------
# Procesamiento
# ---------------------------------------------------------------------------
class ProcesadorDatos:
    """Limpia, normaliza y ordena los registros."""

    @staticmethod
    def procesar(df: pd.DataFrame) -> pd.DataFrame:
        """
        Pipeline de limpieza:
          1. Convierte timestamp a datetime
          2. Filtra coordenadas fuera de rango
          3. Elimina duplicados exactos
          4. Ordena por timestamp ascendente
          5. Numera secuencialmente los puntos

        Args:
            df: DataFrame crudo.

        Returns:
            DataFrame procesado.
        """
        log.info("Procesando %d registros...", len(df))
        df = df.copy()

        df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
        nulos = df["timestamp"].isna().sum()
        if nulos:
            log.warning("Descartando %d registros con timestamp invalido", nulos)
            df = df.dropna(subset=["timestamp"])

        df["lat"] = pd.to_numeric(df["lat"], errors="coerce")
        df["lon"] = pd.to_numeric(df["lon"], errors="coerce")
        coords_validas = df["lat"].between(-90, 90) & df["lon"].between(-180, 180)
        invalidas = (~coords_validas).sum()
        if invalidas:
            log.warning("Descartando %d registros con coordenadas invalidas", invalidas)
            df = df[coords_validas]

        antes = len(df)
        df = df.drop_duplicates()
        dups = antes - len(df)
        if dups:
            log.info("Duplicados eliminados: %d", dups)

        df = df.sort_values("timestamp", ascending=True).reset_index(drop=True)
        df["ping_num"] = range(1, len(df) + 1)
        df["timestamp_str"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
        df["timestamp_epoch"] = (
            (df["timestamp"] - pd.Timestamp("1970-01-01")) // pd.Timedelta("1s")
        ).astype("int64")

        log.info("Procesados: %d registros validos", len(df))
        return df


# ---------------------------------------------------------------------------
# Algebra lineal para regresion polinomial
# ---------------------------------------------------------------------------
class AlgebraLineal:
    """
    Operaciones de algebra lineal para resolver minimos cuadrados
    polinomiales sin dependencias externas.
    """

    @staticmethod
    def transpuesta(A: list[list[float]]) -> list[list[float]]:
        """Retorna A^T."""
        return [list(col) for col in zip(*A, strict=False)]

    @staticmethod
    def multiplicar(A: list[list[float]], B: list[list[float]]) -> list[list[float]]:
        """Multiplica dos matrices (A * B)."""
        m, n, p = len(A), len(B), len(B[0]) if B else 0
        return [
            [sum(A[i][k] * B[k][j] for k in range(n)) for j in range(p)]
            for i in range(m)
        ]

    @staticmethod
    def determinante_2x2(A: list[list[float]]) -> float:
        """det(A) para matriz 2x2."""
        return A[0][0] * A[1][1] - A[0][1] * A[1][0]

    @staticmethod
    def determinante_3x3(A: list[list[float]]) -> float:
        """det(A) para matriz 3x3 usando expansion por cofactores."""
        return (
            A[0][0] * (A[1][1] * A[2][2] - A[1][2] * A[2][1])
            - A[0][1] * (A[1][0] * A[2][2] - A[1][2] * A[2][0])
            + A[0][2] * (A[1][0] * A[2][1] - A[1][1] * A[2][0])
        )

    @staticmethod
    def inversa_2x2(A: list[list[float]]) -> list[list[float]]:
        """A^-1 para matriz 2x2 usando adjunta / determinante."""
        det = AlgebraLineal.determinante_2x2(A)
        if abs(det) < 1e-15:
            raise ValueError(f"Matriz singular (det={det})")
        return [
            [A[1][1] / det, -A[0][1] / det],
            [-A[1][0] / det, A[0][0] / det],
        ]

    @staticmethod
    def inversa_3x3(A: list[list[float]]) -> list[list[float]]:
        """A^-1 para matriz 3x3 usando adjunta / determinante."""
        det = AlgebraLineal.determinante_3x3(A)
        if abs(det) < 1e-15:
            raise ValueError(f"Matriz singular (det={det})")
        inv_det = 1.0 / det
        return [
            [
                (A[1][1] * A[2][2] - A[1][2] * A[2][1]) * inv_det,
                (A[0][2] * A[2][1] - A[0][1] * A[2][2]) * inv_det,
                (A[0][1] * A[1][2] - A[0][2] * A[1][1]) * inv_det,
            ],
            [
                (A[1][2] * A[2][0] - A[1][0] * A[2][2]) * inv_det,
                (A[0][0] * A[2][2] - A[0][2] * A[2][0]) * inv_det,
                (A[0][2] * A[1][0] - A[0][0] * A[1][2]) * inv_det,
            ],
            [
                (A[1][0] * A[2][1] - A[1][1] * A[2][0]) * inv_det,
                (A[0][1] * A[2][0] - A[0][0] * A[2][1]) * inv_det,
                (A[0][0] * A[1][1] - A[0][1] * A[1][0]) * inv_det,
            ],
        ]

    @classmethod
    def resolver_minimos_cuadrados(
        cls, X: list[list[float]], y: list[float]
    ) -> list[float]:
        """
        Resuelve β = (X^T X)^-1 X^T y usando algebra lineal.

        Args:
            X: Matriz de diseno (n x m).
            y: Vector objetivo (n).

        Returns:
            Vector de coeficientes β (m).

        Raises:
            ValueError: Si la matriz X^T X es singular.
        """
        Xt = cls.transpuesta(X)
        XtX = cls.multiplicar(Xt, X)
        n = len(XtX)

        if n == 2:
            XtX_inv = cls.inversa_2x2(XtX)
        elif n == 3:
            XtX_inv = cls.inversa_3x3(XtX)
        else:
            raise ValueError(f"Dimension no soportada: {n}")

        Xty = cls.multiplicar(Xt, [[v] for v in y])
        beta_mat = cls.multiplicar(XtX_inv, Xty)
        return [row[0] for row in beta_mat]


# ---------------------------------------------------------------------------
# Prediccion de movimiento con algebra lineal
# ---------------------------------------------------------------------------
class PredictorMovimiento:
    """
    Predice la siguiente ubicacion usando regresion polinomial (grado 1 o 2)
    resuelta mediante algebra lineal. Selecciona automaticamente el modelo
    con mejor ajuste (R²).
    """

    @staticmethod
    def _r2(y_real: list[float], y_pred: list[float]) -> float:
        media = sum(y_real) / len(y_real)
        ss_res = sum((a - b) ** 2 for a, b in zip(y_real, y_pred, strict=False))
        ss_tot = sum((a - media) ** 2 for a in y_real)
        return 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 0.0

    @staticmethod
    def _r2_ajustado(r2: float, n: int, p: int) -> float:
        """R² ajustado que penaliza numero de parametros."""
        if n <= p + 1:
            return r2
        return 1.0 - (1.0 - r2) * (n - 1) / (n - p - 1)

    @classmethod
    def _evaluar_modelo(
        cls, t_norm: list[float], valores: list[float], grado: int
    ) -> tuple[list[float], list[float], float]:
        """
        Ajusta un polinomio de grado `grado` y retorna coeficientes,
        valores predichos y R² ajustado.
        """
        X = [[ti ** g for g in range(grado + 1)] for ti in t_norm]
        beta = AlgebraLineal.resolver_minimos_cuadrados(X, valores)
        pred = [sum(beta[g] * (ti ** g) for g in range(grado + 1)) for ti in t_norm]
        r2 = cls._r2(valores, pred)
        r2_adj = cls._r2_ajustado(r2, len(valores), grado)
        return beta, pred, r2_adj

    @classmethod
    def predecir(cls, df: pd.DataFrame, ventana: int = VENTANA_PREDICCION) -> dict[str, Any] | None:
        """
        Predice el siguiente punto con regresion polinomial matricial.

        Args:
            df: DataFrame procesado (incluye timestamp_epoch).
            ventana: Ventana de muestras para el ajuste.

        Returns:
            Dict con lat, lon, timestamp_str, confianza (R²), velocidad,
            aceleracion, angulo, modelo (lineal/cuadratico), radio_confianza,
            muestras; o None si hay < 2 puntos.
        """
        if len(df) < 2:
            return None

        segmento = df.tail(min(ventana, len(df)))
        t_raw = segmento["timestamp_epoch"].astype(float).tolist()
        lats = segmento["lat"].astype(float).tolist()
        lons = segmento["lon"].astype(float).tolist()

        t0 = t_raw[0]
        t_rel = [ti - t0 for ti in t_raw]
        t_center = sum(t_rel) / len(t_rel)
        t_norm = [tr - t_center for tr in t_rel]

        # --- Modelo lineal (grado 1) ---
        beta_lat_1, _, r2_lat_1 = cls._evaluar_modelo(t_norm, lats, 1)
        beta_lon_1, _, r2_lon_1 = cls._evaluar_modelo(t_norm, lons, 1)
        r2_1 = (r2_lat_1 + r2_lon_1) / 2.0

        # --- Modelo cuadratico (grado 2) si hay >= 3 puntos ---
        grado = 1
        beta_lat = beta_lat_1
        beta_lon = beta_lon_1
        r2 = r2_1
        aceleracion = 0.0

        if len(t_norm) >= 3:
            try:
                beta_lat_2, _, r2_lat_2 = cls._evaluar_modelo(t_norm, lats, 2)
                beta_lon_2, _, r2_lon_2 = cls._evaluar_modelo(t_norm, lons, 2)
                r2_2 = (r2_lat_2 + r2_lon_2) / 2.0
                if r2_2 > r2_1:
                    grado = 2
                    beta_lat = beta_lat_2
                    beta_lon = beta_lon_2
                    r2 = r2_2
            except ValueError:
                pass

        # --- Proyeccion ---
        ultimo_t_norm = t_norm[-1]
        intervalo = (t_rel[-1] - t_rel[0]) / max(len(t_rel) - 1, 1)
        t_next_rel = t_rel[-1] + max(intervalo, 60)
        t_next_norm = t_next_rel - t_center

        if grado == 1:
            lat_pred = beta_lat[0] + beta_lat[1] * t_next_norm
            lon_pred = beta_lon[0] + beta_lon[1] * t_next_norm
            v_lat = beta_lat[1]
            v_lon = beta_lon[1]
            aceleracion = 0.0
        else:
            lat_pred = beta_lat[0] + beta_lat[1] * t_next_norm + beta_lat[2] * t_next_norm ** 2
            lon_pred = beta_lon[0] + beta_lon[1] * t_next_norm + beta_lon[2] * t_next_norm ** 2
            v_lat = beta_lat[1] + 2 * beta_lat[2] * t_next_norm
            v_lon = beta_lon[1] + 2 * beta_lon[2] * t_next_norm
            aceleracion = math.sqrt((2 * beta_lat[2]) ** 2 + (2 * beta_lon[2]) ** 2)
            # Si la prediccion cuadratica extrapola mas alla de 3x el rango de los datos,
            # se descarta y se usa el modelo lineal (menos propenso a sobreajuste)
            rango_lat = max(t_norm) - min(t_norm) if len(t_norm) > 1 else 1.0
            rango_lon = rango_lat
            porc_extrap = (t_next_norm - t_norm[-1]) / max(rango_lat, 1.0)
            ult_lat, ult_lon = lats[-1], lons[-1]
            dist_extrapolacion = max(abs(lat_pred - ult_lat), abs(lon_pred - ult_lon))
            if dist_extrapolacion > 0.03 or porc_extrap > 2.0:
                lat_pred = beta_lat_1[0] + beta_lat_1[1] * t_next_norm
                lon_pred = beta_lon_1[0] + beta_lon_1[1] * t_next_norm
                v_lat = beta_lat_1[1]
                v_lon = beta_lon_1[1]
                aceleracion = 0.0
                grado = 1
                r2 = r2_1

        velocidad = math.sqrt(v_lat ** 2 + v_lon ** 2)
        angulo = math.degrees(math.atan2(v_lon, v_lat))
        radio_confianza = max(0.001, 0.012 * (1.0 - r2) + 0.002)

        ts_pred = datetime(1970, 1, 1) + timedelta(seconds=t0 + t_next_rel)

        return {
            "lat": round(lat_pred, 6),
            "lon": round(lon_pred, 6),
            "timestamp": ts_pred,
            "timestamp_str": ts_pred.strftime("%Y-%m-%d %H:%M:%S"),
            "confianza": round(r2 * 100, 1),
            "velocidad": round(velocidad, 6),
            "aceleracion": round(aceleracion, 8),
            "angulo": round(angulo, 1),
            "radio_confianza": round(radio_confianza, 5),
            "modelo": "cuadratico" if grado == 2 else "lineal",
            "muestras": len(segmento),
        }


# ---------------------------------------------------------------------------
# Generacion del mapa
# ---------------------------------------------------------------------------
class GeneradorMapa:
    """Construye el mapa HTML interactivo con ruta y prediccion."""

    @staticmethod
    def _color_gradiente(idx: int, total: int) -> str:
        if total <= 1:
            return COLOR_RUTA
        proporcion = idx / (total - 1)
        r = int(37 + proporcion * (37 - 99))
        g = int(99 + proporcion * (99 - 211))
        b = int(235 + proporcion * (235 - 255))
        return f"#{max(0, min(255, r)):02x}{max(0, min(255, g)):02x}{max(0, min(255, b)):02x}"

    @classmethod
    def generar(
        cls,
        df: pd.DataFrame,
        ruta_salida: str = ARCHIVO_SALIDA,
    ) -> str:
        """
        Genera el mapa HTML con ruta y prediccion.

        Args:
            df: DataFrame procesado.
            ruta_salida: Ruta del archivo HTML de salida.

        Returns:
            Ruta absoluta del archivo generado.
        """
        if df.empty:
            raise ValueError("No hay datos para generar el mapa.")

        prediccion = PredictorMovimiento.predecir(df)

        log.info("Generando mapa con %d puntos...", len(df))
        if prediccion:
            log.info(
                "Prediccion: (%.6f, %.6f) | confianza: %.1f%% | velocidad: %.4f",
                prediccion["lat"], prediccion["lon"],
                prediccion["confianza"], prediccion["velocidad"],
            )

        centro = [df["lat"].mean(), df["lon"].mean()]

        mapa = folium.Map(
            location=centro,
            zoom_start=14,
            tiles=TILE,
            attr="CartoDB",
            control_scale=True,
        )

        coordenadas = df[["lat", "lon"]].values.tolist()
        folium.PolyLine(
            locations=coordenadas,
            color=COLOR_RUTA,
            weight=GROSOR_RUTA,
            opacity=OPACIDAD_RUTA,
            smooth_factor=0.5,
        ).add_to(mapa)

        total = len(df)
        for _, row in df.iterrows():
            color = cls._color_gradiente(row["ping_num"] - 1, total)

            popup_html = (
                f"<div style='font-family: monospace; background: #1a1a1a; color: #ddd; padding: 10px; "
                f"border-left: 3px solid {COLOR_RUTA}; min-width: 210px;'>"
                f"<b style='color: {COLOR_RUTA};'>#{row['ping_num']}</b> | "
                f"{row['timestamp_str']}<br>"
                f"<b>Telefono:</b> {row['phone_number']}<br>"
                f"<b>Celda:</b> {row['cell_id']}<br>"
                f"<b>Duracion:</b> {row['duration']}s"
                f"</div>"
            )

            folium.CircleMarker(
                location=[row["lat"], row["lon"]],
                radius=RADIO_MARCADOR,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=OPACIDAD_MARCADOR,
                popup=folium.Popup(popup_html, max_width=400),
                tooltip=f"#{row['ping_num']} — {row['timestamp_str']}",
            ).add_to(mapa)

        if prediccion:
            ultimo = df.iloc[-1]
            folium.PolyLine(
                locations=[
                    [ultimo["lat"], ultimo["lon"]],
                    [prediccion["lat"], prediccion["lon"]],
                ],
                color=COLOR_PREDICCION,
                weight=2,
                opacity=0.6,
                dash_array="6, 6",
            ).add_to(mapa)

            icon_html = (
                f"<div style='"
                f"width: 16px; height: 16px; "
                f"background: {COLOR_PREDICCION}; "
                f"border: 2px solid #fff; "
                f"border-radius: 2px; "
                f"transform: rotate(45deg); "
                f"box-shadow: 0 0 8px {COLOR_PREDICCION};"
                f"'></div>"
            )
            folium.Marker(
                location=[prediccion["lat"], prediccion["lon"]],
                icon=folium.DivIcon(html=icon_html, icon_size=(20, 20), icon_anchor=(10, 10)),
                popup=folium.Popup(
                    f"<div style='font-family: monospace; background: #1a1a1a; color: #ddd; padding: 10px; "
                    f"border-left: 3px solid {COLOR_PREDICCION}; min-width: 220px;'>"
                    f"<b style='color: {COLOR_PREDICCION};'>PREDICCION</b><br>"
                    f"<b>Lat:</b> {prediccion['lat']}<br>"
                    f"<b>Lon:</b> {prediccion['lon']}<br>"
                    f"<b>Estimado:</b> {prediccion['timestamp_str']}<br>"
                    f"<b>Confianza:</b> {prediccion['confianza']}%<br>"
                    f"<b>Modelo:</b> {prediccion['modelo']}<br>"
                    f"<b>Velocidad:</b> {prediccion['velocidad']} °/s<br>"
                    f"<b>Aceleracion:</b> {prediccion['aceleracion']} °/s²<br>"
                    f"<b>Direccion:</b> {prediccion['angulo']}°<br>"
                    f"<b>Muestras:</b> {prediccion['muestras']}<br>"
                    f"<b>Radio error:</b> {prediccion['radio_confianza']}°"
                    f"</div>",
                    max_width=400,
                ),
                tooltip="Prediccion — click para detalles",
            ).add_to(mapa)

            folium.Circle(
                location=[prediccion["lat"], prediccion["lon"]],
                radius=prediccion["radio_confianza"] * 111320,
                color=COLOR_PREDICCION,
                fill=True,
                fill_color=COLOR_PREDICCION,
                fill_opacity=0.1,
                weight=1,
                opacity=0.4,
                dash_array="4, 4",
            ).add_to(mapa)

        # ------------------------------------------------------------------
        # Sidebar de pings (derecha) + CSS + JS de sincronizacion
        # ------------------------------------------------------------------
        items_sidebar = []
        for _, row in df.iterrows():
            c = cls._color_gradiente(row["ping_num"] - 1, total)
            items_sidebar.append(
                f'<div class="ws-row" data-ping="{row["ping_num"]}">'
                f'<div class="ws-top">'
                f'<span class="ws-num" style="color:{c};">#{row["ping_num"]}</span>'
                f'<span class="ws-time">{row["timestamp_str"]}</span>'
                f'</div>'
                f'<div class="ws-bot">'
                f'<span class="ws-coord">{row["lat"]:.4f}, {row["lon"]:.4f}</span>'
                f'<span class="ws-cell">{row["cell_id"]}</span>'
                f'</div>'
                f'</div>'
            )

        pred_html = ""
        if prediccion:
            pred_html = (
                f'<span class="ws-pred" style="color:{COLOR_PREDICCION};">'
                f'Pred: {prediccion["confianza"]}%</span>'
            )

        sidebar_html = (
            f'<div id="wormeye-sidebar">'
            f'<div id="ws-header">'
            f'<span style="color:{COLOR_RUTA};font-weight:bold;">WormEye</span>'
            f'<span style="color:#555;margin-left:8px;">{total} pings</span>'
            f'{pred_html}'
            f'</div>'
            f'<div id="ws-body">{"".join(items_sidebar)}</div>'
            f'</div>'
        )

        sidebar_css = f"""
        <style>
        #wormeye-sidebar {{
            position: fixed; top: 0; right: 0; width: 380px; height: 100vh;
            background: #0d1117; z-index: 99999;
            font-family: 'Consolas','Courier New',monospace; font-size: 11px;
            border-left: 1px solid #30363d;
            display: flex; flex-direction: column;
            box-shadow: -4px 0 12px rgba(0,0,0,0.5);
        }}
        #ws-header {{
            padding: 12px 16px; font-size: 13px; font-weight: 600;
            border-bottom: 1px solid #30363d;
            background: #161b22; display: flex; align-items: center; gap: 8px;
        }}
        .ws-pred {{ margin-left: auto; font-size: 11px; }}
        #ws-body {{ flex: 1; overflow-y: auto; padding: 2px 0; }}
        .ws-row {{
            padding: 7px 16px; cursor: pointer;
            border-bottom: 1px solid #21262d;
            transition: background 0.12s;
            display: flex; flex-direction: column; gap: 2px;
        }}
        .ws-row:hover {{ background: #1c2128; }}
        .ws-row.ws-active {{ background: #0d2b4e; border-left: 3px solid {COLOR_RUTA}; }}
        .ws-top {{ display: flex; align-items: center; gap: 10px; }}
        .ws-num {{ font-weight: bold; font-size: 12px; min-width: 32px; }}
        .ws-time {{ color: #8b949e; font-size: 11px; }}
        .ws-bot {{ display: flex; align-items: center; gap: 10px; margin-left: 4px; }}
        .ws-coord {{ color: #58a6ff; font-size: 10px; }}
        .ws-cell {{ color: #6e7681; font-size: 10px; }}
        #ws-body::-webkit-scrollbar {{ width: 5px; }}
        #ws-body::-webkit-scrollbar-track {{ background: #0d1117; }}
        #ws-body::-webkit-scrollbar-thumb {{ background: #30363d; border-radius: 3px; }}
        @media (max-width: 900px) {{
            #wormeye-sidebar {{ width: 100vw; height: 45vh; top: auto; bottom: 0; border-left: none; border-top: 1px solid #30363d; }}
        }}
        </style>
        """

        sidebar_js = """
        <script>
        (function() {
            var ws = document.getElementById('wormeye-sidebar');
            if (!ws) return;
            function findMap() {
                for (var k in window) {
                    try {
                        var v = window[k];
                        if (v && v.getContainer && v.getContainer().classList.contains('leaflet-container'))
                            return v;
                    } catch(e) {}
                }
                return null;
            }
            var mv = findMap();
            if (!mv) return;
            var c = mv.getContainer();
            var p = c.parentNode;
            if (p) {
                p.style.width = 'calc(100% - 380px)';
                p.style.float = 'left';
                p.style.height = '100vh';
                setTimeout(function() { mv.invalidateSize(); }, 80);
            }
            var pm = {};
            mv.eachLayer(function(l) {
                if (l instanceof L.CircleMarker) {
                    var t = l.getTooltip();
                    if (t) {
                        var txt = typeof t.getContent() === 'string' ? t.getContent() : '';
                        var m = txt.match(/^#(\\d+)/);
                        if (m) pm[parseInt(m[1])] = l;
                    }
                }
            });
            document.querySelectorAll('.ws-row').forEach(function(r) {
                r.addEventListener('click', function() {
                    var n = parseInt(this.dataset.ping);
                    var mk = pm[n];
                    if (mk) {
                        mv.flyTo(mk.getLatLng(), 17, {duration:0.5});
                        setTimeout(function() { mk.openPopup(); }, 600);
                        document.querySelectorAll('.ws-row').forEach(function(x) { x.classList.remove('ws-active'); });
                        this.classList.add('ws-active');
                    }
                });
            });
            for (var n in pm) {
                if (pm.hasOwnProperty(n)) {
                    pm[n].on('click', function() {
                        var t = this.getTooltip();
                        if (!t) return;
                        var txt = typeof t.getContent() === 'string' ? t.getContent() : '';
                        var m = txt.match(/^#(\\d+)/);
                        if (m) {
                            var num = parseInt(m[1]);
                            document.querySelectorAll('.ws-row').forEach(function(x) { x.classList.remove('ws-active'); });
                            var row = document.querySelector('.ws-row[data-ping="' + num + '"]');
                            if (row) { row.classList.add('ws-active'); row.scrollIntoView({behavior:'smooth',block:'center'}); }
                        }
                    });
                }
            }
        })();
        </script>
        """

        mapa.get_root().header.add_child(folium.Element(sidebar_css))
        mapa.get_root().html.add_child(folium.Element(sidebar_html))
        mapa.get_root().html.add_child(folium.Element(sidebar_js))

        ruta_abs = str(Path(ruta_salida).resolve())
        mapa.save(ruta_abs)
        log.info("Mapa generado: %s", ruta_abs)
        return ruta_abs


# ---------------------------------------------------------------------------
# Orquestador
# ---------------------------------------------------------------------------
class WormEye:
    """Orquestador principal de WormEye."""

    @classmethod
    def ejecutar(
        cls,
        ruta_entrada: str | None = None,
        ruta_salida: str = ARCHIVO_SALIDA,
        ciudad: str = "concepcion",
        seed: int | None = None,
    ) -> None:
        """
        Ejecuta el flujo completo: carga, procesamiento, prediccion y mapa.

        Args:
            ruta_entrada: Ruta al CSV. Si es None, genera mock_data.csv.
            ruta_salida: Ruta del HTML de salida.
            ciudad: Ciudad para simulacion.
            seed: Semilla para random (resultados reproducibles).
        """
        if seed is not None:
            random.seed(seed)

        if os.name == "nt":
            os.system("color")
        print()
        print(
            f"  \033[38;5;33m▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄▄\033[0m\n"
            f"  \033[38;5;33m█\033[0m  \033[38;5;39mW\033[38;5;45mo\033[38;5;51mr\033[38;5;50mm\033[38;5;49mE\033[38;5;48my\033[38;5;47me\033[0m"
            f"  \033[38;5;33m│\033[0m  \033[38;5;240mv1.0.0\033[0m           "
            f"  \033[38;5;33m█\033[0m\n"
            f"  \033[38;5;33m█\033[0m  \033[38;5;245mgeolocalizacion celular CDR\033[0m"
            f"        \033[38;5;33m█\033[0m\n"
            f"  \033[38;5;33m▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀\033[0m"
        )
        print()

        if ruta_entrada is None:
            SimuladorDatos.generar(ciudad=ciudad)
            ruta_entrada = ARCHIVO_MOCK
            log.info("Modo simulacion: usando %s", ruta_entrada)

        try:
            df_crudo = CargadorDatos.cargar(ruta_entrada)
        except (FileNotFoundError, ValueError) as exc:
            log.error("Error de carga: %s", exc)
            sys.exit(1)

        try:
            df_proc = ProcesadorDatos.procesar(df_crudo)
        except Exception as exc:
            log.error("Error de procesamiento: %s", exc)
            sys.exit(1)

        if len(df_proc) >= 2:
            pred = PredictorMovimiento.predecir(df_proc)
            if pred:
                log.info("Prediccion: (%.6f, %.6f) confianza: %.1f%%",
                         pred["lat"], pred["lon"], pred["confianza"])
            else:
                log.info("Prediccion: no disponible (datos insuficientes)")
        else:
            log.info("Prediccion: no disponible (< 2 puntos)")

        try:
            ruta_html = GeneradorMapa.generar(df_proc, ruta_salida)
        except ValueError as exc:
            log.error("Error al generar mapa: %s", exc)
            sys.exit(1)

        print()
        log.info("Resumen:")
        log.info("  Puntos         : %d", len(df_proc))
        log.info("  Rango temporal : %s  →  %s",
                 df_proc["timestamp_str"].iloc[0],
                 df_proc["timestamp_str"].iloc[-1])
        log.info("  Telefonos      : %d", df_proc["phone_number"].nunique())
        log.info("  Celdas         : %d", df_proc["cell_id"].nunique())
        log.info("  Mapa           : %s", ruta_html)
        print()


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
def main() -> None:
    parser = argparse.ArgumentParser(
        description="WormEye — Visualizacion geoespacial de registros CDR.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Ejemplos:\n"
            "  %(prog)s\n"
            "  %(prog)s -i test/ruta_normal.csv\n"
            "  %(prog)s -i test/ruta_rapida.csv -o informe.html\n"
            "  %(prog)s --ciudad santiago --seed 123\n"
        ),
    )
    parser.add_argument("-i", "--input", type=str, default=None,
                        help="Ruta al archivo CSV de entrada")
    parser.add_argument("-o", "--output", type=str, default=ARCHIVO_SALIDA,
                        help=f"Ruta del HTML de salida (default: {ARCHIVO_SALIDA})")
    parser.add_argument("-c", "--ciudad", type=str, default="concepcion",
                        choices=list(CIUDADES.keys()),
                        help="Ciudad para simulacion (default: concepcion)")
    parser.add_argument("--seed", type=int, default=None,
                        help="Semilla para reproducibilidad")
    args = parser.parse_args()

    WormEye.ejecutar(
        ruta_entrada=args.input,
        ruta_salida=args.output,
        ciudad=args.ciudad,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
