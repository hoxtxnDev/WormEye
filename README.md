<p align="center">
  <img src="https://capsule-render.vercel.app/api?type=rect&color=000000&height=180&text=WormEye&fontSize=70&fontColor=FF073A&animation=twinkling&stroke=FF0000&strokeWidth=1" alt="WormEye" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8%2B-2363EB?style=flat&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/pandas-3.0-150458?style=flat&logo=pandas&logoColor=white" />
  <img src="https://img.shields.io/badge/folium-0.20-31A53E?style=flat&logo=folium&logoColor=white" />
  <img src="https://img.shields.io/badge/License-GPLv3-blue?style=flat" />
  <img src="https://img.shields.io/badge/Version-1.0.0-FF073A?style=flat" />
</p>

---

## English

**Geospatial visualization of cell tower connection records (CDR).**

Process CSV files with antenna connection logs and generate an interactive offline HTML map showing the chronological route of a phone. 100% offline, no external APIs.

### Requirements

- Python 3.8+
- pip

```bash
pip install pandas folium
```

### Usage

```bash
# Demo mode (auto-generates Concepcion, Chile data)
python ping_map_tactico.py

# With your own CSV
python ping_map_tactico.py -i data/my_file.csv
python ping_map_tactico.py -i records.csv -o report.html

# City for simulation
python ping_map_tactico.py --ciudad santiago
python ping_map_tactico.py --ciudad valparaiso

# Reproducible results
python ping_map_tactico.py --seed 42
```

### CSV Format

| Column        | Description                    | Example                  |
|---------------|--------------------------------|--------------------------|
| `lat`         | Latitude (decimal)             | `-36.8269`               |
| `lon`         | Longitude (decimal)            | `-73.0503`               |
| `timestamp`   | Date and time                  | `2026-06-27 10:00:00`    |
| `phone_number`| Phone number                   | `+56912345678`           |
| `cell_id`     | Cell tower ID                  | `ENTEL_CONCE_001`        |
| `duration`    | Connection duration (seconds)   | `23.5`                   |

```
lat,lon,timestamp,phone_number,cell_id,duration
-36.8269,-73.0503,2026-06-27 10:00:00,+56912345678,ENTEL_CONCE_001,23.5
-36.8280,-73.0470,2026-06-27 10:03:00,+56912345678,ENTEL_CONCE_001,15.2
```

### Available Cities for Simulation

| City       | Route points |
|------------|--------------|
| concepcion | Plaza Independencia, UdeC, Barrio Universitario, Plaza Per&uacute;, Costanera, Mall, Terminal, Barrio C&iacute;vico |
| santiago   | Plaza Baquedano, Providencia, Tobalaba, Las Condes, El Golf, Apoquindo, Escuela Militar, La Dehesa |
| valparaiso | Plaza Sotomayor, Cerro Alegre, Cerro Concepci&oacute;n, Playa Ancha, Mirador, Aduana, Av. Argentina |

### Features

- Automatic column validation
- Chronological sorting and duplicate removal
- Invalid coordinate filtering
- Interactive map with CartoDB dark_matter tiles
- Chronological route with PolyLine and CircleMarkers
- Popups with full data per point
- Tooltip with ping number and timestamp
- **Next ping prediction** via polynomial regression (R², velocity, acceleration)
- **Sidebar panel** with synchronized ping table
- Reproducible results with `--seed`
- Zero external connections during processing

### Test Files

The `test/` folder contains ready-to-use datasets:

| File | Description |
|------|-------------|
| `ruta_normal.csv` | 30 pings, Concepcion, steady linear movement |
| `ruta_santiago.csv` | 32 pings, Santiago, Providencia-Las Condes route |
| `ruta_rapida.csv` | 12 pings, long jumps between towers, low predictability |
| `ruta_erratica.csv` | 16 pings in zigzag, zero predictability |
| `datos_incompletos.csv` | Errors: empty coords, invalid timestamp, duplicates, lat out of range |

```bash
python ping_map_tactico.py -i test/ruta_normal.csv
python ping_map_tactico.py -i test/ruta_santiago.csv
python ping_map_tactico.py -i test/datos_incompletos.csv
```

### Generated Files

| File | Description |
|------|-------------|
| `mock_data.csv` | Simulated dataset (auto-generated if missing) |
| `wormeye_map.html` | Interactive map (configurable name) |

---

## Espa&ntilde;ol

**Visualizaci&oacute;n geoespacial de registros de antenas celulares (CDR).**

Procesa archivos CSV con conexiones a antenas ("s&aacute;banas") y genera un mapa interactivo HTML con la ruta cronol&oacute;gica de un tel&eacute;fono. 100% offline, sin APIs externas.

### Requisitos

- Python 3.8+
- pip

```bash
pip install pandas folium
```

### Uso

```bash
# Modo demo (auto-genera datos de Concepci&oacute;n, Chile)
python ping_map_tactico.py

# Con tu propio CSV
python ping_map_tactico.py -i data/mi_archivo.csv
python ping_map_tactico.py -i registros.csv -o informe.html

# Ciudad para simulaci&oacute;n
python ping_map_tactico.py --ciudad santiago
python ping_map_tactico.py --ciudad valparaiso

# Resultados reproducibles
python ping_map_tactico.py --seed 42
```

