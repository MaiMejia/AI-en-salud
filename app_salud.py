import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# ==============================================================================
# 1. CONFIGURACIÓN DE PÁGINA Y ESTILOS EJECUTIVOS
# ==============================================================================
st.set_page_config(
    page_title="IPS Horizonte | Analítica Gerencial y Gobierno de Datos",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
    }
    div[data-testid="stMetric"] {
        background-color: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 12px 16px;
        box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03);
    }
    div[data-testid="stMetricLabel"] {
        font-size: 0.85rem;
        color: #475569;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.55rem;
        color: #0f172a;
    }
    .governance-banner {
        background-color: #fffbeb;
        border-left: 4px solid #d97706;
        padding: 0.85rem 1rem;
        border-radius: 0 6px 6px 0;
        margin-bottom: 1rem;
        color: #78350f;
        font-size: 0.9rem;
    }
    .section-divider {
        margin-top: 1.5rem;
        margin-bottom: 1rem;
        border-top: 1px solid #e2e8f0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DEFAULT_EXCEL_PATH = "IPS_Horizonte_M4T4_datos_v3.xlsx"

PALETTE = {
    "primary": "#0f4c81",
    "secondary": "#2b6cb0",
    "teal": "#0d9488",
    "amber": "#d97706",
    "red": "#dc2626",
    "slate": "#64748b",
}


# ==============================================================================
# 2. CARGA DE DATOS INDEPENDIENTE POR DOMINIO (SIN JOINS CRUZADOS)
# ==============================================================================
@st.cache_data(show_spinner="Cargando fuentes de datos...")
def load_all_sheets(file_source) -> dict[str, pd.DataFrame]:
    """Lee cada pestaña de forma aislada respetando sus tipos y nulos originales."""
    xls = pd.ExcelFile(file_source)
    sheets = {}
    for name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=name)
        sheets[name] = df
    return sheets


