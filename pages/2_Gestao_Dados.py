import os
import requests
import streamlit as st

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")

st.title("📊 Gestão e Coleta de Dados (Pipeline)")
st.markdown(
    "Registre novas ocorrências operacionais de trânsito ou clima via `POST /enviar-alerta`. "
    "Os dados gravados passam automaticamente pela **limpeza**, **classificação estruturada via `qwen2.5:7b`** "
    "e entram no contexto do **Consultor Conversacional ESG**."
)

col_form, col_info = st.columns([3, 2])

with col_form:
    with st.form("form_alerta", clear_on_submit=True):
        novo_alerta = st.text_input(
            "Descreva o evento urbano ou climático:",
            placeholder="Ex: Alagamento grave na Marginal Tietê bloqueando corredores de ônibus",
        )
        enviado = st.form_submit_button("Enviar Alerta para a API", type="primary")

    if enviado:
        if novo_alerta.strip():
            try:
                resp = requests.post(
                    f"{API_URL}/enviar-alerta",
                    json={"mensagem": novo_alerta.strip()},
                    timeout=10,
                )
                if resp.status_code == 200:
                    st.success("Alerta gravado com timestamp! Ele já entra nos gráficos do Dashboard e na memória da IA.")
                else:
                    st.error(f"Erro na API (HTTP {resp.status_code}): {resp.text}")
            except Exception as e:
                st.error(f"Falha ao conectar com a API em {API_URL}.\nErro: {e}")
        else:
            st.warning("Digite uma descrição antes de enviar.")

with col_info:
    st.info(
        "**Fontes Integradas no SmartTransit IA:**\n"
        "1. **API Climática (Open-Meteo):** temperatura, chuva e vento em tempo real.\n"
        "2. **Coleta INMET (`scraper.py`):** avisos meteorológicos reais com cabeçalho datado e deduplicação.\n"
        "3. **API Operacional (`/enviar-alerta`):** relatos dinâmicos registrados pela equipe com timestamp."
    )

st.divider()

# Contagem exata por fonte
try:
    resp_fontes = requests.get(f"{API_URL}/resumo-fontes", timeout=10)
    if resp_fontes.status_code == 200:
        resumo_f = resp_fontes.json()
        por_fonte = resumo_f.get("por_fonte", {})
        if por_fonte:
            st.subheader(f"Volumetria por Fonte ({resumo_f.get('total_registros', 0)} registros válidos)")
            cols = st.columns(len(por_fonte))
            for col, (nome_fonte, qtd) in zip(cols, por_fonte.items()):
                col.metric(nome_fonte, qtd)
except Exception:
    pass

st.subheader("Registros Brutos na Base (`GET /dados-dinamicos`)")

try:
    resp_lista = requests.get(f"{API_URL}/dados-dinamicos", timeout=10)
    if resp_lista.status_code == 200:
        alertas = resp_lista.json().get("alertas", [])
        if alertas:
            for idx, item in enumerate(alertas, start=1):
                st.write(f"**{idx}.** {item}")
        else:
            st.write("Base vazia no momento.")
    else:
        st.error(f"Erro ao carregar alertas (HTTP {resp_lista.status_code}).")
except Exception as e:
    st.error(f"API inacessível em {API_URL}: {e}")
