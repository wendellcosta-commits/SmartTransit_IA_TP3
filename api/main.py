from datetime import datetime
import os
from typing import Dict, List

import requests
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from transformers import pipeline

app = FastAPI(
    title="SmartTransit IA — API de Mobilidade, ESG e LLMs",
    description="Backend com classificação local (HuggingFace) e memória conversacional (Ollama) voltada a ESG, ODS 11 e ODS 13.",
    version="2.0.0",
)

DATA_FILE = "data/alertas.txt"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

CIDADES_COORDENADAS = {
    "São Paulo": (-23.5505, -46.6333),
    "Rio de Janeiro": (-22.9068, -43.1729),
    "Brasília": (-15.7939, -47.8828),
    "Belo Horizonte": (-19.9167, -43.9345),
}

WMO_DESCRICAO = {
    0: "Céu limpo",
    1: "Predominantemente limpo",
    2: "Parcialmente nublado",
    3: "Nublado",
    45: "Nevoeiro",
    48: "Nevoeiro com geada",
    51: "Garoa fraca",
    53: "Garoa moderada",
    55: "Garoa intensa",
    61: "Chuva fraca",
    63: "Chuva moderada",
    65: "Chuva forte",
    80: "Pancadas de chuva fracas",
    81: "Pancadas de chuva moderadas",
    82: "Pancadas de chuva fortes",
    95: "Tempestade com trovoadas",
    96: "Tempestade com granizo leve",
    99: "Tempestade com granizo forte",
}

# Cache simples em memória para evitar reclassificar alertas idênticos a cada reload do dashboard
ANALISE_CACHE: Dict[str, Dict] = {}

# Armazenamento da Memória Conversacional por sessão: {session_id: [{"role": ..., "content": ...}]}
MEMORIA_CONVERSACIONAL: Dict[str, List[Dict[str, str]]] = {}
MAX_MENSAGENS_MEMORIA = 12  # Mantém os últimos 6 turnos (usuário + assistente)

# 1. CARREGAMENTO DO MODELO NLP LOCAL (TP4 — HuggingFace)
try:
    classifier = pipeline(
        "sentiment-analysis",
        model="nlptown/bert-base-multilingual-uncased-sentiment",
    )
    MODELO_CARREGADO = True
except Exception as e:
    classifier = None
    MODELO_CARREGADO = False
    print(f"Erro ao carregar o modelo NLP local: {e}")


# --- Pydantic Models (Request / Response) ---
class Alerta(BaseModel):
    mensagem: str = Field(
        ...,
        examples=["Chuva forte e alagamento na via Dutra, trânsito parado."],
    )


class AnaliseResultado(BaseModel):
    classificacao: str
    score_confianca: float


class ProcessarTextoResponse(BaseModel):
    texto_original: str
    tipo_analise: str
    resultado: AnaliseResultado
    status: str


class AlertaAnalisado(BaseModel):
    id: int
    texto: str
    origem: str
    classificacao: str
    score_confianca: float


class AnaliseLoteResponse(BaseModel):
    total_alertas: int
    resumo_severidade: Dict[str, int]
    confianca_media: float
    indice_risco_esg: float
    detalhes: List[AlertaAnalisado]


class ChatRequest(BaseModel):
    session_id: str = Field(default="sessao_padrao")
    mensagem: str = Field(
        ...,
        examples=["Quais eventos estão críticos agora e como eles afetam a ODS 11 e 13?"],
    )
    cidade: str = Field(default="São Paulo")


class ChatResponse(BaseModel):
    session_id: str
    modelo_utilizado: str
    resposta: str
    total_mensagens_memoria: int
    contexto_alertas_analisados: int


# --- Funções Auxiliares (Ciência de Dados: Limpeza, Classificação e Contexto) ---
def classificar_texto_local(texto: str) -> Dict:
    """Executa inferência no modelo nlptown local com cache em memória."""
    if not MODELO_CARREGADO or classifier is None:
        raise HTTPException(
            status_code=503,
            detail="Serviço Indisponível: O modelo LLM local não pôde ser carregado na memória.",
        )

    chave = texto.strip()
    if chave in ANALISE_CACHE:
        return ANALISE_CACHE[chave]

    resultado_ia = classifier(chave, truncation=True)[0]
    label = resultado_ia["label"]

    if "1 star" in label or "2 stars" in label:
        status = "Crítico / Urgente"
    elif "3 stars" in label:
        status = "Atenção / Moderado"
    else:
        status = "Fluido / Positivo"

    saida = {
        "classificacao": status,
        "score_confianca": round(float(resultado_ia["score"]), 4),
    }
    ANALISE_CACHE[chave] = saida
    return saida