### Formato del CSV

| Columna        | Descripci&oacute;n                     | Ejemplo                  |
|----------------|----------------------------------------|--------------------------|
| `lat`          | Latitud (decimal)                      | `-36.8269`               |
| `lon`          | Longitud (decimal)                     | `-73.0503`               |
| `timestamp`    | Fecha y hora                           | `2026-06-27 10:00:00`    |
| `phone_number` | N&uacute;mero telef&oacute;nico        | `+56912345678`           |
| `cell_id`      | Identificador de antena/celda          | `ENTEL_CONCE_001`        |
| `duration`     | Duraci&oacute;n de conexi&oacute;n (s) | `23.5`                   |

```
lat,lon,timestamp,phone_number,cell_id,duration
-36.8269,-73.0503,2026-06-27 10:00:00,+56912345678,ENTEL_CONCE_001,23.5
-36.8280,-73.0470,2026-06-27 10:03:00,+56912345678,ENTEL_CONCE_001,15.2
```

### Ciudades disponibles para simulaci&oacute;n

| Ciudad       | Puntos de ruta |
|--------------|----------------|
| concepcion   | Plaza Independencia, UdeC, Barrio Universitario, Plaza Per&uacute;, Costanera, Mall, Terminal, Barrio C&iacute;vico |
| santiago     | Plaza Baquedano, Providencia, Tobalaba, Las Condes, El Golf, Apoquindo, Escuela Militar, La Dehesa |
| valparaiso   | Plaza Sotomayor, Cerro Alegre, Cerro Concepci&oacute;n, Playa Ancha, Mirador, Aduana, Av. Argentina |

### Caracter&iacute;sticas

- Validaci&oacute;n autom&aacute;tica de columnas requeridas
- Ordenamiento cronol&oacute;gico y eliminaci&oacute;n de duplicados
- Filtro de coordenadas inv&aacute;lidas
- Mapa interactivo con tiles CartoDB dark_matter
- Ruta cronol&oacute;gica con PolyLine y CircleMarkers
- Popups con datos completos por cada punto
- Tooltip con n&uacute;mero de ping y timestamp
- **Predicci&oacute;n del siguiente ping** mediante regresi&oacute;n polinomial (R², velocidad, aceleraci&oacute;n)
- **Panel lateral** con tabla de pings sincronizada con el mapa
- Resultados reproducibles con `--seed`
- Sin conexiones externas durante el procesamiento

### Tests

La carpeta `test/` contiene datasets de prueba listos para usar:

| Archivo | Descripci&oacute;n |
|---------|-------------------|
| `ruta_normal.csv` | 30 pings, Concepci&oacute;n, movimiento lineal constante |
| `ruta_santiago.csv` | 32 pings, Santiago, recorrido por Providencia-Las Condes |
| `ruta_rapida.csv` | 12 pings, saltos largos entre antenas, baja predictibilidad |
| `ruta_erratica.csv` | 16 pings en zigzag, predictibilidad nula |
| `datos_incompletos.csv` | Errores: coordenadas vac&iacute;as, timestamp inv&aacute;lido, duplicados, lat fuera de rango |

```bash
python ping_map_tactico.py -i test/ruta_normal.csv
python ping_map_tactico.py -i test/ruta_santiago.csv
python ping_map_tactico.py -i test/datos_incompletos.csv
```

### Archivos generados

| Archivo           | Descripci&oacute;n                            |
|-------------------|-----------------------------------------------|
| `mock_data.csv`   | Dataset simulado (se genera si no existe)     |
| `wormeye_map.html`| Mapa interactivo (nombre configurable)        |

---

## Privacidad / Privacy

- Todo el procesamiento es local / All processing is local
- Sin APIs de geocodificaci&oacute;n, mapas o IA / No geocoding, map or AI APIs
- Sin telemetr&iacute;a ni env&iacute;o de datos / No telemetry or data sending
- Los tiles del mapa se cargan desde CDN de CartoDB al abrir el HTML / Map tiles load from CartoDB CDN when opening the HTML

---

## Contribuir / Contributing

Las contribuciones son bienvenidas. Para contribuir:

1. Haz fork del repositorio
2. Crea una rama para tu caracter&iacute;stica (`git checkout -b feature/nueva-funcionalidad`)
3. Haz commit de tus cambios (`git commit -am 'Agrega nueva funcionalidad'`)
4. Haz push a la rama (`git push origin feature/nueva-funcionalidad`)
5. Abre un Pull Request

Contributions are welcome. To contribute:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -am 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## Copyright

&copy; 2026 **hoxtxnDev**. Todos los derechos reservados.

WormEye es una herramienta de c&oacute;digo abierto bajo licencia GPLv3. El c&oacute;digo fuente puede ser usado, modificado y distribuido seg&uacute;n los t&eacute;rminos de dicha licencia.

WormEye is open source software under the GPLv3 license. The source code may be used, modified, and distributed according to the terms of that license.

---

## Licencia / License

GNU General Public License v3.0
