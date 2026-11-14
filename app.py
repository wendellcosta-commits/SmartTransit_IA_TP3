import streamlit as st

st.set_page_config(page_title="SmartTransit IA", layout="wide")

st.sidebar.title("SmartTransit IA")
st.sidebar.markdown("Navegação")

# Múltiplas páginas usando navegação nativa do Streamlit
paginas = {
    "Dashboard": [
        st.Page("pages/1_Dashboard.py", title="Dashboard Ambiental", icon="🌍"),
    ],
    "Gestão": [
        st.Page("pages/2_Gestao_Dados.py", title="Gestão de Dados", icon="📊"),
    ],
    "Inteligência Artificial": [
         st.Page("pages/3_Visao_IA.py", title="Visão de IA (LLMs)", icon="🤖"),
    ]
}

nav = st.navigation(paginas)
nav.run()