def ler_alertas_limpos() -> List[Dict[str, str]]:
    """Lê data/alertas.txt, limpa cabeçalhos de scraper/ruído e identifica a origem."""
    if not os.path.exists(DATA_FILE):
        return []

    registros = []
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        for linha in f:
            texto = linha.strip()
            if not texto:
                continue
            if texto.startswith("---") or "Nenhum aviso meteorológico ativo" in texto:
                continue

            if texto.startswith("Clima:"):
                origem = "Scraping INMET"
                texto_limpo = texto.replace("Clima:", "", 1).strip()
            elif texto.startswith("Alerta Registrado:"):
                origem = "Registro Operacional (API)"
                texto_limpo = texto.replace("Alerta Registrado:", "", 1).strip()
            elif texto.startswith("Alerta Inicial:"):
                origem = "Base Inicial"
                texto_limpo = texto.replace("Alerta Inicial:", "", 1).strip()
            else:
                origem = "Coleta Externa"
                texto_limpo = texto

            if texto_limpo:
                registros.append({"texto": texto_limpo, "origem": origem})

    return registros


def obter_clima_open_meteo(cidade: str) -> Dict:
    """Consulta dados meteorológicos reais via Open-Meteo (API pública sem chave)."""
    cidade_validada = cidade if cidade in CIDADES_COORDENADAS else "São Paulo"
    lat, lon = CIDADES_COORDENADAS[cidade_validada]

    url = (
        "https://api.open-meteo.com/v1/forecast"
        f"?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m,weather_code"
        "&timezone=America/Sao_Paulo"
    )

    try:
        resp = requests.get(url, timeout=8)
        resp.raise_for_status()
        atual = resp.json().get("current", {})

        precipitacao = float(atual.get("precipitation", 0.0))
        vento = float(atual.get("wind_speed_10m", 0.0))
        codigo = int(atual.get("weather_code", 0))
        condicao = WMO_DESCRICAO.get(codigo, f"Condição WMO {codigo}")

        if precipitacao >= 5.0 or codigo in (65, 82, 95, 96, 99):
            impacto_mobilidade = "Alto risco de alagamento, lentidão e pico de emissão de CO₂"
        elif precipitacao > 0.0 or vento >= 30.0 or codigo in (51, 53, 55, 61, 63, 80, 81):
            impacto_mobilidade = "Atenção moderada: pista molhada e redução na velocidade média da frota"
        else:
            impacto_mobilidade = "Condições favoráveis para fluidez do transporte público"

        return {
            "cidade": cidade_validada,
            "fonte": "Open-Meteo API (Tempo Real)",
            "atualizado_em": atual.get("time", datetime.now().isoformat(timespec="minutes")),
            "temperatura_c": float(atual.get("temperature_2m", 0.0)),
            "umidade_pct": float(atual.get("relative_humidity_2m", 0.0)),
            "precipitacao_mm": precipitacao,
            "vento_kmh": vento,
            "condicao": condicao,
            "impacto_mobilidade": impacto_mobilidade,
            "online": True,
        }
    except Exception as e:
        return {
            "cidade": cidade_validada,
            "fonte": "Open-Meteo API (Fallback Offline)",
            "atualizado_em": datetime.now().isoformat(timespec="minutes"),
            "temperatura_c": None,
            "umidade_pct": None,
            "precipitacao_mm": None,
            "vento_kmh": None,
            "condicao": "Indisponível no momento",
            "impacto_mobilidade": f"Não foi possível consultar o clima em tempo real ({e}).",
            "online": False,
        }


