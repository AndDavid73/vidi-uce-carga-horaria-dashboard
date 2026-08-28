# VIDI-UCE · Dashboard de Carga Horaria e Inversión en Investigación

Dashboard interactivo (tipo Power BI) construido con **Streamlit**, a partir del archivo
`CARGA HORARIA CONSOLIDADO 2022-2026 .xlsx`. Permite filtrar por facultad, carrera,
semestre, dedicación (Tiempo Completo / Medio Tiempo / Tiempo Parcial), % de horas
dedicadas a investigación, componente de investigación, etc., y presenta el costo
mensual, semanal y semestral correspondiente, además de reproducir el cálculo oficial
de Inversión Anual 2025 (ponderación 50%-100%-50%).

## Estructura

```
streamlit_app/
├── app.py                 # App de Streamlit (todas las pestañas y filtros)
├── extract_data.py        # Script que lee el Excel y genera data/carga_horaria.parquet
├── requirements.txt
├── data/
│   ├── carga_horaria.parquet   # Dataset consolidado (usado por la app)
│   └── carga_horaria.csv       # Mismo dataset en CSV, para inspección
└── .streamlit/config.toml
```

## Cómo se calculan los datos

- Fuente: las 8 hojas `CH <semestre>` del Excel (2022-2023 → 2026-2026), una fila por
  docente por semestre.
- **Dedicación** (Tiempo Completo=40h, Medio Tiempo=20h, Tiempo Parcial=10h semanales)
  se detecta a partir del texto de la columna `PUESTO`, porque el Excel solo trae la
  columna `DEDICACIÓN` explícita en los 3 semestres más recientes.
- **% Investigación** = horas totales de investigación / horas de dedicación semanal.
- **Costo mensual** = costo semanal × 4.3333 (26 semanas efectivas por semestre ÷ 6 meses).
  Esta es la misma convención ("x26 semanas") usada en todo el Excel original.
- **Inversión Anual 2025** reproduce exactamente la hoja `CALCULO INVERSION 2025`:
  50%×(2024-2025) + 100%×(2025-2025) + 50%×(2025-2026) = **USD 4,226,298.31**
  (verificado, coincide centavo a centavo con el archivo original).

## Actualizar los datos

Si el Excel origen cambia, vuelve a correr la extracción antes de desplegar:

```bash
cd streamlit_app
python3 extract_data.py
```

Esto regenera `data/carga_horaria.parquet` y `data/carga_horaria.csv`.

## Ejecutar localmente

```bash
cd streamlit_app
pip install -r requirements.txt
streamlit run app.py
```

Abre http://localhost:8501

## Desplegar en internet (Streamlit Community Cloud — gratis)

Streamlit Community Cloud es la forma más simple de publicar la app con una URL pública,
y requiere una cuenta de GitHub y de Streamlit (community cloud) tuyas — esa parte debes
hacerla tú mismo, ya que implica iniciar sesión con tus propias credenciales.

1. **Crea un repositorio en GitHub** (puede ser privado o público) y sube esta carpeta
   `streamlit_app/` (o todo el proyecto). Desde esta misma carpeta:

   ```bash
   git init
   git add .
   git commit -m "Dashboard VIDI-UCE: carga horaria e inversión en investigación"
   git branch -M main
   git remote add origin https://github.com/<tu-usuario>/<tu-repo>.git
   git push -u origin main
   ```

2. Entra a **https://share.streamlit.io** con tu cuenta de GitHub.
3. Clic en **"New app"** → selecciona el repositorio y la rama `main`.
4. En **"Main file path"** escribe: `app.py` (o `streamlit_app/app.py` si subiste todo
   el proyecto y no solo esta carpeta).
5. Clic en **Deploy**. En 1-2 minutos tendrás una URL pública tipo
   `https://<tu-app>.streamlit.app` que puedes compartir con quien quieras.

### Notas para el despliegue

- El archivo Excel original **no** se sube ni se necesita en el repositorio — la app
  solo lee `data/carga_horaria.parquet`, que ya está generado y committeado.
- Si vuelves a correr `extract_data.py` con un Excel actualizado, haz `git add`,
  `commit` y `push` de los nuevos `data/*.parquet` y `data/*.csv`, y Streamlit Cloud
  redesplegará automáticamente.
- Alternativas de hosting si prefieres otra plataforma: Render, Railway, Fly.io o un
  servidor propio con `streamlit run app.py --server.port 80` (requieren más
  configuración que Streamlit Community Cloud).
