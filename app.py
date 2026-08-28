"""
VIDI-UCE · Dashboard de Carga Horaria e Inversión en Investigación
Streamlit app con filtros interactivos y cálculo mensual de costos.
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="VIDI-UCE · Carga Horaria de Investigación",
    page_icon="📊",
    layout="wide",
)

DATA_PATH = Path(__file__).resolve().parent / "data" / "carga_horaria.parquet"

COMPONENTES = {
    "horas_investigacion_basica": "Investigación Básica",
    "horas_investigacion_avanzada": "Investigación Avanzada",
    "horas_otros_proyectos": "Otros Proyectos",
    "horas_doctorados": "Doctorados",
    "horas_otras_actividades": "Otras Actividades",
    "horas_gestion_investigacion": "Gestión Investigación",
}


@st.cache_data
def cargar_datos():
    df = pd.read_parquet(DATA_PATH)
    df["pct_investigacion_100"] = df["pct_investigacion"] * 100
    return df


def money(x):
    return f"${x:,.2f}"


df = cargar_datos()

st.title("📊 Carga Horaria e Inversión en Investigación — VIDI UCE")
st.caption(
    "Datos consolidados de las hojas CH del archivo "
    "**CARGA HORARIA CONSOLIDADO 2022-2026**. Cálculos de costo mensual asumen "
    "un semestre de 26 semanas efectivas ≈ 6 meses (4.333 semanas/mes)."
)

# ------------------------------------------------------------------ SIDEBAR
st.sidebar.header("🔎 Filtros")

semestres = sorted(df["semestre"].unique(), key=lambda s: df.loc[df["semestre"] == s, "orden_semestre"].iloc[0])
sel_semestres = st.sidebar.multiselect("Semestre(s)", semestres, default=semestres)

facultades = sorted(df["facultad"].dropna().unique())
sel_facultades = st.sidebar.multiselect("Facultad", facultades, default=[])

df_fac = df[df["facultad"].isin(sel_facultades)] if sel_facultades else df
carreras = sorted(df_fac["carrera"].dropna().unique())
sel_carreras = st.sidebar.multiselect("Carrera", carreras, default=[])

dedicaciones = sorted(df["dedicacion"].unique())
sel_dedicacion = st.sidebar.multiselect(
    "Dedicación", dedicaciones, default=dedicaciones,
    help="Tiempo Completo = 40h/sem, Medio Tiempo = 20h/sem, Tiempo Parcial = 10h/sem "
    "(Reglamento de Carrera y Escalafón Docente). Derivado del texto de 'Puesto' cuando "
    "la columna Dedicación no viene explícita en el Excel.",
)

st.sidebar.markdown("---")
st.sidebar.subheader("% de horas dedicadas a Investigación")
pct_min, pct_max = st.sidebar.slider(
    "Rango de % investigación sobre horas totales",
    min_value=0, max_value=100, value=(0, 100), step=1,
    help="Ej: filtrar docentes Tiempo Completo con al menos 25% de sus horas en investigación.",
)

st.sidebar.subheader("Componente de investigación")
sel_componentes = st.sidebar.multiselect(
    "Mostrar solo docentes con horas > 0 en (opcional)",
    list(COMPONENTES.values()), default=[],
)

st.sidebar.subheader("Horas de investigación (absolutas)")
h_min, h_max = int(df["horas_total_investigacion"].min()), int(df["horas_total_investigacion"].max())
sel_horas = st.sidebar.slider("Horas totales de investigación / semana", h_min, h_max, (h_min, h_max))

busqueda = st.sidebar.text_input("Buscar docente por nombre")

# ------------------------------------------------------------------ APLICAR FILTROS
f = df.copy()
if sel_semestres:
    f = f[f["semestre"].isin(sel_semestres)]
if sel_facultades:
    f = f[f["facultad"].isin(sel_facultades)]
if sel_carreras:
    f = f[f["carrera"].isin(sel_carreras)]
if sel_dedicacion:
    f = f[f["dedicacion"].isin(sel_dedicacion)]
f = f[(f["pct_investigacion_100"] >= pct_min) & (f["pct_investigacion_100"] <= pct_max)]
f = f[(f["horas_total_investigacion"] >= sel_horas[0]) & (f["horas_total_investigacion"] <= sel_horas[1])]
if sel_componentes:
    cols = [k for k, v in COMPONENTES.items() if v in sel_componentes]
    mask = False
    for c in cols:
        mask = mask | (f[c] > 0)
    f = f[mask]
if busqueda:
    f = f[f["docente"].str.contains(busqueda.upper(), na=False)]

st.sidebar.markdown("---")
st.sidebar.metric("Filas resultantes", len(f))

if f.empty:
    st.warning("No hay datos para los filtros seleccionados.")
    st.stop()

# ------------------------------------------------------------------ TABS
tab_resumen, tab_detalle, tab_comparativo, tab_anual = st.tabs(
    ["📈 Resumen", "📋 Detalle por docente", "🏛️ Comparativo por facultad/semestre", "🧮 Inversión Anual 2025"]
)

# ===================================================================== RESUMEN
with tab_resumen:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Docentes (filas)", f"{len(f):,}")
    c2.metric("Horas investigación / semana", f"{f['horas_total_investigacion'].sum():,.0f}")
    c3.metric("Costo mensual — carga completa", money(f["costo_total_mensual"].sum()),
              help="horas de dedicación (40/20/10 según TC/MT/TP) x costo/hora x 4.333 semanas")
    c4.metric("Costo mensual — solo investigación", money(f["monto_investigacion_mensual"].sum()),
              help="horas de investigación x costo/hora x 4.333 semanas")

    c5, c6, c7 = st.columns(3)
    c5.metric("Costo mensual — resto de actividades", money(f["monto_no_investigacion_mensual"].sum()))
    c6.metric("Costo semestral — solo investigación", money(f["monto_investigacion_semestral"].sum()))
    c7.metric("% promedio de horas en investigación", f"{f['pct_investigacion_100'].mean():.1f}%")

    st.markdown("### Distribución mensual del costo por componente de investigación")
    comp_cols = [c.replace("horas_", "monto_") + "_mensual" for c in COMPONENTES]
    comp_sum = f[comp_cols].sum().rename(index={c.replace("horas_", "monto_") + "_mensual": v for c, v in COMPONENTES.items()})
    comp_df = comp_sum.reset_index()
    comp_df.columns = ["Componente", "Monto mensual (USD)"]
    comp_df = comp_df.sort_values("Monto mensual (USD)", ascending=False)
    fig = px.bar(comp_df, x="Componente", y="Monto mensual (USD)", text_auto=".2s",
                 color="Componente")
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Investigación vs. Resto de actividades (horas/semana)")
    pie_df = pd.DataFrame({
        "Categoría": ["Investigación", "No investigación"],
        "Horas": [f["horas_total_investigacion"].sum(), f["horas_no_investigacion"].sum()],
    })
    fig2 = px.pie(pie_df, names="Categoría", values="Horas", hole=0.45)
    st.plotly_chart(fig2, use_container_width=True)

# ===================================================================== DETALLE
with tab_detalle:
    st.markdown(f"**{len(f):,} filas** (una fila = un docente en un semestre)")

    cols_mostrar = [
        "semestre", "facultad", "carrera", "docente", "puesto", "dedicacion",
        "horas_dedicacion_semanal", "horas_total_investigacion", "pct_investigacion_100",
        "costo_hora", "costo_total_semanal", "costo_total_mensual", "monto_investigacion_mensual",
        "horas_investigacion_basica", "horas_investigacion_avanzada", "horas_otros_proyectos",
        "horas_doctorados", "horas_otras_actividades", "horas_gestion_investigacion",
        "observaciones",
    ]
    tabla = f[cols_mostrar].rename(columns={
        "semestre": "Semestre", "facultad": "Facultad", "carrera": "Carrera",
        "docente": "Docente", "puesto": "Puesto", "dedicacion": "Dedicación",
        "horas_dedicacion_semanal": "Horas dedicación/sem",
        "horas_total_investigacion": "Horas investigación/sem",
        "pct_investigacion_100": "% Investigación",
        "costo_hora": "Costo/hora", "costo_total_semanal": "Costo semanal total",
        "costo_total_mensual": "Costo mensual total", "monto_investigacion_mensual": "Costo mensual investigación",
        "horas_investigacion_basica": "H. Inv. Básica", "horas_investigacion_avanzada": "H. Inv. Avanzada",
        "horas_otros_proyectos": "H. Otros Proyectos", "horas_doctorados": "H. Doctorados",
        "horas_otras_actividades": "H. Otras Actividades", "horas_gestion_investigacion": "H. Gestión Inv.",
        "observaciones": "Observaciones",
    })
    st.dataframe(
        tabla.sort_values("Horas investigación/sem", ascending=False),
        use_container_width=True, height=520,
        column_config={
            "% Investigación": st.column_config.NumberColumn(format="%.1f%%"),
            "Costo/hora": st.column_config.NumberColumn(format="$%.2f"),
            "Costo semanal total": st.column_config.NumberColumn(format="$%.2f"),
            "Costo mensual total": st.column_config.NumberColumn(format="$%.2f"),
            "Costo mensual investigación": st.column_config.NumberColumn(format="$%.2f"),
        },
    )
    st.download_button(
        "⬇️ Descargar tabla filtrada (CSV)",
        tabla.to_csv(index=False).encode("utf-8"),
        file_name="carga_horaria_filtrado.csv",
        mime="text/csv",
    )

# ===================================================================== COMPARATIVO
with tab_comparativo:
    nivel = st.radio("Agrupar por:", ["Facultad", "Semestre", "Carrera"], horizontal=True)
    campo = {"Facultad": "facultad", "Semestre": "semestre", "Carrera": "carrera"}[nivel]

    agg = f.groupby(campo).agg(
        docentes=("docente", "count"),
        horas_investigacion=("horas_total_investigacion", "sum"),
        costo_mensual_total=("costo_total_mensual", "sum"),
        costo_mensual_investigacion=("monto_investigacion_mensual", "sum"),
        pct_investigacion_prom=("pct_investigacion_100", "mean"),
    ).reset_index().sort_values("costo_mensual_investigacion", ascending=False)

    fig3 = px.bar(
        agg, x=campo, y="costo_mensual_investigacion",
        hover_data=["docentes", "horas_investigacion", "pct_investigacion_prom"],
        labels={"costo_mensual_investigacion": "Costo mensual investigación (USD)"},
    )
    fig3.update_xaxes(tickangle=45)
    st.plotly_chart(fig3, use_container_width=True)

    st.dataframe(
        agg.rename(columns={
            campo: nivel, "docentes": "Docentes", "horas_investigacion": "Horas investigación/sem",
            "costo_mensual_total": "Costo mensual total (USD)",
            "costo_mensual_investigacion": "Costo mensual investigación (USD)",
            "pct_investigacion_prom": "% Investigación promedio",
        }),
        use_container_width=True,
        column_config={
            "Costo mensual total (USD)": st.column_config.NumberColumn(format="$%.2f"),
            "Costo mensual investigación (USD)": st.column_config.NumberColumn(format="$%.2f"),
            "% Investigación promedio": st.column_config.NumberColumn(format="%.1f%%"),
        },
    )

# ===================================================================== INVERSION ANUAL 2025
with tab_anual:
    st.markdown(
        """
        Reproduce la metodología oficial del archivo original (hoja *CALCULO INVERSION 2025*):
        un año calendario cruza tres semestres académicos, por lo que la inversión anual se
        pondera **50% × semestre 2024-2025 + 100% × semestre 2025-2025 + 50% × semestre 2025-2026**.
        Los filtros de la barra lateral (facultad, dedicación, % investigación, etc.) también
        se aplican aquí.
        """
    )
    base = df.copy()
    if sel_facultades:
        base = base[base["facultad"].isin(sel_facultades)]
    if sel_carreras:
        base = base[base["carrera"].isin(sel_carreras)]
    if sel_dedicacion:
        base = base[base["dedicacion"].isin(sel_dedicacion)]
    base = base[(base["pct_investigacion_100"] >= pct_min) & (base["pct_investigacion_100"] <= pct_max)]

    pesos = {"2024-2025": 0.5, "2025-2025": 1.0, "2025-2026": 0.5}
    filas = []
    total_ponderado = 0
    for sem, peso in pesos.items():
        sub = base[base["semestre"] == sem]
        monto_semestral = sub["monto_investigacion_semanal"].sum() * 26
        aporte = monto_semestral * peso
        total_ponderado += aporte
        filas.append({
            "Semestre": sem, "Peso": f"{peso:.0%}", "Docentes": sub["docente"].nunique(),
            "Horas inv./sem (suma)": sub["horas_total_investigacion"].sum(),
            "Monto semestral (USD, x26 sem.)": monto_semestral,
            "Aporte ponderado (USD)": aporte,
        })

    st.dataframe(pd.DataFrame(filas), use_container_width=True,
                 column_config={
                     "Monto semestral (USD, x26 sem.)": st.column_config.NumberColumn(format="$%.2f"),
                     "Aporte ponderado (USD)": st.column_config.NumberColumn(format="$%.2f"),
                 })

    c1, c2 = st.columns(2)
    c1.metric("Inversión anual 2025 ponderada (investigación)", money(total_ponderado))
    c2.metric("Equivalente mensual promedio", money(total_ponderado / 12))

st.markdown("---")
st.caption(
    "Fuente: CARGA HORARIA CONSOLIDADO 2022-2026.xlsx — hojas CH por semestre. "
    "Costo mensual = costo semanal × 4.3333 (26 semanas / 6 meses por semestre)."
)
