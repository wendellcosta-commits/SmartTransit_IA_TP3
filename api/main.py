from datetime import datetime
import json
import os
import re
from typing import Dict, List, Optional

import requests
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

app = FastAPI(
    title="SmartTransit IA — API de Mobilidade, ESG e LLMs",
    description=(
        "Backend com classificação de severidade operacional via LLM local "
        "(qwen2.5:7b / Ollama em JSON estrito few-shot) e memória conversacional "
        "voltada a ESG, ODS 11 e ODS 13."
    ),
    version="3.0.0",
)

DATA_FILE = "data/alertas.txt"
CACHE_FILE = "data/cache_classificacao.json"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

CLASSES_VALIDAS = (
    "Crítico / Urgente",
    "Atenção / Moderado",
    "Fluido / Positivo",
)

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

# Prompt few-shot estruturado para classificação determinística de severidade operacional
SYSTEM_PROMPT_CLASSIFICADOR = """PAPEL:
Você é um classificador técnico de severidade operacional para mobilidade urbana, trânsito e alertas climáticos do sistema SmartTransit IA.

TAREFA:
Classifique a mensagem recebida em EXATAMENTE UMA das três categorias oficiais:
1. "Crítico / Urgente": eventos graves ou de alto risco que paralisam ou ameaçam vias e pessoas — alagamentos, enxurradas, trânsito totalmente parado, bloqueio de corredores, acidentes graves, tempestades severas, avisos meteorológicos de "Perigo" ou "Grande Perigo".
2. "Atenção / Moderado": eventos que reduzem a fluidez ou exigem cautela operacional sem paralisação total — obras ou manutenção reduzindo a velocidade de ônibus/veículos, falha parcial de semáforo, lentidão moderada, pista molhada, desvios, avisos meteorológicos de "Perigo Potencial".
3. "Fluido / Positivo": operação normal, excelente fluidez, vias livres, tempo médio abaixo do previsto ou infraestrutura funcionando normalmente sem congestionamentos.

EXEMPLOS (FEW-SHOT):
- Entrada: "Chuva forte e alagamento na Via Dutra, trânsito totalmente parado."
  Saída: {"classificacao": "Crítico / Urgente", "score_confianca": 0.97, "justificativa": "Alagamento com bloqueio total da via e alto risco operacional."}
- Entrada: "Obra de manutenção na faixa exclusiva do bairro periférico reduzindo velocidade dos ônibus."
  Saída: {"classificacao": "Atenção / Moderado", "score_confianca": 0.93, "justificativa": "Obra em corredor de ônibus reduz a velocidade média da frota."}
- Entrada: "[Perigo Potencial] Chuvas Intensas. Risco de corte de energia elétrica e alagamentos pontuais."
  Saída: {"classificacao": "Atenção / Moderado", "score_confianca": 0.90, "justificativa": "Aviso meteorológico de perigo potencial exige monitoramento preventivo."}
- Entrada: "Corredor expresso de ônibus operando com excelente fluidez e tempo médio abaixo do previsto."
  Saída: {"classificacao": "Fluido / Positivo", "score_confianca": 0.96, "justificativa": "Operação fluida e eficiente sem gargalos registrados."}

FORMATO:
Responda exclusivamente com um único objeto JSON válido contendo as chaves "classificacao", "score_confianca" (float entre 0.0 e 1.0) e "justificativa" (frase curta em português, máximo 18 palavras). Sem texto extra nem markdown."""

# Memória Conversacional por sessão: {session_id: [{"role": ..., "content": ...}]}
MEMORIA_CONVERSACIONAL: Dict[str, List[Dict[str, str]]] = {}
MAX_MENSAGENS_MEMORIA = 12


def _carregar_cache_disco() -> Dict[str, Dict]:
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _salvar_cache_disco(cache: Dict[str, Dict]) -> None:
    try:
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


ANALISE_CACHE: Dict[str, Dict] = _carregar_cache_disco()


# --- Pydantic Models (Request / Response) ---
class Alerta(BaseModel):
    mensagem: str = Field(
        ...,
        examples=["Obra de manutenção na faixa exclusiva reduzindo a velocidade dos ônibus."],
    )


