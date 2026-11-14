import streamlit as st

st.title("🤖 Planejamento de IA (LLMs)")
st.markdown("""
Nesta etapa (TP3), finalizamos a infraestrutura de dados consumindo nossa própria API e raspando dados dinâmicos com Selenium. Na próxima etapa, esses dados alimentarão LLMs para:

1. **Classificação de Sentimentos em Tempo Real**: Alertas capturados serão classificados (Crítico, Atenção, Fluido) pelo LLM.
2. **Assistente Q&A (RAG)**: Usuários poderão perguntar: *"Quais vias estão impactadas pelas chuvas hoje?"* e o LLM lerá o `alertas.txt` para responder sem alucinar.
3. **Geração Automática de Relatórios**: Cruzamento dos alertas climáticos com emissão de CO2 para resumir estratégias públicas (ODS 11 e 13).
""")
