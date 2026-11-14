import streamlit as st
import requests

st.title("📊 Gestão de Dados (API)")

st.write("Envie novos alertas climáticos ou de trânsito diretamente para o sistema. Isso alimentará o endpoint `/enviar-alerta`.")

novo_alerta = st.text_input("Descreva o evento (Ex: Alagamento na Via Binário):")
if st.button("Enviar Alerta"):
    if novo_alerta:
        try:
            # Consertado: Fazendo o POST para a API
            resp = requests.post("http://127.0.0.1:8000/enviar-alerta", json={"mensagem": novo_alerta})
            if resp.status_code == 200:
                st.success("Alerta gravado com sucesso no servidor!")
            else:
                st.error("Erro na API.")
        except:
             st.error("Falha ao conectar com a API. Verifique se o servidor Uvicorn está ligado.")
    else:
        st.warning("Digite uma mensagem.")
