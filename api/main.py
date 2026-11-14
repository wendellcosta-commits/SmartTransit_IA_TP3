from fastapi import FastAPI
from pydantic import BaseModel
import os

app = FastAPI(title="SmartTransit API")
DATA_FILE = "data/alertas.txt"

class Alerta(BaseModel):
    mensagem: str

@app.get("/dados-dinamicos")
def get_dados_dinamicos():
    # Retorna os dados coletados (simulado ou real)
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            dados = f.readlines()
        return {"alertas": [d.strip() for d in dados if d.strip()]}
    except FileNotFoundError:
        return {"alertas": []}

@app.post("/enviar-alerta")
def post_alerta(alerta: Alerta):
    # Consertando: Agora o POST grava o alerta no TXT real
    os.makedirs("data", exist_ok=True)
    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(f"Alerta Registrado: {alerta.mensagem}\n")
    return {"status": "Alerta salvo com sucesso!", "alerta": alerta.mensagem}
