import streamlit as st

st.set_page_config(
    page_title="SmartTransit IA — Mobilidade & ESG",
    page_icon="🚦",
    layout="wide",
)

st.sidebar.title("🚦 SmartTransit IA")
st.sidebar.caption("Ciclo Completo de Ciência de Dados + LLMs (ESG • ODS 11 & 13)")

# Cidade compartilhada entre o Dashboard e o Consultor Conversacional
cidades = ["São Paulo", "Rio de Janeiro", "Brasília", "Belo Horizonte"]
if "cidade_selecionada" not in st.session_state:
    st.session_state["cidade_selecionada"] = "São Paulo"

st.sidebar.selectbox(
    "Cidade monitorada (Open-Meteo):",
    options=cidades,
    key="cidade_selecionada",
)

st.sidebar.divider()
st.sidebar.markdown(
    "**Arquitetura Unificada de IA Local:**\n"
    "- Classificação (Few-Shot JSON): `qwen2.5:7b`\n"
    "- Chat c/ Memória: `qwen2.5:7b` (Ollama)"
)

paginas = {
    "Monitoramento & Insights": [
        st.Page("pages/1_Dashboard.py", title="Dashboard ESG & Trânsito", icon="🌍"),
    ],
    "Coleta & Gestão": [
        st.Page("pages/2_Gestao_Dados.py", title="Gestão de Dados", icon="📊"),
    ],
    "Inteligência Artificial": [
        st.Page("pages/3_Visao_IA.py", title="Consultor IA & LLMs", icon="🤖"),
    ],
}

nav = st.navigation(paginas)
nav.run()
