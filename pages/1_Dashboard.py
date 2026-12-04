import os
import pandas as pd
import requests
import streamlit as st

try:
    import altair as alt
    ALTAIR_DISPONIVEL = True
except ImportError:
    ALTAIR_DISPONIVEL = False

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")
cidade = st.session_state.get("cidade_selecionada", "São Paulo")

col_titulo, col_btn = st.columns([5, 1])
with col_titulo:
    st.title("🌍 Dashboard Ambiental, Mobilidade e ESG")
    st.caption(
        "Ciclo completo: Coleta (Open-Meteo + Scraping INMET + API) → "
        "Limpeza & Classificação Few-Shot JSON (`qwen2.5:7b`) → Insights ESG (ODS 11 e ODS 13)"
    )
with col_btn:
    st.write("")
    if st.button("🔄 Atualizar", use_container_width=True):
        st.rerun()

# --- 1. Monitoramento Climático em Tempo Real (Open-Meteo) ---
st.subheader(f"1. Condições Climáticas em Tempo Real — {cidade}")
try:
    resp_clima = requests.get(f"{API_URL}/clima-atual", params={"cidade": cidade}, timeout=10)
    resp_clima.raise_for_status()
    clima = resp_clima.json()

    if clima.get("online"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Temperatura", f"{clima['temperatura_c']} °C")
        c2.metric("Umidade", f"{clima['umidade_pct']:.0f}%")
        c3.metric("Precipitação", f"{clima['precipitacao_mm']} mm")
        c4.metric("Vento", f"{clima['vento_kmh']} km/h")

        st.info(
            f"**Condição atual:** {clima['condicao']} • "
            f"**Impacto na mobilidade e emissões (ODS 13):** {clima['impacto_mobilidade']} "
            f"*(Fonte: {clima['fonte']} — {clima['atualizado_em']})*"
        )
    else:
        st.warning(clima.get("impacto_mobilidade", "Dados climáticos indisponíveis no momento."))
except Exception as e:
    st.error(f"Não foi possível consultar `/clima-atual` em {API_URL}.\nDetalhes: {e}")

st.divider()

# --- 2. Análise Consolidada pela IA Local (qwen2.5:7b Few-Shot JSON) ---
st.subheader("2. Diagnóstico dos Alertas Urbanos Classificados por IA (`qwen2.5:7b`)")
try:
    resp_analise = requests.get(f"{API_URL}/analise-alertas", timeout=120)
    resp_analise.raise_for_status()
    analise = resp_analise.json()

    total = analise["total_alertas"]
    resumo = analise["resumo_severidade"]
    criticos = resumo.get("Crítico / Urgente", 0)
    moderados = resumo.get("Atenção / Moderado", 0)
    fluidos = resumo.get("Fluido / Positivo", 0)
    risco_esg = analise["indice_risco_esg"]
    conf_media = analise["confianca_media"] * 100

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Eventos Monitorados", total)
    k2.metric("Crítico / Urgente", criticos)
    k3.metric("Índice de Risco ESG", f"{risco_esg:.1f} / 100")
    k4.metric("Confiança Média (IA)", f"{conf_media:.1f}%")

    detalhes = analise.get("detalhes", [])
    if detalhes:
        df = pd.DataFrame(detalhes)
        df["confianca_pct"] = (df["score_confianca"] * 100).round(1)
        df["coletado_em"] = df["coletado_em"].fillna("-")

        g1, g2 = st.columns(2)

        with g1:
            st.markdown("#### Distribuição por Severidade Operacional")
            df_sev = pd.DataFrame(
                {
                    "Severidade": ["Crítico / Urgente", "Atenção / Moderado", "Fluido / Positivo"],
                    "Quantidade": [criticos, moderados, fluidos],
                }
            )
            if ALTAIR_DISPONIVEL:
                chart_sev = (
                    alt.Chart(df_sev)
                    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
                    .encode(
                        x=alt.X(
                            "Severidade:N",
                            sort=None,
                            title="Classificação IA",
                            axis=alt.Axis(labelAngle=0, labelLimit=180),
                        ),
                        y=alt.Y("Quantidade:Q", title="Nº de Alertas", axis=alt.Axis(tickMinStep=1)),
                        color=alt.Color(
                            "Severidade:N",
                            scale=alt.Scale(
                                domain=["Crítico / Urgente", "Atenção / Moderado", "Fluido / Positivo"],
                                range=["#e74c3c", "#f39c12", "#2ecc71"],
                            ),
                            legend=None,
                        ),
                        tooltip=["Severidade", "Quantidade"],
                    )
                    .properties(height=300)
                )
                st.altair_chart(chart_sev, use_container_width=True)
            else:
                st.bar_chart(df_sev.set_index("Severidade"))

        with g2:
            st.markdown("#### Eventos Coletados por Fonte de Dados")
            df_origem = (
                df.groupby("origem", as_index=False)
                .size()
                .rename(columns={"size": "Quantidade", "origem": "Fonte"})
            )
            if ALTAIR_DISPONIVEL:
                chart_origem = (
                    alt.Chart(df_origem)
                    .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#3498db")
                    .encode(
                        x=alt.X(
                            "Fonte:N",
                            title="Origem da Coleta",
                            axis=alt.Axis(labelAngle=0, labelLimit=180),
                        ),
                        y=alt.Y("Quantidade:Q", title="Nº de Registros", axis=alt.Axis(tickMinStep=1)),
                        tooltip=["Fonte", "Quantidade"],
                    )
                    .properties(height=300)
                )
                st.altair_chart(chart_origem, use_container_width=True)
            else:
                st.bar_chart(df_origem.set_index("Fonte"))

        st.markdown("#### Base Processada e Classificada (Pronta para o Consultor LLM)")
        st.dataframe(
            df[["id", "origem", "coletado_em", "classificacao", "confianca_pct", "justificativa", "texto"]].rename(
                columns={
                    "id": "ID",
                    "origem": "Fonte de Dados",
                    "coletado_em": "Coleta",
                    "classificacao": "Severidade (IA)",
                    "confianca_pct": "Confiança (%)",
                    "justificativa": "Justificativa (LLM)",
                    "texto": "Descrição do Evento",
                }
            ),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("Nenhum alerta registrado na base. Cadastre eventos na aba **Gestão de Dados**.")

except Exception as e:
    st.error(
        f"A API não está respondendo em {API_URL}. "
        f"Inicie com `uvicorn api.main:app --reload`\nDetalhes: {e}"
    )
