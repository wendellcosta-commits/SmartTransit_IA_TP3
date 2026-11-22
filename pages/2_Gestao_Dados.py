import os
import streamlit as st
import requests

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")

st.title("📊 Gestão de Dados (API)")

st.write(
    "Envie novos alertas climáticos ou de trânsito diretamente para o sistema. "
    "Isso alimentará o endpoint `/enviar-alerta`."
)

novo_alerta = st.text_input("Descreva o evento (Ex: Alagamento na Via Binário):")
if st.button("Enviar Alerta"):
    if novo_alerta:
        try:
            resp = requests.post(f"{API_URL}/enviar-alerta", json={"mensagem": novo_alerta})
            if resp.status_code == 200:
                st.success("Alerta gravado com sucesso no servidor!")
            else:
                st.error(f"Erro na API (HTTP {resp.status_code}).")
        except Exception as e:
            st.error(
                f"Falha ao conectar com a API em {API_URL}. "
                f"Verifique se o servidor Uvicorn está ligado.\nErro: {e}"
            )
    else:
        st.warning("Digite uma mensagem.")