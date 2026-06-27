# PING-MAP TACTICO

**Visualización Geoespacial para Inteligencia Operativa**

Procesa registros de conexiones a antenas celulares (CDR / "sábanas") y genera un mapa interactivo HTML con ruta cronológica, **predicción del siguiente ping**, **edición en vivo** (click en el mapa para agregar puntos), **tema oscuro/claro** y **tutorial HUD estilo videojuego**.

```
==========================================================
   PING-MAP TACTICO v5.0.0
   Visualizacion Geoespacial de Inteligencia Operativa
==========================================================
   MENU PRINCIPAL
----------------------------------------------------------
   [1] Cargar archivo CSV propio
   [2] Explorar carpeta data/
   [3] Generar datos de simulacion
   [4] Configurar colores y apariencia
   [5] Acerca de / Ayuda
   [0] Salir
----------------------------------------------------------
```

---

## Requisitos

- Python 3.8+
- pip

## Instalacion

```bash
pip install pandas folium
```

Sin dependencias adicionales. Sin APIs externas. 100% offline.

---

## Uso

### Modo interactivo (recomendado)

```bash
python ping_map_tactico.py
```

Menu interactivo con 6 opciones que guian cada paso.

### Modo directo

```bash
python ping_map_tactico.py ruta/dataset.csv
```

---

## Carpeta data/

Coloque sus archivos CSV en la carpeta `data/` del proyecto. Use la opcion **[2] Explorar carpeta data/** del menu para listarlos y cargarlos sin escribir rutas.

```
proyecto/
  +-- ping_map_tactico.py
  +-- data/
  |     +-- muestra_cdmx.csv
  |     +-- registros_objetivo.csv
  |     +-- ...
  +-- ping_map_tactico.html
```

La carpeta se crea automaticamente al ejecutar el programa.

---

## Estructura del CSV

| Columna        | Descripcion                          | Ejemplo                     |
|----------------|--------------------------------------|-----------------------------|
| `lat`          | Latitud (decimal)                    | `19.4326`                   |
| `lon`          | Longitud (decimal)                   | `-99.1332`                  |
| `timestamp`    | Fecha y hora                         | `2026-06-27 10:00:00`       |
| `phone_number` | Numero telefonico                    | `+52 555 1234`              |
| `cell_id`      | Identificador de antena/celda        | `CELL-MX-CENTRO-01`         |
| `duration`     | Duracion de la conexion (segundos)   | `23.5`                      |

```csv
lat,lon,timestamp,phone_number,cell_id,duration
19.4326,-99.1332,2026-06-27 10:00:00,+52 555 1234,CELL-MX-CENTRO-01,23.5
19.4346,-99.1302,2026-06-27 10:20:00,+52 555 1234,CELL-MX-CONDESA-05,15.2
```

---

## Caracteristicas

### Procesamiento de datos
- Validacion automatica de columnas requeridas
- Ordenamiento cronologico estricto
- Deteccion y eliminacion de duplicados
- Filtro de coordenadas invalidas
- Manejo robusto de errores (filas corruptas, tipos incorrectos)

### Mapa táctico
- **Estética oscura** tipo dashboard de inteligencia, con toggle a **tema claro**
- **Tile**: CartoDB dark_matter / positron (intercambiable con botón TEMA)
- **Ruta principal**: línea neón en color configurable
- **Corredor de cobertura**: línea punteada secundaria
- **CircleMarkers** con alternancia de color
- **Numeración cronológica** sobre cada ping
- **Popups** con datos completos por punto
- **Leyenda táctico-operativa** en esquina inferior
- **Tutorial HUD** estilo videojuego en esquina superior derecha

### Predicción avanzada (regresión + aceleración)
- **Regresión lineal** sobre las últimas 3-6 coordenadas vs tiempo
- **Aceleración** por diferencias finitas entre velocidades consecutivas
- Proyección con modelo cinemático de 2º orden: `s(t) = s0 + v0·t + ½a·t²`
- **R²** como métrica de confianza (0-100%): a mayor linealidad, menor radio
- **Cono de incertidumbre**: dos líneas divergentes desde el último ping que proyectan el error angular
- **Círculo de confianza** dorado punteado en la posición estimada
- Popup con: lat, lon, radio, ventana, velocidad, aceleración, R², muestras
- La incertidumbre crece con la distancia temporal de la proyección

### Edición en vivo (EN EL MAPA)
- Botón **[EDITAR]** en la barra superior del mapa
- Activa modo edición: cursor en cruz, click agrega ping
- Formulario con: teléfono, Cell ID, duración
- **Predicción durante la marcha**: al agregar puntos, la ruta y predicción se recalculan automáticamente sin recargar página
- Botón **[RESET]** restaura los datos originales sin recargar la página

### Tutorial HUD en el mapa
Panel derecho del HTML (estilo videojuego) con:
- **MISIÓN**: alias, cantidad de pings, ventana temporal, estado de predicción
- **CONTROLES**: click, rueda, arrastrar, hover, editar
- **SIMBOLOGÍA**: explicación de cada elemento visual
- **TIP TÁCTICO**: consejo contextual sobre el análisis

### Interactividad
- Menú principal con 6 opciones
- Explorador integrado de la carpeta `data/`
- 8 ciudades predefinidas para simulación
- Coordenadas personalizables
- Asignación de alias/nombre al objetivo
- Configuración visual en tiempo real (colores, grosor, radio)

---

## Modo simulacion

Si no dispone de datos reales, la opcion **[3]** genera un dataset ficticio realista:

- **8 ciudades** (CDMX, Bogota, Buenos Aires, Santiago, Lima, Sao Paulo, Madrid, o personalizada)
- **24 pings** progresivos con desplazamiento urbano
- **Timestamps** coherentes (~8 horas de cobertura)
- **Cell IDs** realistas por zona
- **Duraciones** variables con dispersion natural

El archivo se guarda como `mock_data.csv` para inspeccion.

---

## Output

```
ping_map_tactico.html
```

Archivo HTML que se abre en cualquier navegador moderno (necesita internet para los tiles del mapa, pero el analisis es 100% local).

---

## Arquitectura del codigo

```
PingMapTactico/
  +-- CLI                  Menú interactivo y entrada de usuario
  +-- DataLoader           Carga de CSV y generación de mock data
  +-- DataProcessor        Limpieza, ordenamiento, dedup
  +-- Predictor            Predicción del siguiente ping
  +-- TacticalMapGenerator Construcción del mapa + HUD + predicción + JS editor
  +-- PingMapTactico       Orquestador principal
```

Un solo archivo (`ping_map_tactico.py`), modular, con type hints y docstrings.

---

## Privacidad y seguridad

- **Cero conexiones externas** durante el procesamiento
- **Sin APIs** de geocodificacion, mapas, o inteligencia artificial
- **Sin telemetria**: no se envian datos a ningun servidor
- **Codigo auditable**: revision completa en una sola lectura
- Los tiles del mapa se cargan desde CDN solo al abrir el HTML

---

## Licencia

GNU General Public License v3.0
