import os
import streamlit as st
import requests

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")

st.title("🌍 Dashboard Ambiental e Trânsito")

st.markdown("### Alertas e Condições Climáticas Atuais")
st.info("Os dados abaixo são consumidos em tempo real da API (`/dados-dinamicos`).")

# O Streamlit consome a API via requests usando a URL configurada
try:
    response = requests.get(f"{API_URL}/dados-dinamicos")
    if response.status_code == 200:
        dados = response.json().get("alertas", [])
        if dados:
            for d in dados:
                st.warning(d)
        else:
            st.write("Nenhum alerta dinâmico no momento.")
    else:
        st.error(f"Erro ao comunicar com a API (HTTP {response.status_code}).")
except Exception as e:
    st.error(
        f"A API não está respondendo em {API_URL}. "
        f"Lembre-se de iniciar com `uvicorn api.main:app`\nErro: {e}"
    )