class AnaliseResultado(BaseModel):
    classificacao: str
    score_confianca: float
    justificativa: str = ""


class ProcessarTextoResponse(BaseModel):
    texto_original: str
    tipo_analise: str
    modelo_utilizado: str
    resultado: AnaliseResultado
    status: str


class AlertaAnalisado(BaseModel):
    id: int
    texto: str
    origem: str
    coletado_em: Optional[str] = None
    classificacao: str
    score_confianca: float
    justificativa: str = ""


class AnaliseLoteResponse(BaseModel):
    total_alertas: int
    resumo_severidade: Dict[str, int]
    resumo_fontes: Dict[str, int]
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


# --- Funções Auxiliares (Validação Estrita, Classificação LLM, Limpeza e Contexto) ---
def _normalizar_categoria(valor: str) -> Optional[str]:
    if not isinstance(valor, str):
        return None
    v = valor.strip().lower()
    if "crític" in v or "critic" in v or "urgente" in v:
        return "Crítico / Urgente"
    if "atenç" in v or "atenc" in v or "moderado" in v:
        return "Atenção / Moderado"
    if "fluido" in v or "positivo" in v or "normal" in v:
        return "Fluido / Positivo"
    return None


def validar_classificacao_llm(conteudo_bruto: str) -> Dict:
    """Valida determinísticamente o JSON retornado pelo qwen2.5:7b."""
    texto = conteudo_bruto.strip()
    if texto.startswith("```"):
        texto = re.sub(r"^```(?:json)?\s*", "", texto)
        texto = re.sub(r"\s*```$", "", texto).strip()

    try:
        dados = json.loads(texto)
    except json.JSONDecodeError:
        match = re.search(r"\{.*?\}", texto, flags=re.DOTALL)
        if not match:
            raise ValueError(f"Saída do classificador não contém JSON válido: {texto[:120]}")
        dados = json.loads(match.group(0))

    if not isinstance(dados, dict):
        raise ValueError("JSON do classificador não é um objeto chave/valor.")

    categoria = _normalizar_categoria(dados.get("classificacao", ""))
    if categoria not in CLASSES_VALIDAS:
        raise ValueError(f"Categoria inválida retornada pelo LLM: {dados.get('classificacao')!r}")

    try:
        score = float(dados.get("score_confianca", 0.85))
    except (TypeError, ValueError):
        score = 0.85
    score = round(max(0.0, min(1.0, score)), 4)

    justificativa = str(dados.get("justificativa", "")).strip()
    return {
        "classificacao": categoria,
        "score_confianca": score,
        "justificativa": justificativa,
    }


def classificar_texto_local(texto: str, usar_cache: bool = True) -> Dict:
    """Classifica severidade operacional via qwen2.5:7b (Ollama) em JSON estrito + few-shot."""
    chave = texto.strip()
    if usar_cache and chave in ANALISE_CACHE:
        return ANALISE_CACHE[chave]

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT_CLASSIFICADOR},
            {"role": "user", "content": f"Classifique a severidade operacional desta mensagem:\n\"{chave}\""},
        ],
        "format": "json",
        "stream": False,
        "keep_alive": "30m",
        "options": {
            "temperature": 0.0,
            "num_ctx": 4096, "num_predict": 150,
        },
    }

    try:
        resp = requests.post(f"{OLLAMA_URL}/api/chat", json=payload, timeout=180)
        resp.raise_for_status()
        conteudo = resp.json().get("message", {}).get("content", "").strip()
        if not conteudo:
            raise ValueError("Resposta vazia do Ollama na classificação.")
        saida = validar_classificacao_llm(conteudo)
    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Ollama indisponível em {OLLAMA_URL}. "
                f"Inicie o aplicativo Ollama e verifique se o modelo '{OLLAMA_MODEL}' está instalado."
            ),
        )
    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="Tempo limite excedido ao classificar o alerta no LLM local (Ollama).",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Erro ao validar classificação estruturada do modelo {OLLAMA_MODEL}: {str(e)}",
        )

    if usar_cache:
        ANALISE_CACHE[chave] = saida
        _salvar_cache_disco(ANALISE_CACHE)
    return saida


