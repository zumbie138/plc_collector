import io
import time

import pandas as pd
import streamlit as st

from config import Config
from database import DatabaseSQL

from datetime import datetime, date
from sqlalchemy import create_engine, text
from pymodbus.client.sync import ModbusTcpClient

c = Config()
db = DatabaseSQL()


# ---- Banco
engine = db.engine

st.set_page_config(page_title="PLC Dashboard", layout="wide")
st.title("📟 Coleta de dados PLC (Modbus) — Dashboard + Export Excel")


df = db.read_table('readings')
df_copy = df.copy()
df_copy['timestamp'] = pd.to_datetime(df_copy['timestamp'])
df_copy['data_coleta'] = pd.to_datetime(df_copy['data_coleta'], dayfirst=True)
df_copy = df_copy.sort_values(by='timestamp')
#----------------------
#sidebar
#----------------------
st.sidebar.header('Filtro por data')
selected_date = st.sidebar.date_input('Selecione uma data:')

selected_date_datetime = pd.to_datetime(selected_date)

# Filtrar dados pela data selecionada
df_filtered = df_copy[df_copy['timestamp'].dt.date == selected_date_datetime.date()].copy()

# -------------------------
# Dashboard
# -------------------------
st.divider()
st.subheader("📊 Dashboard (lendo do SQLite)")

if df.empty:
    st.warning("Sem dados no banco ainda. Rode o collector.py.")
    st.stop()



# gráficos de barras
st.subheader("Tempo total por tipo de parada")
df_chart = df_filtered.drop_duplicates(subset='tipo', keep='last')
st.bar_chart(df_chart, x='tipo', y='tempo_total_segundos', horizontal=True)

# tabela
st.subheader("📋 Tabela")
st.dataframe(df, use_container_width=True)

# export excel
st.subheader("⬇️ Exportar Excel")
export_df = df.copy()

buffer = io.BytesIO()
with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
    export_df.to_excel(writer, index=False, sheet_name="readings")

st.download_button(
    "Exportar Excel (.xlsx)",
    data=buffer.getvalue(),
    file_name="plc_readings.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
