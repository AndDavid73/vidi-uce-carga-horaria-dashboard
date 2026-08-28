"""
Extrae y consolida los datos de carga horaria de investigación desde el Excel
'CARGA HORARIA CONSOLIDADO 2022-2026 .xlsx' hacia un archivo parquet/csv plano
que alimenta la app de Streamlit.

Uso:
    python extract_data.py

Genera:
    data/carga_horaria.parquet
    data/carga_horaria.csv   (respaldo legible)
"""

import re
import unicodedata
from pathlib import Path

import openpyxl
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
EXCEL_PATH = BASE_DIR.parent / "CARGA HORARIA CONSOLIDADO 2022-2026 .xlsx"
OUT_DIR = BASE_DIR / "data"
OUT_DIR.mkdir(exist_ok=True)

# Hojas "CH <semestre>" en orden cronológico, con calendario académico
# aproximado (2 semestres por año: Oct-Mar y Abr-Sep). Este orden coincide
# con la metodología de ponderación 50%-100%-50% usada en el propio libro
# para anualizar un semestre calendario.
SHEETS = [
    {"nombre": "CH 2022-2023", "orden": 1, "inicio": "2022-10-01", "fin": "2023-03-31"},
    {"nombre": "CH 2023-2023", "orden": 2, "inicio": "2023-04-01", "fin": "2023-09-30"},
    {"nombre": "CH 2023-2024", "orden": 3, "inicio": "2023-10-01", "fin": "2024-03-31"},
    {"nombre": "CH 2024-2024", "orden": 4, "inicio": "2024-04-01", "fin": "2024-09-30"},
    {"nombre": "CH 2024-2025", "orden": 5, "inicio": "2024-10-01", "fin": "2025-03-31"},
    {"nombre": "CH 2025-2025", "orden": 6, "inicio": "2025-04-01", "fin": "2025-09-30"},
    {"nombre": "CH 2025-2026", "orden": 7, "inicio": "2025-10-01", "fin": "2026-03-31"},
    {"nombre": "CH 2026-2026", "orden": 8, "inicio": "2026-04-01", "fin": "2026-09-30"},
]

# Semanas efectivas por semestre (usado en todo el libro original para
# anualizar montos: "Monto semestre (x26 semanas)").
SEMANAS_POR_SEMESTRE = 26
MESES_POR_SEMESTRE = 6
SEMANAS_POR_MES = SEMANAS_POR_SEMESTRE / MESES_POR_SEMESTRE  # 4.3333...

# Horas de dedicación semanal según el Reglamento de Carrera y Escalafón del
# Docente e Investigador del Ecuador. Documentado aquí porque el Excel no
# siempre trae la columna "DEDICACIÓN" poblada (solo en los semestres más
# recientes); se deriva del texto de "PUESTO" para todas las hojas.
HORAS_POR_DEDICACION = {
    "TIEMPO COMPLETO": 40,
    "MEDIO TIEMPO": 20,
    "TIEMPO PARCIAL": 10,
}
DEDICACION_DEFAULT = "TIEMPO COMPLETO"  # contratos "OCASIONAL" sin texto de dedicación explícito


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def detectar_dedicacion(puesto: str) -> str:
    if not puesto:
        return DEDICACION_DEFAULT
    p = strip_accents(puesto.upper())
    if "TIEMPO COMPLETO" in p:
        return "TIEMPO COMPLETO"
    if "MEDIO TIEMPO" in p:
        return "MEDIO TIEMPO"
    if "TIEMPO PARCIAL" in p:
        return "TIEMPO PARCIAL"
    return DEDICACION_DEFAULT  # p.ej. "CONTRATO ... OCASIONAL NIVEL X" sin dedicación explícita