def gerar_analise_lote() -> AnaliseLoteResponse:
    """Classifica todos os alertas limpos e calcula indicadores agregados."""
    registros = ler_alertas_limpos()
    contagem = {
        "Crítico / Urgente": 0,
        "Atenção / Moderado": 0,
        "Fluido / Positivo": 0,
    }
    detalhes: List[AlertaAnalisado] = []
    soma_confianca = 0.0

    for idx, item in enumerate(registros, start=1):
        res = classificar_texto_local(item["texto"])
        cat = res["classificacao"]
        score = res["score_confianca"]
        contagem[cat] = contagem.get(cat, 0) + 1
        soma_confianca += score
        detalhes.append(
            AlertaAnalisado(
                id=idx,
                texto=item["texto"],
                origem=item["origem"],
                classificacao=cat,
                score_confianca=score,
            )
        )

    total = len(detalhes)
    confianca_media = round(soma_confianca / total, 4) if total > 0 else 0.0
    # Índice de Risco ESG (0 a 100): peso 1.0 para críticos e 0.5 para moderados
    if total > 0:
        risco = ((contagem["Crítico / Urgente"] * 1.0 + contagem["Atenção / Moderado"] * 0.5) / total) * 100
    else:
        risco = 0.0

    return AnaliseLoteResponse(
        total_alertas=total,
        resumo_severidade=contagem,
        confianca_media=confianca_media,
        indice_risco_esg=round(risco, 1),
        detalhes=detalhes,
    )


def construir_system_prompt(analise: AnaliseLoteResponse, clima: Dict) -> str:
    """Engenharia de Prompt estruturada com os dados reais coletados e classificados."""
    linhas_alertas = []
    for item in analise.detalhes[-15:]:
        linhas_alertas.append(
            f"- [#{item.id} | {item.classificacao} | Confiança {item.score_confianca:.0%} | Fonte: {item.origem}] {item.texto}"
        )
    bloco_alertas = "\n".join(linhas_alertas) if linhas_alertas else "- Nenhum alerta registrado na base."

    if clima["online"]:
        bloco_clima = (
            f"Cidade monitorada: {clima['cidade']} | Condição: {clima['condicao']} | "
            f"Temperatura: {clima['temperatura_c']}°C | Chuva: {clima['precipitacao_mm']} mm | "
            f"Vento: {clima['vento_kmh']} km/h | Diagnóstico: {clima['impacto_mobilidade']}"
        )
    else:
        bloco_clima = f"Cidade monitorada: {clima['cidade']} (dados climáticos em tempo real temporariamente indisponíveis)."

    return f"""Você é o Consultor Inteligente do sistema SmartTransit IA, especialista em Ciência de Dados Aplicada, Mobilidade Urbana Sustentável, Governança Pública (ESG) e Agenda 2030 da ONU (foco em ODS 11 — Cidades e Comunidades Sustentáveis e ODS 13 — Ação contra a Mudança Global do Clima).

DADOS REAIS ATUAIS DO SISTEMA (coletados via API/Scraping e classificados pelo modelo local nlptown):
1. Monitoramento Climático ({clima['fonte']}):
{bloco_clima}

2. Indicadores Consolidados de Alertas Urbanos:
- Total de eventos monitorados: {analise.total_alertas}
- Crítico / Urgente: {analise.resumo_severidade.get('Crítico / Urgente', 0)}
- Atenção / Moderado: {analise.resumo_severidade.get('Atenção / Moderado', 0)}
- Fluido / Positivo: {analise.resumo_severidade.get('Fluido / Positivo', 0)}
- Índice de Risco Operacional/ESG: {analise.indice_risco_esg}/100

3. Lista de Eventos Classificados:
{bloco_alertas}

REGRAS DE RESPOSTA (PROMPT ENGINEERING):
- Responda sempre em português do Brasil, com clareza executiva voltada a gestores públicos de mobilidade.
- Baseie suas análises estritamente nos dados reais acima; não invente vias, eventos ou medições que não estejam listados.
- Quando propuser recomendações, conecte-as explicitamente aos pilares ESG (Ambiental, Social, Governança) e às metas da ODS 11 e ODS 13 (ex.: desvio de frota para reduzir congestionamento e emissão de CO₂, priorização de corredores de ônibus em áreas periféricas, transparência operacional).
- Mantenha continuidade com o histórico da conversa quando o usuário fizer perguntas de acompanhamento.
- Seja objetivo e bem estruturado (use tópicos curtos quando útil)."""


# --- Rotas TP3 / TP4 (Mantidas 100% compatíveis) ---
@app.get("/dados-dinamicos")
def get_dados_dinamicos():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            dados = f.readlines()
        return {"alertas": [d.strip() for d in dados if d.strip()]}
    except FileNotFoundError:
        return {"alertas": []}


