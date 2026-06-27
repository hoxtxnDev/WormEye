<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&color=000000&height=180&text=WormEye&fontSize=70&fontColor=FF073A&animation=twinkling&stroke=FF0000&strokeWidth=1&desc=Geolocalizacion+CDR+Offline&descSize=18&descAlign=center" alt="WormEye" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8%2B-2363EB?style=flat&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/pandas-3.0-150458?style=flat&logo=pandas&logoColor=white" />
  <img src="https://img.shields.io/badge/folium-0.20-31A53E?style=flat&logo=folium&logoColor=white" />
  <img src="https://img.shields.io/badge/License-GPLv3-blue?style=flat" />
  <img src="https://img.shields.io/badge/Version-1.0.0-FF073A?style=flat" />
</p>

**Visualización geoespacial de registros de antenas celulares (CDR).**

Procesa archivos CSV con conexiones a antenas ("sábanas") y genera un mapa interactivo HTML con la ruta cronológica de un teléfono. 100% offline, sin APIs externas.

---

## Requisitos

- Python 3.8+
- pip

```bash
pip install pandas folium
```

```
  ##########################################
  #  WormEye  │ v1.0.0                    #
  #  geolocalizacion celular CDR          #
  ##########################################
```

---

## Uso

### Modo simulación (demo automática)

```bash
python ping_map_tactico.py
```

Genera datos ficticios de Concepción, Chile y produce `wormeye_map.html`.

### Con datos propios

```bash
python ping_map_tactico.py -i data/mi_archivo.csv
python ping_map_tactico.py -i registros.csv -o informe.html
```

### Opciones adicionales

```bash
# Ciudad para simulación
python ping_map_tactico.py --ciudad santiago
python ping_map_tactico.py --ciudad valparaiso

# Resultados reproducibles
python ping_map_tactico.py --seed 42
```

---

## Formato del CSV

| Columna        | Descripción                     | Ejemplo                  |
|----------------|---------------------------------|--------------------------|
| `lat`          | Latitud (decimal)               | `-36.8269`               |
| `lon`          | Longitud (decimal)              | `-73.0503`               |
| `timestamp`    | Fecha y hora                    | `2026-06-27 10:00:00`    |
| `phone_number` | Número telefónico               | `+56912345678`           |
| `cell_id`      | Identificador de antena/celda   | `ENTEL_CONCE_001`        |
| `duration`     | Duración de conexión (segundos)  | `23.5`                   |

```
lat,lon,timestamp,phone_number,cell_id,duration
-36.8269,-73.0503,2026-06-27 10:00:00,+56912345678,ENTEL_CONCE_001,23.5
-36.8280,-73.0470,2026-06-27 10:03:00,+56912345678,ENTEL_CONCE_001,15.2
```

---

## Ciudades disponibles para simulación

| Ciudad       | Puntos de ruta |
|--------------|----------------|
| concepcion   | Plaza Independencia, UdeC, Barrio Universitario, Plaza Perú, Costanera, Mall, Terminal, Barrio Cívico |
| santiago     | Plaza Baquedano, Providencia, Tobalaba, Las Condes, El Golf, Apoquindo, Escuela Militar, La Dehesa |
| valparaiso   | Plaza Sotomayor, Cerro Alegre, Cerro Concepción, Playa Ancha, Mirador, Aduana, Av. Argentina |

---

## Características

- Validación automática de columnas requeridas
- Ordenamiento cronológico y eliminación de duplicados
- Filtro de coordenadas inválidas
- Mapa interactivo con tiles CartoDB dark_matter
- Ruta cronológica con PolyLine y CircleMarkers
- Popups con datos completos por cada punto
- Tooltip con número de ping y timestamp
- **Predicción del siguiente ping** mediante regresión lineal (R², velocidad, dirección)
- **Panel lateral** con tabla de pings sincronizada con el mapa
- Resultados reproducibles con `--seed`
- Sin conexiones externas durante el procesamiento

---

## Tests

La carpeta `test/` contiene datasets de prueba listos para usar:

| Archivo | Descripción |
|---------|-------------|
| `ruta_normal.csv` | 30 pings, Concepcion, movimiento lineal constante |
| `ruta_santiago.csv` | 32 pings, Santiago, recorrido por Providencia-Las Condes |
| `ruta_rapida.csv` | 12 pings, saltos largos entre antenas, baja predictibilidad |
| `ruta_erratica.csv` | 16 pings en zigzag, predictibilidad nula |
| `datos_incompletos.csv` | Errores: coordenadas vacías, timestamp inválido, duplicados, lat fuera de rango |

```bash
python ping_map_tactico.py -i test/ruta_normal.csv
python ping_map_tactico.py -i test/ruta_santiago.csv
python ping_map_tactico.py -i test/datos_incompletos.csv
```

---

## Archivos generados

| Archivo           | Descripción                               |
|-------------------|-------------------------------------------|
| `mock_data.csv`   | Dataset simulado (se genera si no existe) |
| `wormeye_map.html`| Mapa interactivo (nombre configurable)    |

---

## Privacidad

- Todo el procesamiento es local
- Sin APIs de geocodificación, mapas o IA
- Sin telemetría ni envío de datos
- Los tiles del mapa se cargan desde CDN de CartoDB al abrir el HTML en el navegador

---

## Licencia

GNU General Public License v3.0
