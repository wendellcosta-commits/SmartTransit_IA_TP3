"""
Script de validação do classificador de severidade operacional (qwen2.5:7b via Ollama).
Avalia 18 alertas rotulados manualmente (6 por classe), incluindo o caso da obra
em corredor de ônibus e avisos meteorológicos do INMET, gerando acurácia, matriz
de confusão e relatório em data/avaliacao_classificador.json.
"""

from datetime import datetime
import json
import os
import pandas as pd

from api.main import CLASSES_VALIDAS, OLLAMA_MODEL, classificar_texto_local, ler_alertas_limpos

GABARITO_ROTULADO = [
    # --- Crítico / Urgente (6 exemplos) ---
    {
        "id": "C1",
        "esperado": "Crítico / Urgente",
        "texto": "Chuva forte e alagamento na Via Dutra, trânsito totalmente parado.",
    },
    {
        "id": "C2",
        "esperado": "Crítico / Urgente",
        "texto": "[Grande Perigo] Acumulado de chuva superior a 100 mm/dia com alto risco de deslizamentos e alagamentos.",
    },
    {
        "id": "C3",
        "esperado": "Crítico / Urgente",
        "texto": "Queda de árvore bloqueando completamente as três faixas da Avenida Radial Leste.",
    },
    {
        "id": "C4",
        "esperado": "Crítico / Urgente",
        "texto": "Acidente grave envolvendo dois ônibus interrompe circulação no corredor expresso.",
    },
    {
        "id": "C5",
        "esperado": "Crítico / Urgente",
        "texto": "[Perigo] Tempestade com ventos de até 100 km/h e queda de granizo na região metropolitana.",
    },
    {
        "id": "C6",
        "esperado": "Crítico / Urgente",
        "texto": "Transbordamento de córrego fecha acesso ao terminal rodoviário e suspende linhas municipais.",
    },
    # --- Atenção / Moderado (6 exemplos — inclui o caso exato apontado no feedback) ---
    {
        "id": "M1",
        "esperado": "Atenção / Moderado",
        "texto": "Obra de manutenção na faixa exclusiva do bairro periférico reduzindo velocidade dos ônibus.",
    },
    {
        "id": "M2",
        "esperado": "Atenção / Moderado",
        "texto": "Semáforo com falha no corredor de ônibus da Avenida Paulista causando lentidão moderada.",
    },
    {
        "id": "M3",
        "esperado": "Atenção / Moderado",
        "texto": "[Perigo Potencial] Chuvas Intensas entre 20 e 30 mm/h com baixo risco de alagamentos pontuais.",
    },
    {
        "id": "M4",
        "esperado": "Atenção / Moderado",
        "texto": "Recapeamento asfáltico interdita uma faixa na Avenida Brasil e gera retenção parcial.",
    },
    {
        "id": "M5",
        "esperado": "Atenção / Moderado",
        "texto": "Garoa contínua deixa pista escorregadia e reduz a velocidade média dos coletivos no centro.",
    },
    {
        "id": "M6",
        "esperado": "Atenção / Moderado",
        "texto": "Desvio temporário de itinerário em duas linhas de ônibus por manutenção na rede elétrica.",
    },
    # --- Fluido / Positivo (6 exemplos) ---
    {
        "id": "F1",
        "esperado": "Fluido / Positivo",
        "texto": "Corredor expresso de ônibus operando com excelente fluidez e tempo médio abaixo do previsto.",
    },
    {
        "id": "F2",
        "esperado": "Fluido / Positivo",
        "texto": "Integração entre terminal urbano e ciclovia funcionando normalmente, sem congestionamentos.",
    },
    {
        "id": "F3",
        "esperado": "Fluido / Positivo",
        "texto": "Trânsito livre nas principais vias arteriais com céu limpo e operação regular da frota.",
    },
    {
        "id": "F4",
        "esperado": "Fluido / Positivo",
        "texto": "Intervalo entre ônibus dentro da meta em todos os terminais da zona sul.",
    },
    {
        "id": "F5",
        "esperado": "Fluido / Positivo",
        "texto": "Liberação total da pista após conclusão da manutenção; circulação normalizada.",
    },
    {
        "id": "F6",
        "esperado": "Fluido / Positivo",
        "texto": "Semáforos sincronizados operando normalmente e boa fluidez nos corredores exclusivos.",
    },
]


def avaliar() -> None:
    print(f"Iniciando validação do classificador ({OLLAMA_MODEL}) em {len(GABARITO_ROTULADO)} exemplos rotulados...\n")
    resultados = []
    acertos = 0

    for item in GABARITO_ROTULADO:
        pred = classificar_texto_local(item["texto"], usar_cache=False)
        ok = pred["classificacao"] == item["esperado"]
        if ok:
            acertos += 1
        resultados.append(
            {
                "id": item["id"],
                "esperado": item["esperado"],
                "previsto": pred["classificacao"],
                "confianca": pred["score_confianca"],
                "acertou": ok,
                "justificativa": pred.get("justificativa", ""),
                "texto": item["texto"],
            }
        )
        marca = "OK" if ok else "ERRO"
        print(f"[{marca:4s}] {item['id']} | Esperado: {item['esperado']:18s} | Previsto: {pred['classificacao']:18s} ({pred['score_confianca']:.0%})")

    total = len(GABARITO_ROTULADO)
    acuracia = (acertos / total) * 100.0
    df = pd.DataFrame(resultados)

    matriz = pd.crosstab(
        pd.Categorical(df["esperado"], categories=list(CLASSES_VALIDAS)),
        pd.Categorical(df["previsto"], categories=list(CLASSES_VALIDAS)),
        rownames=["Real"],
        colnames=["Previsto"],
        dropna=False,
    )

    print("\n" + "=" * 72)
    print(f"ACURÁCIA GERAL ({OLLAMA_MODEL}): {acertos}/{total} ({acuracia:.1f}%)")
    print("=" * 72)
    print("\nMatriz de Confusão:")
    print(matriz)

    # Também exibe o inventário real de data/alertas.txt por fonte para atualizar o Data_Summary_Report.md
    registros_base = ler_alertas_limpos()
    fontes = {}
    for r in registros_base:
        o = r["origem"] or "Coleta Externa"
        fontes[o] = fontes.get(o, 0) + 1

    print("\nInventário atual de data/alertas.txt:")
    print(f"- Total de registros válidos: {len(registros_base)}")
    for fonte, qtd in fontes.items():
        print(f"  - {fonte}: {qtd}")

    relatorio = {
        "data_avaliacao": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "modelo": OLLAMA_MODEL,
        "total_exemplos": total,
        "acertos": acertos,
        "acuracia_pct": round(acuracia, 2),
        "inventario_alertas_por_fonte": fontes,
        "total_alertas_base": len(registros_base),
        "detalhes": resultados,
    }
    os.makedirs("data", exist_ok=True)
    with open("data/avaliacao_classificador.json", "w", encoding="utf-8") as f:
        json.dump(relatorio, f, ensure_ascii=False, indent=2)
    print("\nRelatório salvo em data/avaliacao_classificador.json")


if __name__ == "__main__":
    avaliar()