def ler_alertas_limpos() -> List[Dict[str, Optional[str]]]:
    """Lê data/alertas.txt, preserva rastreabilidade da coleta INMET e identifica a origem."""
    if not os.path.exists(DATA_FILE):
        return []

    registros: List[Dict[str, Optional[str]]] = []
    ultimo_timestamp_inmet: Optional[str] = None

    with open(DATA_FILE, "r", encoding="utf-8") as f:
        for linha in f:
            texto = linha.strip()
            if not texto:
                continue

            if texto.startswith("---"):
                match_ts = re.search(r"Coleta:\s*(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})", texto)
                if match_ts:
                    ultimo_timestamp_inmet = match_ts.group(1)
                continue

            if "Nenhum aviso meteorológico ativo" in texto:
                continue

            coletado_em = None
            if texto.startswith("Clima:"):
                origem = "Scraping INMET"
                texto_limpo = texto.replace("Clima:", "", 1).strip()
                coletado_em = ultimo_timestamp_inmet
            elif texto.startswith("Alerta Registrado:"):
                origem = "Registro Operacional (API)"
                texto_limpo = texto.replace("Alerta Registrado:", "", 1).strip()
                match_op = re.match(r"^\[(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2})\]\s*(.*)$", texto_limpo)
                if match_op:
                    coletado_em = match_op.group(1)
                    texto_limpo = match_op.group(2).strip()
            elif texto.startswith("Alerta Inicial:"):
                origem = "Base Inicial"
                texto_limpo = texto.replace("Alerta Inicial:", "", 1).strip()
            else:
                origem = "Coleta Externa"
                texto_limpo = texto

            if texto_limpo:
                registros.append(
                    {
                        "texto": texto_limpo,
                        "origem": origem,
                        "coletado_em": coletado_em,
                    }
                )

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
    """Classifica todos os alertas limpos via qwen2.5:7b (com cache) e calcula indicadores ESG."""
    registros = ler_alertas_limpos()
    contagem = {
        "Crítico / Urgente": 0,
        "Atenção / Moderado": 0,
        "Fluido / Positivo": 0,
    }
    contagem_fontes: Dict[str, int] = {}
    detalhes: List[AlertaAnalisado] = []
    soma_confianca = 0.0

    for idx, item in enumerate(registros, start=1):
        res = classificar_texto_local(item["texto"])
        cat = res["classificacao"]
        score = res["score_confianca"]
        just = res.get("justificativa", "")
        origem = item["origem"] or "Coleta Externa"

        contagem[cat] = contagem.get(cat, 0) + 1
        contagem_fontes[origem] = contagem_fontes.get(origem, 0) + 1
        soma_confianca += score
        detalhes.append(
            AlertaAnalisado(
                id=idx,
                texto=item["texto"],
                origem=origem,
                coletado_em=item.get("coletado_em"),
                classificacao=cat,
                score_confianca=score,
                justificativa=just,
            )
        )

    total = len(detalhes)
    confianca_media = round(soma_confianca / total, 4) if total > 0 else 0.0
    if total > 0:
        risco = ((contagem["Crítico / Urgente"] * 1.0 + contagem["Atenção / Moderado"] * 0.5) / total) * 100
    else:
        risco = 0.0

    return AnaliseLoteResponse(
        total_alertas=total,
        resumo_severidade=contagem,
        resumo_fontes=contagem_fontes,
        confianca_media=confianca_media,
        indice_risco_esg=round(risco, 1),
        detalhes=detalhes,
    )