def render_governance_warning(title: str, details: str):
    st.markdown(
        f"""
        <div class="governance-banner">
            <strong>⚠️ Advertencia de Gobierno y Limitaciones de Datos ({title}):</strong><br>
            {details}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_contextual_prompt(
    domain_name: str,
    granularity: str,
    applied_filters: dict,
    kpis_summary: dict,
    alerts_summary: str,
    limitations: str,
    df_preview: pd.DataFrame,
):
    """Genera una caja desplegable con un prompt estricto basado únicamente en lo filtrado."""
    filters_str = ", ".join([f"{k}: {v}" for k, v in applied_filters.items()]) or "Sin filtros específicos (vista completa del dominio)"
    kpis_str = "\n".join([f"- {k}: {v}" for k, v in kpis_summary.items()])
    preview_csv = df_preview.head(20).to_csv(index=False)

    prompt_text = f"""Actúa como un analista senior de gestión clínica y operaciones en salud para la IPS Horizonte.
Analiza EXCLUSIVAMENTE los datos proporcionados a continuación correspondientes al dominio "{domain_name}".

1. METADATOS Y CONTEXTO DE LA VISTA FILTRADA
- Granularidad de la fuente: {granularity}
- Filtros aplicados en pantalla: {filters_str}
- Limitaciones estructurales conocidas: {limitations}

2. INDICADORES CLAVE EN PANTALLA (KPIs)
{kpis_str}

3. RESUMEN DE ALERTAS DE CALIDAD DE DATOS EN ESTA SELECCIÓN
{alerts_summary}

4. MUESTRA DE DATOS FILTRADOS (máximo 20 filas en formato CSV)
```csv
{preview_csv.strip()}
```

5. INSTRUCCIONES ESTRICTAS DE ANÁLISIS (OBLIGATORIAS)
- CERO INVENCIÓN: No inventes cifras, costos, fechas calendario, servicios no incluidos ni estándares regulatorios externos que no estén en el texto.
- PROHIBIDO ASUMIR CAUSALIDAD: Describe únicamente asociaciones observadas, brechas, tendencias descriptivas o valores atípicos. No afirmes que una variable causa otra sin evidencia experimental o clínica adjunta.
- RESPETO A NULOS Y ATÍPICOS: Trata los valores faltantes como pendientes de validación (nunca como cero o "No") y señala explícitamente cómo los registros con alertas de calidad afectan la interpretación de los promedios o totales.
- ENTREGABLE ESPERADO:
  a) 3 hallazgos descriptivos objetivos respaldados por los números exactos suministrados.
  b) 2 riesgos operativos o de calidad de registro identificados en esta vista.
  c) 3 preguntas de validación operativa para los líderes de área antes de tomar decisiones."""

    with st.expander("🤖 Prompt contextual para análisis con IA (basado en los filtros actuales)", expanded=False):
        st.caption(
            "Copia este prompt y pégalo en tu asistente de IA. Incluye únicamente los agregados y registros visibles en tu filtro actual con reglas estrictas contra alucinaciones y sesgos causales."
        )
        st.code(prompt_text, language="markdown")


def render_alerts_section(
    df: pd.DataFrame,
    alert_cols: list[str],
    key_prefix: str,
    context_cols: list[str],
):
    """Renderiza un explorador filtrable de alertas de calidad de datos por pestaña."""
    st.subheader("🚨 Auditoría de Alertas y Excepciones de Calidad en el Registro")

    existing_alerts = [c for c in alert_cols if c in df.columns]
    if not existing_alerts:
        st.info("Esta tabla no contiene columnas booleanas de alerta automatizada.")
        return

    any_alert_mask = df[existing_alerts].fillna(False).any(axis=1)
    df_alerts = df[any_alert_mask].copy()

    col_f1, col_f2 = st.columns([2, 1])
    with col_f1:
        selected_alert_types = st.multiselect(
            "Filtrar por regla de alerta activada:",
            options=existing_alerts,
            default=existing_alerts,
            key=f"{key_prefix}_alert_types",
        )
    with col_f2:
        show_all_rows = st.checkbox(
            "Mostrar también registros sin alertas",
            value=False,
            key=f"{key_prefix}_show_all",
        )

    if show_all_rows:
        display_df = df.copy()
    else:
        if selected_alert_types:
            mask = df[selected_alert_types].fillna(False).any(axis=1)
            display_df = df[mask].copy()
        else:
            display_df = df_alerts.copy()

    c1, c2, c3 = st.columns(3)
    c1.metric("Registros evaluados (vista actual)", f"{len(df):,}")
    c2.metric("Registros con al menos 1 alerta", f"{int(any_alert_mask.sum()):,}")
    pct_clean = ((len(df) - int(any_alert_mask.sum())) / len(df) * 100) if len(df) > 0 else 0.0
    c3.metric("Registros sin alertas activas", f"{pct_clean:.1f}%")

    if display_df.empty:
        st.success("✅ No se encontraron excepciones de calidad bajo los filtros seleccionados.")
    else:
        ordered_cols = [c for c in context_cols if c in display_df.columns] + [
            c for c in display_df.columns if c not in context_cols
        ]
        st.dataframe(display_df[ordered_cols], use_container_width=True, hide_index=True)


# ==============================================================================
# 3. VISTAS POR PÁGINA
# ==============================================================================
def page_executive_overview(sheets: dict[str, pd.DataFrame]):
    st.title("🏥 IPS Horizonte — Vista Ejecutiva y Arquitectura de Datos")
    st.caption(
        "Tablero de control gerencial desacoplado por dominio funcional. Cada fuente conserva su granularidad nativa para evitar sesgos de agregación."
    )

    render_governance_warning(
        "Integración entre fuentes",
        "Las tablas de Operaciones (semanal, 3 especialidades), Talento Humano (mensual por turno/servicio), Inventarios (mensual institucional sin servicio), Equipos Biomédicos (snapshot único con fallas a 90 días) y Auditoría (eventos individuales) NO comparten llaves homogéneas ni incluyen información de costos. No se realizan cruces (joins) entre dominios.",
    )

    df_op = sheets["Operaciones_semanal"]
    df_th = sheets["Talento_humano"]
    df_inv = sheets["Inventarios"]
    df_eq = sheets["Equipos_biomedicos"]
    df_aud = sheets["Auditoria_registros"]
    df_cc = sheets["Control_calidad"]
    df_dic = sheets["Diccionario_modelo"]

    st.subheader("📌 Pulso Rápido por Dominio (Sin Cruce de Fuentes)")
    c1, c2, c3, c4, c5 = st.columns(5)

    with c1:
        st.metric(
            "Operaciones (8 sem.)",
            f"{df_op['citas_atendidas'].sum():,} citas",
            f"Asistencia prom: {df_op['tasa_asistencia_pct'].mean():.1f}%",
        )
    with c2:
        th_alerts = int((df_th["alerta_ausencias_atipicas"] | df_th["alerta_horas_extra_faltantes"]).sum())
        st.metric(
            "Talento Humano (12m)",
            f"{df_th['ID_trabajador'].nunique()} trabajadores",
            f"{th_alerts} alertas calidad",
            delta_color="inverse",
        )
    with c3:
        inv_alerts = int(
            (
                df_inv["alerta_consumo_negativo"]
                | df_inv["alerta_lead_time_atipico"]
                | df_inv["alerta_existencias_faltantes"]
            ).sum()
        )
        st.metric(
            "Inventarios (12m)",
            f"{df_inv['Insumo'].nunique()} insumos",
            f"{inv_alerts} alertas calidad",
            delta_color="inverse",
        )
    with c4:
        fuera_serv = int((df_eq["Estado"] == "Fuera de servicio").sum())
        st.metric(
            "Equipos Biomédicos",
            f"{len(df_eq)} equipos",
            f"{fuera_serv} fuera de servicio",
            delta_color="inverse",
        )
    with c5:
        comp_pct = (df_aud["registro_completo_basico"] == "Sí").mean() * 100
        st.metric(
            "Auditoría Clínica",
            f"{len(df_aud)} registros",
            f"{comp_pct:.1f}% completo básico",
        )

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    col_left, col_right = st.columns([1.15, 1])

    with col_left:
        st.subheader("🧭 Mapa de Hallazgos de Calidad por Fuente")
        cc_counts = df_cc.groupby(["Fuente", "Tipo de revisión"]).size().reset_index(name="Hallazgos")
        fig_cc = px.bar(
            cc_counts,
            x="Hallazgos",
            y="Fuente",
            color="Tipo de revisión",
            orientation="h",
            title="Distribución de reglas y hallazgos documentados en Control de Calidad",
            color_discrete_sequence=px.colors.qualitative.Safe,
        )
        fig_cc.update_layout(
            height=380,
            margin=dict(l=10, r=10, t=40, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=-0.45, xanchor="left", x=0),
            xaxis_title="Cantidad de reglas / hallazgos",
            yaxis_title="",
        )
        st.plotly_chart(fig_cc, use_container_width=True)

    with col_right:
        st.subheader("🗂️ Matriz de Granularidad y Limitaciones")
        st.dataframe(
            df_dic[["Área", "Granularidad (una fila representa)", "Temporalidad", "Limitación para el modelo"]],
            use_container_width=True,
            hide_index=True,
            height=380,
        )

    st.subheader("📋 Registro Consolidado de Reglas de Control de Calidad")
    fuente_sel = st.multiselect(
        "Filtrar hallazgos por fuente:",
        options=sorted(df_cc["Fuente"].unique()),
        default=sorted(df_cc["Fuente"].unique()),
    )
    df_cc_filtered = df_cc[df_cc["Fuente"].isin(fuente_sel)]
    st.dataframe(df_cc_filtered, use_container_width=True, hide_index=True)

    render_contextual_prompt(
        domain_name="Vista Ejecutiva - Gobierno y Calidad de Datos",
        granularity="Resumen transversal de 5 dominios independientes + matriz de control de calidad",
        applied_filters={"Fuentes en matriz de calidad": ", ".join(fuente_sel)},
        kpis_summary={
            "Total hallazgos documentados": len(df_cc_filtered),
            "Citas atendidas (Operaciones 8 sem)": f"{df_op['citas_atendidas'].sum():,}",
            "Trabajadores únicos (Talento Humano)": df_th["ID_trabajador"].nunique(),
            "Equipos inventariados": len(df_eq),
            "Registros auditados": len(df_aud),
        },
        alerts_summary=f"Se muestran {len(df_cc_filtered)} reglas de gobernanza activas en {len(fuente_sel)} fuentes.",
        limitations="Ausencia de costos contables; no existe llave común servicio-periodo entre todas las tablas; umbrales de alertas son exploratorios.",
        df_preview=df_cc_filtered,
    )


def page_operaciones(df: pd.DataFrame):
    st.title("📅 Operaciones Semanales (Consulta Externa)")
    st.caption("Granularidad: Una fila por semana × especialidad | Cobertura: Semanas 1 a 8 (sin fecha calendario).")

    render_governance_warning(
        "Operaciones_semanal",
        "Los datos cubren exactamente 8 semanas consecutivas sin fecha calendario ni mes asociado, y corresponden únicamente a 3 especialidades (Medicina General, Cardiología y Fisioterapia). No deben extrapolarse a toda la IPS ni unirse por mes con otras tablas.",
    )

    col_f1, col_f2 = st.columns([2, 1])
    with col_f1:
        esp_sel = st.multiselect(
            "Especialidad:",
            options=sorted(df["especialidad"].unique()),
            default=sorted(df["especialidad"].unique()),
        )
    with col_f2:
        sem_range = st.slider(
            "Rango de semanas:",
            min_value=int(df["semana"].min()),
            max_value=int(df["semana"].max()),
            value=(int(df["semana"].min()), int(df["semana"].max())),
        )

    dff = df[
        (df["especialidad"].isin(esp_sel))
        & (df["semana"] >= sem_range[0])
        & (df["semana"] <= sem_range[1])
    ].copy()

    if dff.empty:
        st.warning("No hay registros para la combinación de filtros seleccionada.")
        return

    tot_sol = int(dff["solicitudes"].sum())
    tot_asig = int(dff["citas_asignadas"].sum())
    tot_aten = int(dff["citas_atendidas"].sum())
    brecha_no_asig = tot_sol - tot_asig
    tasa_asist_pond = (tot_aten / tot_asig * 100) if tot_asig > 0 else 0.0
    tasa_inasist_pond = (dff["inasistencias"].sum() / tot_asig * 100) if tot_asig > 0 else 0.0
    util_pond = (dff["horas_utilizadas"].sum() / dff["horas_disponibles"].sum() * 100) if dff["horas_disponibles"].sum() > 0 else 0.0

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Solicitudes recibidas", f"{tot_sol:,}", f"{brecha_no_asig:,} sin asignar")
    k2.metric("Citas atendidas", f"{tot_aten:,}", f"De {tot_asig:,} asignadas")
    k3.metric("Tasa asistencia efectiva", f"{tasa_asist_pond:.1f}%")
    k4.metric("Tasa inasistencia", f"{tasa_inasist_pond:.1f}%", f"{int(dff['inasistencias'].sum())} inasistencias", delta_color="inverse")
    k5.metric("Utilización capacidad horaria", f"{util_pond:.1f}%", f"{dff['horas_utilizadas'].sum():.1f} / {dff['horas_disponibles'].sum()} h")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        fig_embudo = px.line(
            dff,
            x="semana",
            y="utilizacion_pct",
            color="especialidad",
            markers=True,
            title="Evolución semanal de utilización de horas disponibles (%)",
            labels={"semana": "Semana", "utilizacion_pct": "Utilización (%)", "especialidad": "Especialidad"},
            color_discrete_sequence=[PALETTE["primary"], PALETTE["teal"], PALETTE["amber"]],
        )
        fig_embudo.update_layout(height=360, xaxis=dict(dtick=1))
        st.plotly_chart(fig_embudo, use_container_width=True)

    with g2:
        agg_esp = (
            dff.groupby("especialidad", as_index=False)[
                ["citas_atendidas", "inasistencias", "cancelaciones"]
            ]
            .sum()
            .melt(id_vars="especialidad", var_name="Desenlace", value_name="Cantidad")
        )
        fig_des = px.bar(
            agg_esp,
            x="especialidad",
            y="Cantidad",
            color="Desenlace",
            barmode="stack",
            title="Desenlace de citas asignadas por especialidad (acumulado)",
            labels={"especialidad": "Especialidad", "Cantidad": "Número de citas"},
            color_discrete_map={
                "citas_atendidas": PALETTE["primary"],
                "inasistencias": PALETTE["red"],
                "cancelaciones": PALETTE["amber"],
            },
        )
        fig_des.update_layout(height=360)
        st.plotly_chart(fig_des, use_container_width=True)

    fig_dem = go.Figure()
    for esp in esp_sel:
        sub = dff[dff["especialidad"] == esp]
        fig_dem.add_trace(
            go.Bar(
                x=sub["semana"],
                y=sub["solicitudes"] - sub["citas_asignadas"],
                name=f"Brecha no asignada - {esp}",
            )
        )
    fig_dem.update_layout(
        barmode="group",
        title="Demanda insatisfecha semanal (Solicitudes menos Citas Asignadas)",
        xaxis_title="Semana",
        yaxis_title="Solicitudes no asignadas",
        height=320,
        xaxis=dict(dtick=1),
    )
    st.plotly_chart(fig_dem, use_container_width=True)

    render_alerts_section(
        dff,
        alert_cols=["alerta_denominador_cero"],
        key_prefix="op",
        context_cols=["semana", "especialidad", "solicitudes", "citas_asignadas", "citas_atendidas", "alerta_denominador_cero"],
    )

    render_contextual_prompt(
        domain_name="Operaciones Semanales",
        granularity="Semana × Especialidad (Semanas 1 a 8)",
        applied_filters={"Especialidades": ", ".join(esp_sel), "Semanas": f"{sem_range[0]} a {sem_range[1]}"},
        kpis_summary={
            "Solicitudes totales": tot_sol,
            "Citas asignadas": tot_asig,
            "Citas atendidas": tot_aten,
            "Brecha solicitudes vs asignadas": brecha_no_asig,
            "Tasa de asistencia ponderada": f"{tasa_asist_pond:.2f}%",
            "Tasa de inasistencia ponderada": f"{tasa_inasist_pond:.2f}%",
            "Utilización de horas": f"{util_pond:.2f}%",
        },
        alerts_summary=f"Alertas de denominador cero: {int(dff['alerta_denominador_cero'].sum())} registros.",
        limitations="Sin fecha calendario ni mes; cobertura limitada a 3 especialidades; sin información financiera o de costos.",
        df_preview=dff,
    )


def page_talento_humano(df: pd.DataFrame):
    st.title("👥 Talento Humano y Turnos Asistenciales")
    st.caption("Granularidad: Una fila por mes × trabajador × servicio × turno | Periodo: 2025-11 a 2026-10.")

    render_governance_warning(
        "Talento_humano",
        "Un mismo trabajador puede aparecer en múltiples filas si rota entre servicios o turnos en un mismo mes. Evita sumar Horas_programadas por trabajador sin validar su asignación. Existen 2 valores nulos en Horas_extra (no imputar como 0) y 1 registro atípico de 35 días de ausencia (umbral exploratorio > 10 días).",
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        mes_sel = st.multiselect("Mes:", sorted(df["Mes"].unique()), default=sorted(df["Mes"].unique()))
    with c2:
        serv_sel = st.multiselect("Servicio:", sorted(df["Servicio"].unique()), default=sorted(df["Servicio"].unique()))
    with c3:
        cargo_sel = st.multiselect("Cargo:", sorted(df["Cargo"].unique()), default=sorted(df["Cargo"].unique()))
    with c4:
        turno_sel = st.multiselect("Turno:", sorted(df["Turno"].unique()), default=sorted(df["Turno"].unique()))

    dff = df[
        df["Mes"].isin(mes_sel)
        & df["Servicio"].isin(serv_sel)
        & df["Cargo"].isin(cargo_sel)
        & df["Turno"].isin(turno_sel)
    ].copy()

    if dff.empty:
        st.warning("No hay registros para los filtros seleccionados.")
        return

    horas_prog = int(dff["Horas_programadas"].sum())
    horas_trab = int(dff["Horas_trabajadas"].sum())
    brecha_tot = int(dff["brecha_horas"].sum())
    horas_extra_valid = dff["Horas_extra"].dropna().sum()
    nulos_he = int(dff["Horas_extra"].isna().sum())
    aus_atipicas = int(dff["alerta_ausencias_atipicas"].sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Registros (Mes-Trab-Serv-Turno)", f"{len(dff):,}", f"{dff['ID_trabajador'].nunique()} trabajadores únicos")
    k2.metric("Horas trabajadas vs prog.", f"{horas_trab:,} h", f"Brecha: {brecha_tot:+,} h")
    k3.metric("Horas extra reportadas", f"{horas_extra_valid:,.0f} h", f"{nulos_he} nulos excluidos")
    k4.metric("Días de ausencia acumulados", f"{int(dff['Ausencias_dias'].sum()):,} d")
    k5.metric("Alertas calidad activas", f"{aus_atipicas + nulos_he}", f"{aus_atipicas} aus. atípicas | {nulos_he} HE nulas", delta_color="inverse")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        trend_th = dff.groupby("Mes", as_index=False)[["Horas_programadas", "Horas_trabajadas"]].sum()
        fig_th = px.line(
            trend_th,
            x="Mes",
            y=["Horas_programadas", "Horas_trabajadas"],
            markers=True,
            title="Evolución mensual de horas programadas vs. trabajadas",
            labels={"value": "Horas", "variable": "Métrica", "Mes": "Mes"},
            color_discrete_map={"Horas_programadas": PALETTE["slate"], "Horas_trabajadas": PALETTE["primary"]},
        )
        fig_th.update_layout(height=360)
        st.plotly_chart(fig_th, use_container_width=True)

    with g2:
        brecha_serv = dff.groupby(["Servicio", "Cargo"], as_index=False)["brecha_horas"].sum()
        fig_br = px.bar(
            brecha_serv,
            x="Servicio",
            y="brecha_horas",
            color="Cargo",
            barmode="group",
            title="Brecha acumulada de horas (Trabajadas - Programadas) por Servicio y Cargo",
            labels={"brecha_horas": "Brecha (horas)", "Servicio": "Servicio"},
            color_discrete_sequence=[PALETTE["primary"], PALETTE["teal"], PALETTE["amber"]],
        )
        fig_br.update_layout(height=360)
        st.plotly_chart(fig_br, use_container_width=True)

    render_alerts_section(
        dff,
        alert_cols=["alerta_ausencias_atipicas", "alerta_horas_extra_faltantes"],
        key_prefix="th",
        context_cols=[
            "Mes",
            "ID_trabajador",
            "Servicio",
            "Turno",
            "Cargo",
            "Ausencias_dias",
            "Horas_extra",
            "alerta_ausencias_atipicas",
            "alerta_horas_extra_faltantes",
        ],
    )

    render_contextual_prompt(
        domain_name="Talento Humano",
        granularity="Mes × Trabajador × Servicio × Turno",
        applied_filters={
            "Meses": f"{len(mes_sel)} seleccionados",
            "Servicios": ", ".join(serv_sel),
            "Cargos": ", ".join(cargo_sel),
            "Turnos": ", ".join(turno_sel),
        },
        kpis_summary={
            "Filas analizadas": len(dff),
            "Trabajadores únicos": dff["ID_trabajador"].nunique(),
            "Horas programadas": horas_prog,
            "Horas trabajadas": horas_trab,
            "Brecha neta de horas": brecha_tot,
            "Horas extra (excluyendo nulos)": horas_extra_valid,
            "Días de ausencia totales": int(dff["Ausencias_dias"].sum()),
        },
        alerts_summary=f"Ausencias atípicas (>10d): {aus_atipicas}; Horas extra faltantes (nulos): {nulos_he}.",
        limitations="Trabajadores repetidos por rotación de turno/servicio; umbral de ausencia >10 días es exploratorio; nulos en Horas_extra no deben asumirse como 0.",
        df_preview=dff,
    )


def page_inventarios(df: pd.DataFrame):
    st.title("📦 Inventarios y Abastecimiento Institucional")
    st.caption("Granularidad: Una fila por mes × insumo | Cobertura institucional (sin asignación por servicio).")

    render_governance_warning(
        "Inventarios",
        "Los datos son institucionales por insumo y mes; no están desagregados por servicio asistencial. Contiene 1 consumo negativo (-250 en Guantes de nitrilo, 2026-04), 1 lead time atípico (200 días en Catéteres IV, 2026-05), 2 existencias nulas y 1 lead time nulo. Los ratios excluyen automáticamente consumos negativos o existencias faltantes.",
    )

    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        ins_sel = st.multiselect("Insumo:", sorted(df["Insumo"].unique()), default=sorted(df["Insumo"].unique()))
    with c2:
        prov_sel = st.multiselect("Proveedor:", sorted(df["Proveedor"].unique()), default=sorted(df["Proveedor"].unique()))
    with c3:
        excluir_anomalias = st.checkbox("Excluir consumo negativo en gráficos", value=True)

    dff = df[df["Insumo"].isin(ins_sel) & df["Proveedor"].isin(prov_sel)].copy()

    if dff.empty:
        st.warning("No hay registros para los filtros seleccionados.")
        return

    df_valid_cons = dff[dff["Consumo_mensual"] > 0] if excluir_anomalias else dff
    cons_tot = int(df_valid_cons["Consumo_mensual"].sum())
    comp_tot = int(dff["Compras"].sum())
    exist_prom = dff["Existencias"].dropna().mean()
    lt_mediana = dff["Lead_time_dias"].dropna().median()
    total_alertas = int(
        (
            dff["alerta_consumo_negativo"]
            | dff["alerta_lead_time_atipico"]
            | dff["alerta_existencias_faltantes"]
        ).sum()
    )

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Consumo acumulado", f"{cons_tot:,} unid.", "Excluye negativos" if excluir_anomalias else "Incluye negativos")
    k2.metric("Compras acumuladas", f"{comp_tot:,} unid.")
    k3.metric("Existencias promedio", f"{exist_prom:,.0f} unid." if not np.isnan(exist_prom) else "N/D", f"{int(dff['Existencias'].isna().sum())} nulos")
    k4.metric("Lead time mediano", f"{lt_mediana:.1f} días" if not np.isnan(lt_mediana) else "N/D", "Mediana robusta a atípicos")
    k5.metric("Registros con alertas", f"{total_alertas}", delta_color="inverse")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        fig_cons = px.line(
            df_valid_cons,
            x="Fecha",
            y="Consumo_mensual",
            color="Insumo",
            markers=True,
            title="Tendencia mensual de consumo por insumo",
            labels={"Fecha": "Mes", "Consumo_mensual": "Unidades consumidas"},
        )
        fig_cons.update_layout(height=360)
        st.plotly_chart(fig_cons, use_container_width=True)

    with g2:
        fig_ratio = px.box(
            dff.dropna(subset=["ratio_existencias_consumo"]),
            x="Insumo",
            y="ratio_existencias_consumo",
            color="Proveedor",
            points="all",
            title="Distribución de cobertura (Ratio Existencias / Consumo)",
            labels={"ratio_existencias_consumo": "Meses de cobertura (Ratio)", "Insumo": "Insumo"},
        )
        fig_ratio.update_layout(height=360)
        st.plotly_chart(fig_ratio, use_container_width=True)

    render_alerts_section(
        dff,
        alert_cols=["alerta_consumo_negativo", "alerta_lead_time_atipico", "alerta_existencias_faltantes"],
        key_prefix="inv",
        context_cols=[
            "Fecha",
            "Insumo",
            "Proveedor",
            "Consumo_mensual",
            "Existencias",
            "Lead_time_dias",
            "alerta_consumo_negativo",
            "alerta_lead_time_atipico",
            "alerta_existencias_faltantes",
        ],
    )

    render_contextual_prompt(
        domain_name="Inventarios y Abastecimiento",
        granularity="Mes × Insumo (Nivel Institucional)",
        applied_filters={
            "Insumos": ", ".join(ins_sel),
            "Proveedores": ", ".join(prov_sel),
            "Exclusión de consumo negativo en cálculo": str(excluir_anomalias),
        },
        kpis_summary={
            "Consumo acumulado (según filtro)": cons_tot,
            "Compras acumuladas": comp_tot,
            "Existencias promedio (registros válidos)": f"{exist_prom:,.1f}" if not np.isnan(exist_prom) else "N/D",
            "Lead time mediano": f"{lt_mediana:.1f} días" if not np.isnan(lt_mediana) else "N/D",
            "Registros con alertas": total_alertas,
        },
        alerts_summary=(
            f"Consumo negativo: {int(dff['alerta_consumo_negativo'].sum())}; "
            f"Lead time atípico (>60d): {int(dff['alerta_lead_time_atipico'].sum())}; "
            f"Existencias faltantes: {int(dff['alerta_existencias_faltantes'].sum())}."
        ),
        limitations="No existe asignación de insumos por servicio clínico; umbral de lead time >60 días es exploratorio.",
        df_preview=dff,
    )


def page_equipos(df: pd.DataFrame):
    st.title("🩺 Inventario y Riesgo de Equipos Biomédicos")
    st.caption("Granularidad: Una fila por equipo biomédico | Corte tipo Snapshot + ventana acumulada de fallas a 90 días.")

    render_governance_warning(
        "Equipos_biomedicos",
        "Esta tabla es una fotografía de estado (snapshot) con fallas acumuladas de los últimos 90 días; no posee fecha de observación histórica para construir series mensuales. Un equipo no tiene criticidad asignada (se etiqueta como 'Sin clasificar' sin imputar) y el equipo EQ-040 presenta 140 horas de indisponibilidad (umbral exploratorio > 100h).",
    )

    df_clean = df.copy()
    df_clean["Criticidad_display"] = df_clean["Criticidad"].fillna("Sin clasificar")

    c1, c2, c3 = st.columns(3)
    with c1:
        serv_sel = st.multiselect("Servicio:", sorted(df_clean["Servicio"].unique()), default=sorted(df_clean["Servicio"].unique()))
    with c2:
        crit_sel = st.multiselect(
            "Criticidad:",
            options=sorted(df_clean["Criticidad_display"].unique()),
            default=sorted(df_clean["Criticidad_display"].unique()),
        )
    with c3:
        est_sel = st.multiselect("Estado:", sorted(df_clean["Estado"].unique()), default=sorted(df_clean["Estado"].unique()))

    dff = df_clean[
        df_clean["Servicio"].isin(serv_sel)
        & df_clean["Criticidad_display"].isin(crit_sel)
        & df_clean["Estado"].isin(est_sel)
    ].copy()

    if dff.empty:
        st.warning("No hay equipos que coincidan con los filtros seleccionados.")
        return

    tot_eq = len(dff)
    operativos = int((dff["Estado"] == "Operativo").sum())
    fuera_serv = int((dff["Estado"] == "Fuera de servicio").sum())
    fallas_tot = int(dff["Fallas_90_dias"].sum())
    indisp_tot = int(dff["Horas_indisponibilidad"].sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Equipos en vista", f"{tot_eq}")
    k2.metric("Operativos", f"{operativos}", f"{(operativos / tot_eq * 100):.1f}%")
    k3.metric("Fuera de servicio", f"{fuera_serv}", delta_color="inverse")
    k4.metric("Fallas (ventana 90 días)", f"{fallas_tot}")
    k5.metric("Horas indisponibilidad", f"{indisp_tot:,} h", f"Mediana: {dff['Horas_indisponibilidad'].median():.1f} h")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        fig_sc = px.scatter(
            dff,
            x="Fallas_90_dias",
            y="Horas_indisponibilidad",
            color="Criticidad_display",
            symbol="Estado",
            hover_data=["ID_equipo", "Tipo_equipo", "Servicio"],
            title="Matriz de Riesgo: Fallas (90 días) vs. Horas de Indisponibilidad",
            labels={
                "Fallas_90_dias": "Fallas en últimos 90 días",
                "Horas_indisponibilidad": "Horas de indisponibilidad",
                "Criticidad_display": "Criticidad",
            },
            color_discrete_map={
                "Alta": PALETTE["red"],
                "Media": PALETTE["amber"],
                "Baja": PALETTE["teal"],
                "Sin clasificar": PALETTE["slate"],
            },
        )
        fig_sc.update_traces(marker=dict(size=11))
        fig_sc.update_layout(height=370)
        st.plotly_chart(fig_sc, use_container_width=True)

    with g2:
        agg_eq = dff.groupby(["Servicio", "Estado"], as_index=False).size()
        fig_bar = px.bar(
            agg_eq,
            x="Servicio",
            y="size",
            color="Estado",
            barmode="stack",
            title="Estado operativo de equipos por Servicio",
            labels={"size": "Cantidad de equipos", "Servicio": "Servicio"},
            color_discrete_map={"Operativo": PALETTE["primary"], "Fuera de servicio": PALETTE["red"]},
        )
        fig_bar.update_layout(height=370)
        st.plotly_chart(fig_bar, use_container_width=True)

    render_alerts_section(
        dff,
        alert_cols=["alerta_indisponibilidad_atipica", "alerta_criticidad_faltante"],
        key_prefix="eq",
        context_cols=[
            "ID_equipo",
            "Tipo_equipo",
            "Servicio",
            "Criticidad_display",
            "Estado",
            "Fallas_90_dias",
            "Horas_indisponibilidad",
            "alerta_indisponibilidad_atipica",
            "alerta_criticidad_faltante",
        ],
    )

    render_contextual_prompt(
        domain_name="Equipos Biomédicos",
        granularity="Snapshot por Equipo (ID_equipo) + ventana de fallas 90 días",
        applied_filters={
            "Servicios": ", ".join(serv_sel),
            "Criticidad": ", ".join(crit_sel),
            "Estado": ", ".join(est_sel),
        },
        kpis_summary={
            "Total equipos": tot_eq,
            "Operativos": operativos,
            "Fuera de servicio": fuera_serv,
            "Fallas acumuladas (90 días)": fallas_tot,
            "Horas de indisponibilidad acumuladas": indisp_tot,
        },
        alerts_summary=(
            f"Indisponibilidad atípica (>100h): {int(dff['alerta_indisponibilidad_atipica'].sum())}; "
            f"Criticidad faltante: {int(dff['alerta_criticidad_faltante'].sum())}."
        ),
        limitations="Snapshot puntual sin serie de tiempo mensual; umbral de 100 horas es exploratorio; criticidad nula mostrada como 'Sin clasificar'.",
        df_preview=dff.drop(columns=["Criticidad_display"]),
    )


def page_auditoria(df: pd.DataFrame):
    st.title("📑 Auditoría de Calidad de Registros Asistenciales")
    st.caption("Granularidad: Una fila por registro clínico individual (ID_registro) | Total base: 98 registros.")

    render_governance_warning(
        "Auditoria_registros",
        "El indicador compuesto 'registro_completo_basico' evalúa Consentimiento, Firma profesional, Diagnóstico y Plan de alta, pero NO incluye Valoración del dolor. Existe 1 registro sin fecha (excluido de vistas temporales) y 3 valores nulos en Valoración del dolor (nunca deben interpretarse como 'No').",
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        serv_sel = st.multiselect("Servicio:", sorted(df["Servicio"].unique()), default=sorted(df["Servicio"].unique()))
    with c2:
        aud_sel = st.multiselect(
            "Resultado Auditoría Previa:",
            sorted(df["Auditoría_previa"].unique()),
            default=sorted(df["Auditoría_previa"].unique()),
        )
    with c3:
        ev_sel = st.multiselect(
            "Evento Adverso:",
            sorted(df["Evento_adverso"].unique()),
            default=sorted(df["Evento_adverso"].unique()),
        )

    dff = df[
        df["Servicio"].isin(serv_sel)
        & df["Auditoría_previa"].isin(aud_sel)
        & df["Evento_adverso"].isin(ev_sel)
    ].copy()

    if dff.empty:
        st.warning("No hay registros asistenciales que coincidan con los filtros.")
        return

    tot_reg = len(dff)
    comp_si = int((dff["registro_completo_basico"] == "Sí").sum())
    ev_adv = int((dff["Evento_adverso"] == "Sí").sum())
    obs_aud = int((dff["Auditoría_previa"] == "Observación").sum())
    nulos_dolor = int(dff["Valoración_dolor"].isna().sum())
    nulos_fecha = int(dff["Fecha"].isna().sum())

    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Registros auditados", f"{tot_reg}")
    k2.metric("Cumplimiento básico", f"{(comp_si / tot_reg * 100):.1f}%", f"{comp_si} de {tot_reg} registros")
    k3.metric("Con observación previa", f"{obs_aud}", f"{(obs_aud / tot_reg * 100):.1f}%", delta_color="inverse")
    k4.metric("Eventos adversos", f"{ev_adv}", f"{(ev_adv / tot_reg * 100):.1f}%", delta_color="inverse")
    k5.metric("Campos críticos nulos", f"{nulos_dolor + nulos_fecha}", f"{nulos_dolor} dolor | {nulos_fecha} fecha", delta_color="inverse")

    st.markdown('<div class="section-divider"></div>', unsafe_allow_html=True)

    g1, g2 = st.columns(2)
    with g1:
        componentes = pd.DataFrame(
            {
                "Componente": [
                    "Consentimiento (Presente)",
                    "Firma profesional (Sí)",
                    "Diagnóstico (Registrado)",
                    "Plan de alta (Registrado)",
                    "Valoración dolor (Sí - excl. nulos)",
                ],
                "Cumplimiento (%)": [
                    (dff["Consentimiento"] == "Presente").mean() * 100,
                    (dff["Firma_profesional"] == "Sí").mean() * 100,
                    (dff["Diagnóstico"] == "Registrado").mean() * 100,
                    (dff["Plan_alta"] == "Registrado").mean() * 100,
                    (dff["Valoración_dolor"].dropna() == "Sí").mean() * 100
                    if len(dff["Valoración_dolor"].dropna()) > 0
                    else 0.0,
                ],
            }
        )
        fig_comp = px.bar(
            componentes,
            x="Cumplimiento (%)",
            y="Componente",
            orientation="h",
            range_x=[0, 105],
            text=componentes["Cumplimiento (%)"].map(lambda x: f"{x:.1f}%"),
            title="Cumplimiento por componente documental del registro",
            color_discrete_sequence=[PALETTE["primary"]],
        )
        fig_comp.update_layout(height=360, yaxis_title="")
        st.plotly_chart(fig_comp, use_container_width=True)

    with g2:
        agg_serv = dff.groupby(["Servicio", "registro_completo_basico"], as_index=False).size()
        fig_serv = px.bar(
            agg_serv,
            x="Servicio",
            y="size",
            color="registro_completo_basico",
            barmode="group",
            title="Registro completo básico por Servicio",
            labels={"size": "Cantidad de registros", "registro_completo_basico": "Completo básico"},
            color_discrete_map={"Sí": PALETTE["teal"], "No": PALETTE["red"]},
        )
        fig_serv.update_layout(height=360)
        st.plotly_chart(fig_serv, use_container_width=True)

    render_alerts_section(
        dff,
        alert_cols=["alerta_fecha_faltante", "alerta_valoracion_faltante"],
        key_prefix="aud",
        context_cols=[
            "ID_registro",
            "Servicio",
            "Fecha",
            "registro_completo_basico",
            "Valoración_dolor",
            "Evento_adverso",
            "Auditoría_previa",
            "alerta_fecha_faltante",
            "alerta_valoracion_faltante",
        ],
    )

    render_contextual_prompt(
        domain_name="Auditoría de Registros Asistenciales",
        granularity="Registro asistencial individual (ID_registro)",
        applied_filters={
            "Servicios": ", ".join(serv_sel),
            "Auditoría previa": ", ".join(aud_sel),
            "Evento adverso": ", ".join(ev_sel),
        },
        kpis_summary={
            "Total registros en selección": tot_reg,
            "Registros completos básicos": f"{comp_si} ({(comp_si / tot_reg * 100):.1f}%)",
            "Registros con observación": obs_aud,
            "Registros con evento adverso": ev_adv,
            "Nulos en Valoración del dolor": nulos_dolor,
            "Nulos en Fecha": nulos_fecha,
        },
        alerts_summary=f"Fecha faltante: {nulos_fecha}; Valoración del dolor faltante (nulo): {nulos_dolor}.",
        limitations="registro_completo_basico no evalúa valoración del dolor; los valores nulos en valoración del dolor son datos faltantes y no respuestas 'No'.",
        df_preview=dff,
    )


def page_control_calidad(df: pd.DataFrame):
    st.title("🛡️ Reglas de Control de Calidad y Saneamiento")
    st.caption("Bitácora de hallazgos, anomalías detectadas, deduplicación y tratamientos recomendados por fuente.")

    render_governance_warning(
        "Control_calidad",
        "Esta hoja documenta las reglas aplicadas en la versión v3 (incluyendo la eliminación de 5 filas duplicadas presentes en v2) y define los criterios de no-imputación y umbrales exploratorios vigentes.",
    )

    c1, c2 = st.columns(2)
    with c1:
        fuente_sel = st.multiselect("Fuente:", sorted(df["Fuente"].unique()), default=sorted(df["Fuente"].unique()))
    with c2:
        tipo_sel = st.multiselect(
            "Tipo de revisión:",
            sorted(df["Tipo de revisión"].unique()),
            default=sorted(df["Tipo de revisión"].unique()),
        )

    dff = df[df["Fuente"].isin(fuente_sel) & df["Tipo de revisión"].isin(tipo_sel)].copy()

    k1, k2, k3 = st.columns(3)
    k1.metric("Reglas / Hallazgos visibles", f"{len(dff)} de {len(df)}")
    k2.metric("Fuentes cubiertas", f"{dff['Fuente'].nunique()}")
    k3.metric("Categorías de revisión", f"{dff['Tipo de revisión'].nunique()}")

    fig_cc = px.bar(
        dff.groupby(["Fuente", "Tipo de revisión"], as_index=False).size(),
        x="Fuente",
        y="size",
        color="Tipo de revisión",
        title="Distribución de hallazgos filtrados por Fuente y Tipo de revisión",
        labels={"size": "Cantidad"},
    )
    fig_cc.update_layout(height=340)
    st.plotly_chart(fig_cc, use_container_width=True)

    st.dataframe(dff, use_container_width=True, hide_index=True)

    render_contextual_prompt(
        domain_name="Bitácora de Control de Calidad",
        granularity="Una fila por regla o hallazgo de gobernanza documentado",
        applied_filters={"Fuentes": ", ".join(fuente_sel), "Tipos de revisión": ", ".join(tipo_sel)},
        kpis_summary={"Hallazgos filtrados": len(dff), "Fuentes incluidas": dff["Fuente"].nunique()},
        alerts_summary="Todas las filas de esta vista corresponden a hallazgos de auditoría y gobierno de datos.",
        limitations="Los umbrales mencionados (ausencias >10d, lead time >60d, indisponibilidad >100h) son exploratorios y requieren validación institucional.",
        df_preview=dff,
    )


def page_diccionario(df: pd.DataFrame):
    st.title("📖 Diccionario del Modelo de Datos")
    st.caption("Definición estructural de granularidad, llaves primarias, temporalidad y restricciones analíticas por área.")

    render_governance_warning(
        "Diccionario_modelo",
        "Consulta esta tabla antes de diseñar cualquier modelo predictivo o tablero ejecutivo. Respetar la unidad de análisis ('Una fila representa') previene errores de doble conteo y falacias ecológicas.",
    )

    area_sel = st.multiselect("Filtrar por Área:", sorted(df["Área"].unique()), default=sorted(df["Área"].unique()))
    dff = df[df["Área"].isin(area_sel)].copy()

    st.dataframe(dff, use_container_width=True, hide_index=True)

    for _, row in dff.iterrows():
        with st.expander(f"📌 {row['Área']} — Granularidad: {row['Granularidad (una fila representa)']}", expanded=True):
            c1, c2 = st.columns(2)
            c1.markdown(f"**Archivo origen:** `{row['Archivo origen']}`")
            c1.markdown(f"**Identificador / Llave:** `{row['Identificador/llave']}`")
            c2.markdown(f"**Temporalidad:** {row['Temporalidad']}")
            c2.markdown(f"**Variables útiles:** {row['Variables útiles']}")
            st.warning(f"**Limitación crítica para el modelo:** {row['Limitación para el modelo']}")

    render_contextual_prompt(
        domain_name="Diccionario del Modelo Analítico",
        granularity="Metadatos estructurales por dominio (1 fila = 1 tabla del modelo)",
        applied_filters={"Áreas": ", ".join(area_sel)},
        kpis_summary={"Dominios documentados": len(dff)},
        alerts_summary="Metadatos de arquitectura; sin registros transaccionales.",
        limitations="Ninguna tabla contiene información de costos contables ni llaves universales cruzadas.",
        df_preview=dff,
    )


# ==============================================================================
# 4. NAVEGACIÓN PRINCIPAL (SIDEBAR)
# ==============================================================================
def main():
    st.sidebar.image(
        "https://img.icons8.com/fluency/96/hospital-3.png",
        width=56,
    )
    st.sidebar.title("IPS Horizonte")
    st.sidebar.caption("Analítica Gerencial en Salud • v3")

    st.sidebar.markdown("---")
    uploaded_file = st.sidebar.file_uploader(
        "Cargar archivo Excel (.xlsx)",
        type=["xlsx"],
        help=f"Si no subes un archivo, se cargará por defecto '{DEFAULT_EXCEL_PATH}' desde el directorio local.",
    )

    if uploaded_file is not None:
        data_source = uploaded_file
    elif Path(DEFAULT_EXCEL_PATH).exists():
        data_source = DEFAULT_EXCEL_PATH
    else:
        st.error(
            f"No se encontró el archivo '{DEFAULT_EXCEL_PATH}' en el directorio de ejecución ni se cargó uno manualmente."
        )
        st.stop()

    sheets = load_all_sheets(data_source)

    st.sidebar.markdown("### 🧭 Navegación por Dominio")
    pages = [
        "🏛️ Vista Ejecutiva (Inicio)",
        "📅 Operaciones_semanal",
        "👥 Talento_humano",
        "📦 Inventarios",
        "🩺 Equipos_biomedicos",
        "📑 Auditoria_registros",
        "🛡️ Control_calidad",
        "📖 Diccionario_modelo",
    ]
    selection = st.sidebar.radio("Selecciona una vista independiente:", pages, label_visibility="collapsed")

    st.sidebar.markdown("---")
    st.sidebar.info(
        "**Regla de Aislamiento:** Cada pestaña opera de forma independiente según su propia unidad temporal y granularidad para evitar cruces erróneos."
    )

    if selection == "🏛️ Vista Ejecutiva (Inicio)":
        page_executive_overview(sheets)
    elif selection == "📅 Operaciones_semanal":
        page_operaciones(sheets["Operaciones_semanal"])
    elif selection == "👥 Talento_humano":
        page_talento_humano(sheets["Talento_humano"])
    elif selection == "📦 Inventarios":
        page_inventarios(sheets["Inventarios"])
    elif selection == "🩺 Equipos_biomedicos":
        page_equipos(sheets["Equipos_biomedicos"])
    elif selection == "📑 Auditoria_registros":
        page_auditoria(sheets["Auditoria_registros"])
    elif selection == "🛡️ Control_calidad":
        page_control_calidad(sheets["Control_calidad"])
    elif selection == "📖 Diccionario_modelo":
        page_diccionario(sheets["Diccionario_modelo"])


if __name__ == "__main__":
    main()