from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from transformers import pipeline
import os

app = FastAPI(title="SmartTransit API com IA")
DATA_FILE = "data/alertas.txt"

# 1. CARREGAMENTO DO MODELO LLM LOCAL (HuggingFace)
# Modelo escolhido: nlptown/bert-base-multilingual-uncased-sentiment
# Leve, multilíngue, roda perfeitamente em CPU local.
try:
    classifier = pipeline("sentiment-analysis", model="nlptown/bert-base-multilingual-uncased-sentiment")
    MODELO_CARREGADO = True
except Exception as e:
    classifier = None
    MODELO_CARREGADO = False
    print(f"Erro ao carregar o modelo LLM: {e}")

# --- Pydantic Models (Response Models e Request Models) ---
class Alerta(BaseModel):
    mensagem: str = Field(..., example="Chuva forte e alagamento na via Dutra, trânsito parado.")

class AnaliseResultado(BaseModel):
    classificacao: str
    score_confianca: float

class ProcessarTextoResponse(BaseModel):
    texto_original: str
    tipo_analise: str
    resultado: AnaliseResultado
    status: str

# --- Rotas Anteriores ---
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
    os.makedirs("data", exist_ok=True)
    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(f"Alerta Registrado: {alerta.mensagem}\n")
    return {"status": "Alerta salvo com sucesso!", "alerta": alerta.mensagem}

# --- NOVA ROTA TP4: Processamento com IA ---
@app.post("/processar_texto", response_model=ProcessarTextoResponse)
def processar_texto(alerta: Alerta):
    # Tratamento de Erro 1: Modelo não carregou
    if not MODELO_CARREGADO or classifier is None:
        raise HTTPException(
            status_code=503, 
            detail="Serviço Indisponível: O modelo LLM local não pôde ser carregado na memória."
        )
    
    # Tratamento de Erro 2: Entrada inválida
    if not alerta.mensagem or len(alerta.mensagem.strip()) == 0:
        raise HTTPException(
            status_code=400, 
            detail="Bad Request: O texto enviado para análise está vazio."
        )

    try:
        # Execução Local do HuggingFace
        resultado_ia = classifier(alerta.mensagem)[0]
        
        # Lógica de Negócio: Transformar 1-5 stars em Status de Trânsito
        label = resultado_ia['label']
        if "1 star" in label or "2 stars" in label:
            status = "Crítico / Urgente"
        elif "3 stars" in label:
            status = "Atenção / Moderado"
        else:
            status = "Fluido / Positivo"

        # Retorno utilizando Response Model estruturado
        return ProcessarTextoResponse(
            texto_original=alerta.mensagem,
            tipo_analise="Classificação de Sentimentos (SmartTransit)",
            resultado=AnaliseResultado(
                classificacao=status,
                score_confianca=float(resultado_ia['score'])
            ),
            status="Processamento concluído com sucesso"
        )
        
    except Exception as e:
        # Tratamento de Erro 3: Erro interno de inferência
        raise HTTPException(
            status_code=500, 
            detail=f"Erro interno durante a inferência do modelo LLM: {str(e)}"
        )
