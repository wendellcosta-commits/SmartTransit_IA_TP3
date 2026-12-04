import os
import uuid
import requests
import streamlit as st

API_URL = os.getenv("SMARTTRANSIT_API_URL", "http://127.0.0.1:8000").rstrip("/")
cidade = st.session_state.get("cidade_selecionada", "São Paulo")

if "chat_session_id" not in st.session_state:
    st.session_state["chat_session_id"] = f"smarttransit_{uuid.uuid4().hex[:8]}"
if "chat_messages" not in st.session_state:
    st.session_state["chat_messages"] = []
if "memoria_total" not in st.session_state:
    st.session_state["memoria_total"] = 0

st.title("🤖 Consultor Inteligente ESG & LLMs Locais")

aba_chat, aba_classificador = st.tabs(
    ["💬 Consultor com Memória Conversacional", "🧠 Classificador de Severidade (Few-Shot JSON)"]
)

# ==============================================================================
# ABA 1: MEMÓRIA CONVERSACIONAL (OLLAMA + PROMPT ENGINEERING + DADOS REAIS)
# ==============================================================================
with aba_chat:
    col_desc, col_reset = st.columns([4, 1])
    with col_desc:
        st.markdown(
            f"Converse com o assistente (**`qwen2.5:7b` via Ollama**) conectado aos dados reais de **{cidade}** "
            f"e às classificações estruturadas. O sistema mantém memória entre perguntas para apoiar decisões em **ESG, ODS 11 e ODS 13**."
        )
    with col_reset:
        if st.button("🧹 Limpar Memória", use_container_width=True):
            try:
                requests.delete(f"{API_URL}/chat/{st.session_state['chat_session_id']}", timeout=10)
            except Exception:
                pass
            st.session_state["chat_messages"] = []
            st.session_state["memoria_total"] = 0
            st.rerun()

    st.caption(
        f"Sessão ativa: `{st.session_state['chat_session_id']}` • "
        f"Mensagens em memória no backend: `{st.session_state['memoria_total']}`"
    )

    st.markdown("**Roteiro rápido (perguntas encadeadas para testar a memória):**")
    p1, p2, p3 = st.columns(3)
    pergunta_sugerida = None
    if p1.button("1️⃣ Quais eventos estão críticos agora?", use_container_width=True):
        pergunta_sugerida = "Quais eventos estão classificados como críticos agora nos nossos dados e qual o impacto do clima atual?"
    if p2.button("2️⃣ Ações para ODS 11 e ODS 13", use_container_width=True):
        pergunta_sugerida = "Para esses pontos críticos que você identificou, quais ações práticas ligadas à ODS 11 e ODS 13 a prefeitura deve priorizar?"
    if p3.button("3️⃣ Gerar boletim executivo", use_container_width=True):
        pergunta_sugerida = "Transforme essas recomendações em um boletim executivo curto para a Secretaria de Transportes."

    for msg in st.session_state["chat_messages"]:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    entrada_usuario = st.chat_input("Pergunte sobre alertas críticos, rotas sustentáveis, emissões de CO₂ ou ESG...")
    prompt_final = pergunta_sugerida or entrada_usuario

    if prompt_final:
        st.session_state["chat_messages"].append({"role": "user", "content": prompt_final})
        with st.chat_message("user"):
            st.markdown(prompt_final)

        with st.chat_message("assistant"):
            with st.spinner("Consultando contexto dos dados e gerando análise no LLM local..."):
                try:
                    resp = requests.post(
                        f"{API_URL}/chat",
                        json={
                            "session_id": st.session_state["chat_session_id"],
                            "cidade": cidade,
                            "mensagem": prompt_final,
                        },
                        timeout=120,
                    )
                    if resp.status_code == 200:
                        dados_chat = resp.json()
                        resposta_ia = dados_chat["resposta"]
                        st.session_state["memoria_total"] = dados_chat["total_mensagens_memoria"]
                        st.markdown(resposta_ia)
                        st.session_state["chat_messages"].append(
                            {"role": "assistant", "content": resposta_ia}
                        )
                        st.rerun()
                    else:
                        detalhe = resp.json().get("detail", resp.text)
                        st.error(f"Erro na API (HTTP {resp.status_code}): {detalhe}")
                except Exception as e:
                    st.error(
                        f"Não foi possível conectar à rota `/chat` em {API_URL}. "
                        f"Verifique se o FastAPI e o Ollama estão ativos.\nDetalhes: {e}"
                    )

# ==============================================================================
# ABA 2: CLASSIFICADOR DE SEVERIDADE OPERACIONAL (qwen2.5:7b FEW-SHOT JSON)
# ==============================================================================
with aba_classificador:
    st.markdown(
        "Teste diretamente a rota `POST /processar_texto` com classificação estruturada via **`qwen2.5:7b` (Ollama)** "
        "usando prompt *few-shot*, `temperature=0.0`, contrato JSON estrito e validação por Pydantic Response Models."
    )

    texto_teste = st.text_area(
        "Envie um relato de trânsito ou clima para classificação imediata:",
        "Obra de manutenção na faixa exclusiva do bairro periférico reduzindo velocidade dos ônibus.",
    )

    if st.button("Classificar Severidade Operacional"):
        if texto_teste.strip():
            try:
                with st.spinner("Executando inferência estruturada no LLM local (qwen2.5:7b)..."):
                    resp = requests.post(
                        f"{API_URL}/processar_texto",
                        json={"mensagem": texto_teste},
                        timeout=60,
                    )
                    if resp.status_code == 200:
                        dados = resp.json()
                        st.success("Análise Concluída (JSON + Response Model Validado)!")
                        st.json(dados)

                        classificacao = dados["resultado"]["classificacao"]
                        justificativa = dados["resultado"].get("justificativa", "")
                        if "Crítico" in classificacao:
                            st.error(f"Status Identificado: {classificacao} — {justificativa}")
                        elif "Atenção" in classificacao:
                            st.warning(f"Status Identificado: {classificacao} — {justificativa}")
                        else:
                            st.success(f"Status Identificado: {classificacao} — {justificativa}")
                    else:
                        st.error(f"Erro da API (HTTP {resp.status_code}): {resp.json().get('detail')}")
            except Exception as e:
                st.error(f"Erro de conexão com {API_URL}.\nDetalhes: {e}")
        else:
            st.warning("Digite um texto para análise.")