@app.post("/enviar-alerta")
def post_alerta(alerta: Alerta):
    if not alerta.mensagem or not alerta.mensagem.strip():
        raise HTTPException(status_code=400, detail="A mensagem do alerta não pode estar vazia.")
    os.makedirs("data", exist_ok=True)
    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(f"Alerta Registrado: {alerta.mensagem.strip()}\n")
    return {"status": "Alerta salvo com sucesso!", "alerta": alerta.mensagem.strip()}


@app.post("/processar_texto", response_model=ProcessarTextoResponse)
def processar_texto(alerta: Alerta):
    if not MODELO_CARREGADO or classifier is None:
        raise HTTPException(
            status_code=503,
            detail="Serviço Indisponível: O modelo LLM local não pôde ser carregado na memória.",
        )

    if not alerta.mensagem or len(alerta.mensagem.strip()) == 0:
        raise HTTPException(
            status_code=400,
            detail="Bad Request: O texto enviado para análise está vazio.",
        )

    try:
        resultado = classificar_texto_local(alerta.mensagem)
        return ProcessarTextoResponse(
            texto_original=alerta.mensagem,
            tipo_analise="Classificação de Sentimentos (SmartTransit)",
            resultado=AnaliseResultado(
                classificacao=resultado["classificacao"],
                score_confianca=resultado["score_confianca"],
            ),
            status="Processamento concluído com sucesso",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erro interno durante a inferência do modelo LLM: {str(e)}",
        )


# --- Novas Rotas TP5 (Clima Real, Análise Consolidada e Memória Conversacional) ---
@app.get("/clima-atual")
def get_clima_atual(cidade: str = Query(default="São Paulo")):
    return obter_clima_open_meteo(cidade)


@app.get("/analise-alertas", response_model=AnaliseLoteResponse)
def get_analise_alertas():
    return gerar_analise_lote()


@app.post("/chat", response_model=ChatResponse)
def conversar_com_memoria(req: ChatRequest):
    if not req.mensagem or not req.mensagem.strip():
        raise HTTPException(status_code=400, detail="A pergunta enviada ao chat está vazia.")

    analise = gerar_analise_lote()
    clima = obter_clima_open_meteo(req.cidade)
    system_prompt = construir_system_prompt(analise, clima)

    historico = MEMORIA_CONVERSACIONAL.get(req.session_id, [])
    mensagens_para_ollama = (
        [{"role": "system", "content": system_prompt}]
        + historico[-MAX_MENSAGENS_MEMORIA:]
        + [{"role": "user", "content": req.mensagem.strip()}]
    )

    payload = {
        "model": OLLAMA_MODEL,
        "messages": mensagens_para_ollama,
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "temperature": 0.3,
            "num_ctx": 4096,
        },
    }

    try:
        resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=120)
        resp.raise_for_status()
        dados_llm = resp.json()
        resposta_texto = dados_llm.get("message", {}).get("content", "").strip()
        if not resposta_texto:
            raise ValueError("O modelo retornou uma resposta vazia.")
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Ollama indisponível em {OLLAMA_URL}. "
                f"Inicie o aplicativo Ollama e confirme o modelo '{OLLAMA_MODEL}'."
            ),
        )
    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="Tempo limite excedido ao aguardar resposta do LLM local (Ollama).",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao gerar resposta no Ollama ({OLLAMA_MODEL}): {str(e)}",
        )

    # Atualiza a memória da sessão somente após resposta válida
    novo_historico = historico + [
        {"role": "user", "content": req.mensagem.strip()},
        {"role": "assistant", "content": resposta_texto},
    ]
    MEMORIA_CONVERSACIONAL[req.session_id] = novo_historico[-MAX_MENSAGENS_MEMORIA:]

    return ChatResponse(
        session_id=req.session_id,
        modelo_utilizado=OLLAMA_MODEL,
        resposta=resposta_texto,
        total_mensagens_memoria=len(MEMORIA_CONVERSACIONAL[req.session_id]),
        contexto_alertas_analisados=analise.total_alertas,
    )


@app.get("/chat/historico/{session_id}")
def get_historico_chat(session_id: str):
    historico = MEMORIA_CONVERSACIONAL.get(session_id, [])
    return {
        "session_id": session_id,
        "total_mensagens": len(historico),
        "mensagens": historico,
    }


@app.delete("/chat/{session_id}")
def limpar_memoria_chat(session_id: str):
    MEMORIA_CONVERSACIONAL.pop(session_id, None)
    return {"status": "Memória conversacional limpa com sucesso.", "session_id": session_id}