def construir_system_prompt(analise: AnaliseLoteResponse, clima: Dict) -> str:
    """Engenharia de Prompt estruturada com os dados reais coletados e classificados."""
    linhas_alertas = []
    for item in analise.detalhes[-20:]:
        bloco_ts = f" | Coleta: {item.coletado_em}" if item.coletado_em else ""
        linhas_alertas.append(
            f"- [#{item.id} | {item.classificacao} | Confiança {item.score_confianca:.0%} | "
            f"Fonte: {item.origem}{bloco_ts}] {item.texto}"
        )
    bloco_alertas = "\n".join(linhas_alertas) if linhas_alertas else "- Nenhum alerta registrado na base."

    fontes_str = ", ".join(f"{k}: {v}" for k, v in analise.resumo_fontes.items()) or "Sem registros"

    if clima["online"]:
        bloco_clima = (
            f"Cidade monitorada: {clima['cidade']} | Condição: {clima['condicao']} | "
            f"Temperatura: {clima['temperatura_c']}°C | Chuva: {clima['precipitacao_mm']} mm | "
            f"Vento: {clima['vento_kmh']} km/h | Diagnóstico: {clima['impacto_mobilidade']}"
        )
    else:
        bloco_clima = f"Cidade monitorada: {clima['cidade']} (dados climáticos em tempo real temporariamente indisponíveis)."

    return f"""Você é o Consultor Inteligente do sistema SmartTransit IA, especialista em Ciência de Dados Aplicada, Mobilidade Urbana Sustentável, Governança Pública (ESG) e Agenda 2030 da ONU (foco em ODS 11 — Cidades e Comunidades Sustentáveis e ODS 13 — Ação contra a Mudança Global do Clima).

DADOS REAIS ATUAIS DO SISTEMA (coletados via API/Scraping e classificados pelo modelo local {OLLAMA_MODEL} em JSON estruturado):
1. Monitoramento Climático ({clima['fonte']}):
{bloco_clima}

2. Indicadores Consolidados de Alertas Urbanos:
- Total de eventos monitorados: {analise.total_alertas} ({fontes_str})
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


# --- Rotas Operacionais ---
@app.get("/dados-dinamicos")
def get_dados_dinamicos():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            dados = f.readlines()
        return {"alertas": [d.strip() for d in dados if d.strip()]}
    except FileNotFoundError:
        return {"alertas": []}


@app.get("/resumo-fontes")
def get_resumo_fontes():
    """Retorna a contagem exata de registros válidos por fonte de coleta."""
    registros = ler_alertas_limpos()
    contagem: Dict[str, int] = {}
    for item in registros:
        origem = item["origem"] or "Coleta Externa"
        contagem[origem] = contagem.get(origem, 0) + 1
    return {"total_registros": len(registros), "por_fonte": contagem}


@app.post("/enviar-alerta")
def post_alerta(alerta: Alerta):
    if not alerta.mensagem or not alerta.mensagem.strip():
        raise HTTPException(status_code=400, detail="A mensagem do alerta não pode estar vazia.")
    os.makedirs("data", exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(f"Alerta Registrado: [{ts}] {alerta.mensagem.strip()}\n")
    return {"status": "Alerta salvo com sucesso!", "alerta": alerta.mensagem.strip(), "coletado_em": ts}


@app.post("/processar_texto", response_model=ProcessarTextoResponse)
def processar_texto(alerta: Alerta):
    if not alerta.mensagem or len(alerta.mensagem.strip()) == 0:
        raise HTTPException(
            status_code=400,
            detail="Bad Request: O texto enviado para análise está vazio.",
        )

    resultado = classificar_texto_local(alerta.mensagem)
    return ProcessarTextoResponse(
        texto_original=alerta.mensagem,
        tipo_analise="Classificação de Severidade Operacional (Few-Shot JSON)",
        modelo_utilizado=OLLAMA_MODEL,
        resultado=AnaliseResultado(
            classificacao=resultado["classificacao"],
            score_confianca=resultado["score_confianca"],
            justificativa=resultado.get("justificativa", ""),
        ),
        status="Processamento concluído com sucesso",
    )


@app.delete("/cache-classificacao")
def limpar_cache_classificacao():
    ANALISE_CACHE.clear()
    if os.path.exists(CACHE_FILE):
        os.remove(CACHE_FILE)
    return {"status": "Cache de classificação limpo com sucesso."}


# --- Rotas de Clima, Análise Consolidada e Memória Conversacional ---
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

