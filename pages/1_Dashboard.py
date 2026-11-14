import streamlit as st
import requests

st.title("🌍 Dashboard Ambiental e Trânsito")

st.markdown("### Alertas e Condições Climáticas Atuais")
st.info("Os dados abaixo são consumidos em tempo real da API (`/dados-dinamicos`).")

# Consertado: O Streamlit agora chama a API via requests
try:
    response = requests.get("http://127.0.0.1:8000/dados-dinamicos")
    if response.status_code == 200:
        dados = response.json().get("alertas", [])
        if dados:
            for d in dados:
                st.warning(d)
        else:
            st.write("Nenhum alerta dinâmico no momento.")
    else:
        st.error("Erro ao comunicar com a API.")
except Exception as e:
    st.error(f"A API não está rodando. Lembre-se de iniciar com `uvicorn api.main:app`\nErro: {e}")
