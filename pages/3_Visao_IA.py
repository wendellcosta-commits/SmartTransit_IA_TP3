import streamlit as st
import requests

st.title("🤖 Visão de IA (LLMs Ativos)")
st.markdown("Nesta etapa (TP4), o nosso backend FastAPI integrou nativamente um modelo LLM local (HuggingFace) para classificar os alertas de trânsito e clima em tempo real!")

texto_teste = st.text_area("Teste a IA Local (Envie um relato de trânsito):", "Chuva muito forte alagando a pista central, trânsito totalmente parado.")

if st.button("Processar com LLM (Local)"):
    if texto_teste:
        try:
            with st.spinner("Iniciando inferência no modelo HuggingFace local..."):
                resp = requests.post("http://127.0.0.1:8000/processar_texto", json={"mensagem": texto_teste})
                
                if resp.status_code == 200:
                    dados = resp.json()
                    st.success("Análise Concluída (Response Model Validado)!")
                    st.json(dados)
                    
                    classificacao = dados['resultado']['classificacao']
                    if "Crítico" in classificacao:
                        st.error(f"Status Identificado: {classificacao}")
                    elif "Atenção" in classificacao:
                        st.warning(f"Status Identificado: {classificacao}")
                    else:
                        st.success(f"Status Identificado: {classificacao}")
                else:
                    st.error(f"Erro da API (HTTP {resp.status_code}): {resp.json().get('detail')}")
        except Exception as e:
            st.error("Erro de conexão. Certifique-se de que a API FastAPI está rodando localmente na porta 8000.")
