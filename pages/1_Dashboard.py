import json
import os
import re
from collections import Counter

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

STOPWORDS_PT = {
    "de", "da", "do", "das", "dos", "em", "no", "na", "nos", "nas", "para", "por",
    "com", "sem", "que", "uma", "um", "uns", "umas", "como", "entre", "sobre", "ate",
    "até", "mais", "menos", "muito", "pela", "pelo", "pelos", "pelas", "aos", "as",
    "os", "se", "ou", "ao", "e", "o", "a", "é", "ser", "está", "estão", "são",
    "risco", "estados", "vigencia", "vigência", "perigo", "potencial", "mm", "km",
    "dia", "hora", "horas", "h", "min", "regiao", "região", "area", "área",
}


@st.cache_data(ttl=60, show_spinner=False)
def buscar_clima_atual(api_url: str, nome_cidade: str) -> dict:
    resp = requests.get(f"{api_url}/clima-atual", params={"cidade": nome_cidade}, timeout=10)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(ttl=60, show_spinner=False)
def buscar_analise_alertas(api_url: str) -> dict:
    resp = requests.get(f"{api_url}/analise-alertas", timeout=120)
    resp.raise_for_status()
    return resp.json()


def extrair_termos_frequentes(textos: list[str], top_n: int = 12) -> pd.DataFrame:
    contador: Counter[str] = Counter()
    for texto in textos:
        palavras = re.findall(r"[a-zA-ZÀ-ÿ]{4,}", str(texto).lower())
        for palavra in palavras:
            if palavra not in STOPWORDS_PT:
                contador[palavra] += 1
    if not contador:
        return pd.DataFrame(columns=["Termo", "Frequência"])
    return pd.DataFrame(contador.most_common(top_n), columns=["Termo", "Frequência"])


col_titulo, col_btn = st.columns([5, 1])
with col_titulo:
    st.title("🌍 Dashboard Ambiental, Mobilidade e ESG")
    st.caption(
        "Ciclo completo: Coleta (Open-Meteo + Scraping INMET + API) → "
        "Limpeza & Classificação Few-Shot JSON (`qwen2.5:7b`) → Insights ESG (ODS 11 e ODS 13)"
    )
with col_btn:
    st.write("")
    if st.button("🔄 Atualizar", use_container_width=True, help="Limpa o cache do Streamlit e recarrega da API"):
        st.cache_data.clear()
        st.rerun()

# --- 1. Monitoramento Climático em Tempo Real (Open-Meteo) ---
st.subheader(f"1. Condições Climáticas em Tempo Real — {cidade}")
try:
    clima = buscar_clima_atual(API_URL, cidade)

    if clima.get("online"):
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Temperatura", f"{clima['temperatura_c']} °C")
        c2.metric("Umidade", f"{clima['umidade_pct']:.0f}%")
        c3.metric("Precipitação", f"{clima['precipitacao_mm']} mm")
        c4.metric("Vento", f"{clima['vento_kmh']} km/h")

        st.info(
            f"**Condição atual:** {clima['condicao']} • "
            f"**Impacto na mobilidade e emissões (ODS 13):** {clima['impacto_mobilidade']} "
            f"*(Fonte: {clima['fonte']} — {clima['atualizado_em']} | Cache TTL: 60s)*"
        )
    else:
        st.warning(clima.get("impacto_mobilidade", "Dados climáticos indisponíveis no momento."))
except Exception as e:
    st.error(f"Não foi possível consultar `/clima-atual` em {API_URL}.\nDetalhes: {e}")

st.divider()

