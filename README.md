# IPS Horizonte — Tablero Gerencial y Gobierno de Datos en Salud

Aplicación analítica construida en **Streamlit** y **Plotly** para explorar los indicadores operativos, asistenciales y de calidad de datos del libro `IPS_Horizonte_M4T4_datos_v3.xlsx`.

## Arquitectura y Principios de Diseño

1. **Aislamiento de Granularidades (Sin Joins Cruzados):**
   Cada pestaña del libro Excel posee una unidad de análisis y cobertura temporal distinta (semanal, mensual por turno, mensual institucional, snapshot de equipos y registros clínicos individuales). La navegación lateral mantiene cada dominio aislado para evitar sesgos de agregación o cruces erróneos.
2. **Transparencia en Calidad de Datos:**
   - No se imputan valores nulos con ceros ni categorías asumidas (`Horas_extra`, `Existencias`, `Lead_time_dias`, `Criticidad`, `Valoración_dolor`, `Fecha`).
   - Cada vista incluye un módulo filtrable de excepciones (`alerta_*`) y advertencias explícitas sobre sus limitaciones (ej. ausencia de datos de costos o umbrales exploratorios).
3. **Generador de Prompts Contextuales:**
   Cada página incorpora un bloque desplegable que empaqueta los filtros activos, los KPIs recalculados y una muestra de los datos visibles bajo instrucciones estrictas para evitar que una IA invente cifras o infiera causalidad.

## Estructura del Repositorio

```text
.
├── app.py                              # Código principal de la aplicación Streamlit
├── requirements.txt                    # Dependencias de Python
├── README.md                           # Documentación del proyecto
└── IPS_Horizonte_M4T4_datos_v3.xlsx    # Fuente de datos (colocar en la raíz o subir desde la UI)
```

## Instalación y Ejecución Local

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/TU_USUARIO/ips-horizonte-analitica.git
   cd ips-horizonte-analitica
   ```

2. **Crear y activar un entorno virtual (recomendado):**
   ```bash
   python -m venv .venv
   # En Windows:
   .venv\Scripts\activate
   # En macOS / Linux:
   source .venv/bin/activate
   ```

3. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Ejecutar la aplicación:**
   Asegúrate de tener `IPS_Horizonte_M4T4_datos_v3.xlsx` en la raíz del proyecto (o cárgalo desde el cargador de archivos en la barra lateral) y ejecuta:
   ```bash
   streamlit run app.py
   ```