def extraer_hoja(ws, meta: dict) -> pd.DataFrame:
    rows = []
    for r in range(3, ws.max_row + 1):  # fila 1 = título, fila 2 = encabezado
        facultad = ws.cell(row=r, column=1).value
        if facultad is None or str(facultad).strip().upper() == "TOTAL":
            continue  # salta filas vacías y la fila de totales al final

        puesto = ws.cell(row=r, column=5).value
        dedicacion = detectar_dedicacion(puesto)
        horas_dedicacion = HORAS_POR_DEDICACION[dedicacion]

        h_basica = ws.cell(row=r, column=6).value or 0
        h_avanzada = ws.cell(row=r, column=7).value or 0
        h_otros_proy = ws.cell(row=r, column=8).value or 0
        h_doctorados = ws.cell(row=r, column=9).value or 0
        h_otras_act = ws.cell(row=r, column=10).value or 0
        h_gestion = ws.cell(row=r, column=11).value or 0
        h_total_inv = ws.cell(row=r, column=12).value
        if h_total_inv is None:
            h_total_inv = h_basica + h_avanzada + h_otros_proy + h_doctorados + h_otras_act + h_gestion

        costo_hora = ws.cell(row=r, column=17).value or 0
        # NOTA: la columna "COSTO TOTAL SEMANAL" del Excel original solo cubre las
        # horas de investigación (= TOTAL INVESTIGACION x COSTO HORA), no la carga
        # horaria completa del docente. La guardamos aparte como referencia/validación.
        costo_semanal_excel = ws.cell(row=r, column=18).value
        if costo_semanal_excel is None:
            costo_semanal_excel = h_total_inv * costo_hora

        rows.append(
            {
                "semestre": meta["nombre"].replace("CH ", ""),
                "orden_semestre": meta["orden"],
                "fecha_inicio": meta["inicio"],
                "fecha_fin": meta["fin"],
                "facultad": str(facultad).strip(),
                "carrera": (ws.cell(row=r, column=2).value or "").strip() if ws.cell(row=r, column=2).value else None,
                "identificacion": str(ws.cell(row=r, column=3).value or "").strip(),
                "docente": str(ws.cell(row=r, column=4).value or "").strip(),
                "puesto": (puesto or "").strip(),
                "dedicacion": dedicacion,
                "horas_dedicacion_semanal": horas_dedicacion,
                "denominacion": ws.cell(row=r, column=13).value,
                "nivel": ws.cell(row=r, column=14).value,
                "rmu": ws.cell(row=r, column=16).value,
                "costo_hora": costo_hora,
                "horas_investigacion_basica": h_basica,
                "horas_investigacion_avanzada": h_avanzada,
                "horas_otros_proyectos": h_otros_proy,
                "horas_doctorados": h_doctorados,
                "horas_otras_actividades": h_otras_act,
                "horas_gestion_investigacion": h_gestion,
                "horas_total_investigacion": h_total_inv,
                "horas_no_investigacion": max(horas_dedicacion - h_total_inv, 0),
                "costo_investigacion_semanal_excel": costo_semanal_excel,
                "observaciones": ws.cell(row=r, column=19).value,
            }
        )
    return pd.DataFrame(rows)


def main():
    print(f"Leyendo: {EXCEL_PATH}")
    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)

    frames = []
    for meta in SHEETS:
        ws = wb[meta["nombre"]]
        df = extraer_hoja(ws, meta)
        print(f"  {meta['nombre']}: {len(df)} docentes")
        frames.append(df)

    data = pd.concat(frames, ignore_index=True)

    # --- Campos calculados ---
    # Todo el costo se deriva de costo_hora (RMU / carga horaria docente) x horas,
    # con la misma metodología que la hoja "I - NI" del Excel original:
    #   costo_total          = horas_dedicacion_semanal x costo_hora   (carga completa)
    #   monto_investigacion   = horas_total_investigacion x costo_hora  (solo investigación)
    #   monto_no_investigacion = horas_no_investigacion x costo_hora    (resto: docencia/gestión/etc.)
    data["pct_investigacion"] = (data["horas_total_investigacion"] / data["horas_dedicacion_semanal"]).clip(upper=1)

    data["monto_investigacion_semanal"] = data["horas_total_investigacion"] * data["costo_hora"]
    data["monto_investigacion_mensual"] = data["monto_investigacion_semanal"] * SEMANAS_POR_MES
    data["monto_investigacion_semestral"] = data["monto_investigacion_semanal"] * SEMANAS_POR_SEMESTRE

    data["monto_no_investigacion_semanal"] = data["horas_no_investigacion"] * data["costo_hora"]
    data["monto_no_investigacion_mensual"] = data["monto_no_investigacion_semanal"] * SEMANAS_POR_MES
    data["monto_no_investigacion_semestral"] = data["monto_no_investigacion_semanal"] * SEMANAS_POR_SEMESTRE

    data["costo_total_semanal"] = data["horas_dedicacion_semanal"] * data["costo_hora"]
    data["costo_total_mensual"] = data["costo_total_semanal"] * SEMANAS_POR_MES
    data["costo_total_semestral"] = data["costo_total_semanal"] * SEMANAS_POR_SEMESTRE

    for col in [
        "horas_investigacion_basica",
        "horas_investigacion_avanzada",
        "horas_otros_proyectos",
        "horas_doctorados",
        "horas_otras_actividades",
        "horas_gestion_investigacion",
    ]:
        data[col.replace("horas_", "monto_") + "_mensual"] = data[col] * data["costo_hora"] * SEMANAS_POR_MES

    data["fecha_inicio"] = pd.to_datetime(data["fecha_inicio"])
    data["fecha_fin"] = pd.to_datetime(data["fecha_fin"])

    out_parquet = OUT_DIR / "carga_horaria.parquet"
    out_csv = OUT_DIR / "carga_horaria.csv"
    data.to_parquet(out_parquet, index=False)
    data.to_csv(out_csv, index=False)
    print(f"\nGuardado: {out_parquet}  ({len(data)} filas)")
    print(f"Guardado: {out_csv}")


if __name__ == "__main__":
    main()