# --- 2. Análise Consolidada pela IA Local (qwen2.5:7b Few-Shot JSON) ---
st.subheader("2. Diagnóstico dos Alertas Urbanos Classificados por IA (`qwen2.5:7b`)")
try:
    analise = buscar_analise_alertas(API_URL)
    detalhes = analise.get("detalhes", [])

    if detalhes:
        df_completo = pd.DataFrame(detalhes)
        df_completo["confianca_pct"] = (df_completo["score_confianca"] * 100).round(1)
        df_completo["coletado_em"] = df_completo["coletado_em"].fillna("-")

        # Filtros interativos com persistência em session_state
        fontes_disponiveis = sorted(df_completo["origem"].unique().tolist())
        severidades_ordem = ["Crítico / Urgente", "Atenção / Moderado", "Fluido / Positivo"]
        severidades_disponiveis = [s for s in severidades_ordem if s in df_completo["classificacao"].unique()]

        f1, f2 = st.columns(2)
        with f1:
            fontes_sel = st.multiselect(
                "Filtrar por Fonte de Dados:",
                options=fontes_disponiveis,
                default=fontes_disponiveis,
                key="filtro_fontes_dashboard",
            )
        with f2:
            severidades_sel = st.multiselect(
                "Filtrar por Severidade (IA):",
                options=severidades_disponiveis,
                default=severidades_disponiveis,
                key="filtro_severidades_dashboard",
            )

        df = df_completo[
            df_completo["origem"].isin(fontes_sel) & df_completo["classificacao"].isin(severidades_sel)
        ].copy()

        if df.empty:
            st.warning("Nenhum evento corresponde aos filtros selecionados. Ajuste as opções acima.")
        else:
            total = len(df)
            criticos = int((df["classificacao"] == "Crítico / Urgente").sum())
            moderados = int((df["classificacao"] == "Atenção / Moderado").sum())
            fluidos = int((df["classificacao"] == "Fluido / Positivo").sum())
            risco_esg = round(((criticos * 1.0 + moderados * 0.5) / total) * 100, 1)
            conf_media = float(df["confianca_pct"].mean())

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Eventos Monitorados", total, delta=f"de {len(df_completo)} totais" if total != len(df_completo) else None)
            k2.metric("Crítico / Urgente", criticos)
            k3.metric("Índice de Risco ESG", f"{risco_esg:.1f} / 100")
            k4.metric("Confiança Média (IA)", f"{conf_media:.1f}%")

            # Linha 1 de gráficos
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
                        .properties(height=290)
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
                        .properties(height=290)
                    )
                    st.altair_chart(chart_origem, use_container_width=True)
                else:
                    st.bar_chart(df_origem.set_index("Fonte"))

            # Linha 2 de gráficos estatísticos e lexicais avançados
            g3, g4 = st.columns(2)

            with g3:
                st.markdown("#### Termos Mais Frequentes nos Alertas (Análise Léxica)")
                df_termos = extrair_termos_frequentes(df["texto"].tolist(), top_n=10)
                if not df_termos.empty and ALTAIR_DISPONIVEL:
                    chart_termos = (
                        alt.Chart(df_termos)
                        .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, color="#1abc9c")
                        .encode(
                            x=alt.X("Frequência:Q", title="Ocorrências", axis=alt.Axis(tickMinStep=1)),
                            y=alt.Y("Termo:N", sort="-x", title="Termo Relevante"),
                            tooltip=["Termo", "Frequência"],
                        )
                        .properties(height=290)
                    )
                    st.altair_chart(chart_termos, use_container_width=True)
                elif not df_termos.empty:
                    st.bar_chart(df_termos.set_index("Termo"))
                else:
                    st.info("Sem termos suficientes para análise léxica.")

            with g4:
                st.markdown("#### Confiança da IA por Severidade e Origem")
                if ALTAIR_DISPONIVEL:
                    chart_conf = (
                        alt.Chart(df)
                        .mark_circle(size=130, opacity=0.85)
                        .encode(
                            x=alt.X(
                                "classificacao:N",
                                sort=severidades_ordem,
                                title="Severidade (IA)",
                                axis=alt.Axis(labelAngle=0, labelLimit=180),
                            ),
                            y=alt.Y(
                                "confianca_pct:Q",
                                title="Confiança do Modelo (%)",
                                scale=alt.Scale(domain=[70, 100]),
                            ),
                            color=alt.Color("origem:N", title="Fonte"),
                            tooltip=[
                                alt.Tooltip("id:Q", title="ID"),
                                alt.Tooltip("origem:N", title="Fonte"),
                                alt.Tooltip("classificacao:N", title="Severidade"),
                                alt.Tooltip("confianca_pct:Q", title="Confiança (%)"),
                                alt.Tooltip("justificativa:N", title="Justificativa"),
                            ],
                        )
                        .properties(height=290)
                        .interactive()
                    )
                    st.altair_chart(chart_conf, use_container_width=True)
                else:
                    st.dataframe(df[["classificacao", "origem", "confianca_pct"]])

            # Tabela + Exportação (Download CSV e JSON)
            st.markdown("#### Base Processada e Classificada (Pronta para o Consultor LLM)")
            df_exibicao = df[
                ["id", "origem", "coletado_em", "classificacao", "confianca_pct", "justificativa", "texto"]
            ].rename(
                columns={
                    "id": "ID",
                    "origem": "Fonte de Dados",
                    "coletado_em": "Coleta",
                    "classificacao": "Severidade (IA)",
                    "confianca_pct": "Confiança (%)",
                    "justificativa": "Justificativa (LLM)",
                    "texto": "Descrição do Evento",
                }
            )
            st.dataframe(df_exibicao, use_container_width=True, hide_index=True)

            # Botões de Download
            csv_bytes = df_exibicao.to_csv(index=False).encode("utf-8-sig")
            json_payload = {
                "cidade_monitorada": cidade,
                "total_alertas_filtrados": total,
                "indice_risco_esg": risco_esg,
                "confianca_media_pct": round(conf_media, 1),
                "alertas": df_exibicao.to_dict(orient="records"),
            }
            json_bytes = json.dumps(json_payload, ensure_ascii=False, indent=2).encode("utf-8")

            d1, d2, _ = st.columns([1.2, 1.2, 2.6])
            with d1:
                st.download_button(
                    label="⬇️ Baixar Relatório (.csv)",
                    data=csv_bytes,
                    file_name="smarttransit_alertas_classificados.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with d2:
                st.download_button(
                    label="⬇️ Baixar Relatório (.json)",
                    data=json_bytes,
                    file_name="smarttransit_alertas_classificados.json",
                    mime="application/json",
                    use_container_width=True,
                )
    else:
        st.info("Nenhum alerta registrado na base. Cadastre eventos na aba **Gestão de Dados**.")

except Exception as e:
    st.error(
        f"A API não está respondendo em {API_URL}. "
        f"Inicie com `uvicorn api.main:app --reload`\nDetalhes: {e}"
    )
