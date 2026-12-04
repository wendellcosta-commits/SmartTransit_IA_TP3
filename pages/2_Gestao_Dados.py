import io
import os

import pandas as pd
import requests
import streamlit as st

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")


@st.cache_data(ttl=30, show_spinner=False)
def buscar_resumo_fontes(api_url: str) -> dict:
    resp = requests.get(f"{api_url}/resumo-fontes", timeout=10)
    resp.raise_for_status()
    return resp.json()


@st.cache_data(ttl=30, show_spinner=False)
def buscar_dados_dinamicos(api_url: str) -> list[str]:
    resp = requests.get(f"{api_url}/dados-dinamicos", timeout=10)
    resp.raise_for_status()
    return resp.json().get("alertas", [])


def extrair_mensagens_arquivo(uploaded_file) -> list[str]:
    nome = uploaded_file.name.lower()
    raw = uploaded_file.getvalue()

    try:
        conteudo_texto = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        conteudo_texto = raw.decode("latin-1")

    mensagens: list[str] = []
    if nome.endswith(".csv"):
        df_up = pd.read_csv(io.StringIO(conteudo_texto))
        if df_up.empty:
            return []
        col_alvo = None
        for candidata in ["mensagem", "texto", "alerta", "descricao", "descrição", "evento"]:
            for col in df_up.columns:
                if col.strip().lower() == candidata:
                    col_alvo = col
                    break
            if col_alvo:
                break
        if col_alvo is None:
            col_alvo = df_up.columns[0]
        mensagens = [str(v).strip() for v in df_up[col_alvo].dropna().tolist() if str(v).strip()]
    else:
        mensagens = [linha.strip() for linha in conteudo_texto.splitlines() if linha.strip()]

    # Deduplicação preservando a ordem
    unicas: list[str] = []
    vistas: set[str] = set()
    for m in mensagens:
        chave = m.lower()
        if len(m) >= 5 and chave not in vistas:
            vistas.add(chave)
            unicas.append(m)
    return unicas


st.title("📊 Gestão e Coleta de Dados (Pipeline)")
st.markdown(
    "Registre novas ocorrências operacionais de trânsito ou clima via `POST /enviar-alerta` "
    "(individualmente ou por **upload em lote**) e exporte a base versionada. "
    "Os dados gravados passam automaticamente pela **limpeza**, **classificação estruturada via `qwen2.5:7b`** "
    "e entram no contexto do **Consultor Conversacional ESG**."
)

col_form, col_info = st.columns([3, 2])

with col_form:
    st.subheader("1. Cadastro Individual de Alerta")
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
                    st.cache_data.clear()
                    st.success("Alerta gravado com timestamp! Cache atualizado para o Dashboard e para a IA.")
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
        "3. **API Operacional (`/enviar-alerta`):** cadastro unitário ou importação em lote (`.csv`/`.txt`)."
    )

st.divider()

# --- 2. Upload em Lote e Download de Modelo ---
st.subheader("2. Importação em Lote (Upload `.csv` ou `.txt`) e Modelo")
u1, u2 = st.columns([3, 1.5])

with u1:
    arquivo = st.file_uploader(
        "Envie um arquivo `.csv` (coluna `mensagem` ou `texto`) ou `.txt` (um alerta por linha):",
        type=["csv", "txt"],
        key="uploader_alertas_lote",
    )

with u2:
    st.write("")
    st.write("")
    modelo_csv = (
        "mensagem\n"
        "Corredor de ônibus na Av. Rebouças operando com lentidão moderada por manutenção.\n"
        "Operação normalizada no Terminal Pinheiros com boa fluidez dos articulados.\n"
    ).encode("utf-8-sig")
    st.download_button(
        label="📄 Baixar Modelo (.csv)",
        data=modelo_csv,
        file_name="modelo_alertas_smarttransit.csv",
        mime="text/csv",
        use_container_width=True,
    )

if arquivo is not None:
    try:
        mensagens_lote = extrair_mensagens_arquivo(arquivo)
        if not mensagens_lote:
            st.warning("Nenhuma mensagem válida encontrada no arquivo enviado.")
        else:
            st.caption(f"Pré-visualização: **{len(mensagens_lote)}** alerta(s) válido(s) prontos para ingestão.")
            st.dataframe(pd.DataFrame({"Alerta a Registrar": mensagens_lote}), use_container_width=True, hide_index=True)

            if st.button(f"🚀 Enviar {len(mensagens_lote)} Alerta(s) em Lote para a API", type="primary"):
                sucessos = 0
                falhas = 0
                progresso = st.progress(0)
                for idx, msg in enumerate(mensagens_lote, start=1):
                    try:
                        r = requests.post(f"{API_URL}/enviar-alerta", json={"mensagem": msg}, timeout=10)
                        if r.status_code == 200:
                            sucessos += 1
                        else:
                            falhas += 1
                    except Exception:
                        falhas += 1
                    progresso.progress(idx / len(mensagens_lote))

                st.cache_data.clear()
                if sucessos:
                    st.success(f"Importação concluída: {sucessos} alerta(s) registrados na API (falhas: {falhas}).")
                else:
                    st.error("Não foi possível registrar os alertas. Verifique se a API FastAPI está ativa.")
    except Exception as e:
        st.error(f"Erro ao ler o arquivo enviado: {e}")

st.divider()

# --- 3. Volumetria por Fonte e Exportação da Base Bruta ---
try:
    resumo_f = buscar_resumo_fontes(API_URL)
    por_fonte = resumo_f.get("por_fonte", {})
    if por_fonte:
        st.subheader(f"3. Volumetria por Fonte ({resumo_f.get('total_registros', 0)} registros válidos)")
        cols = st.columns(len(por_fonte))
        for col, (nome_fonte, qtd) in zip(cols, por_fonte.items()):
            col.metric(nome_fonte, qtd)
except Exception:
    pass

st.subheader("4. Registros Brutos na Base (`GET /dados-dinamicos`) e Exportação")

try:
    alertas = buscar_dados_dinamicos(API_URL)
    if alertas:
        txt_bytes = "\n".join(alertas).encode("utf-8")
        csv_bruto = pd.DataFrame({"id": range(1, len(alertas) + 1), "registro_bruto": alertas}).to_csv(index=False).encode("utf-8-sig")

        b1, b2, _ = st.columns([1.2, 1.2, 2.6])
        with b1:
            st.download_button(
                label="⬇️ Exportar Base Bruta (.txt)",
                data=txt_bytes,
                file_name="smarttransit_base_bruta.txt",
                mime="text/plain",
                use_container_width=True,
            )
        with b2:
            st.download_button(
                label="⬇️ Exportar Base Bruta (.csv)",
                data=csv_bruto,
                file_name="smarttransit_base_bruta.csv",
                mime="text/csv",
                use_container_width=True,
            )

        for idx, item in enumerate(alertas, start=1):
            st.write(f"**{idx}.** {item}")
    else:
        st.write("Base vazia no momento.")
except Exception as e:
    st.error(f"API inacessível em {API_URL}: {e}")
