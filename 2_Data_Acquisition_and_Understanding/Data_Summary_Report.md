# Data Summary Report — SmartTransit IA

**Projeto:** SmartTransit IA — Plataforma Inteligente de Mobilidade Urbana e ESG  
**Etapa TDSP:** Data Acquisition and Understanding (Versão Final Consolidada)  
**Autor:** Wendell Barbosa Costa

---

## 1. Visão Geral do Ciclo de Dados
O **SmartTransit IA** implementa o ciclo completo de Ciência de Dados, integrando múltiplas fontes heterogêneas (API meteorológica em tempo real, coleta automatizada de avisos oficiais do INMET e registros operacionais), executando etapas automatizadas de limpeza, rastreabilidade de origem e classificação estruturada de severidade operacional via LLM local (`qwen2.5:7b`), disponibilizando os resultados em gráficos interativos e como contexto fundamentado (*grounding*) para o consultor conversacional.

    [Fontes de Dados]               [Processamento / IA Local]                     [Consumo & Decisão ESG]
    Open-Meteo API (JSON)    --+                                              +--> Dashboard Streamlit (KPIs e Gráficos)
    Coleta INMET (scraper)   --+--> Limpeza + Classificação Few-Shot JSON   --+
    API Operacional (POST)   --+    (qwen2.5:7b + Validação + Risco ESG)      +--> Consultor LLM c/ Memória (qwen2.5:7b)

---

## 2. Inventário das Fontes de Dados Integradas

| Fonte de Dados | Mecanismo de Coleta | Formato / Destino | Variáveis Principais | Papel na Solução (ESG / ODS) |
| :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo API** (`api.open-meteo.com`) | Consulta REST em tempo real (`GET /clima-atual`) | JSON em tempo real (sem chave de API) | `temperature_2m`, `relative_humidity_2m`, `precipitation`, `wind_speed_10m`, `weather_code` | Avaliar risco climático imediato para a frota e estimar impacto na fluidez e emissões de CO₂ (**ODS 13**). |
| **Portal / Avisos INMET** (`portal.inmet.gov.br` e `apiprevmet3.inmet.gov.br`) | `scraper.py` (Selenium headless + BeautifulSoup com fallback na API/RSS oficial do INMET) | Texto rastreável em `data/alertas.txt` sob cabeçalho datado (`--- ATUALIZAÇÃO CLIMÁTICA (INMET) ---`, prefixo `Clima:`) | Avisos meteorológicos ativos (severidade, fenômeno, estados, risco e vigência) | Capturar alertas oficiais de eventos climáticos extremos que afetam vias urbanas (**ODS 11 e 13**). |
| **Registros Operacionais** (`POST /enviar-alerta`) | Ingestão via API FastAPI e formulário Streamlit | Texto em `data/alertas.txt` (prefixo `Alerta Registrado:` + timestamp) | Relatos de falhas semafóricas, obras, alagamentos e operação de corredores | Consolidar ocorrências locais de mobilidade reportadas pela gestão operacional (**ODS 11**). |
| **Base Inicial de Referência** | Carga inicial controlada | Texto em `data/alertas.txt` (prefixo `Alerta Inicial:`) | Ocorrência de referência de trânsito/clima | Permitir validação reproduzível dos fluxos do sistema. |

---

## 3. Volumetria de Registros por Fonte (`data/alertas.txt`)

Levantamento gerado diretamente sobre a base versionada após a coleta rastreável do INMET executada em **04/12/2026 às 14:53:30** (`python scraper.py`):

| Fonte de Dados | Prefixo / Rastreabilidade em `data/alertas.txt` | Quantidade de Registros | Participação (%) |
| :--- | :--- | :---: | :---: |
| **Scraping INMET** | Cabeçalho `--- ATUALIZAÇÃO CLIMÁTICA (INMET) \| Coleta: 2026-12-04 14:53:30 ---` + prefixo `Clima:` (6 avisos oficiais coletados na execução rastreável + 1 aviso climático anterior) | **7** | **58,3%** |
| **Registro Operacional (API)** | Prefixo `Alerta Registrado:` | **4** | **33,3%** |
| **Base Inicial** | Prefixo `Alerta Inicial:` | **1** | **8,3%** |
| **Open-Meteo API** | Consulta dinâmica em tempo real (`GET /clima-atual`, 4 capitais brasileiras) | Tempo real (não persistido em texto) | — |
| **Total na base versionada (`data/alertas.txt`)** | — | **12** | **100,0%** |

---

## 4. Limpeza, Preparação e Classificação Estruturada (`api/main.py`)
1. **Remoção de Ruído e Rastreabilidade (`ler_alertas_limpos`):**
   - Extrai a data/hora registrada no cabeçalho `--- ATUALIZAÇÃO CLIMÁTICA (INMET) | Coleta: YYYY-MM-DD HH:MM:SS ---` e associa o metadado `coletado_em` a cada aviso `Clima:` coletado pelo `scraper.py`.
   - Ignora linhas vazias, separadores e mensagens informativas sem ocorrência real, separando o metadado `origem` antes de enviar o texto limpo ao classificador.
2. **Evolução do Classificador (Substituição do `nlptown` pelo `qwen2.5:7b` Few-Shot JSON):**
   - Na versão anterior, o modelo genérico de sentimento `nlptown/bert-base-multilingual-uncased-sentiment` (treinado em avaliações de produtos) classificou incorretamente o alerta *"Obra de manutenção na faixa exclusiva do bairro periférico reduzindo velocidade dos ônibus"* como `Fluido / Positivo`, distorcendo o Índice de Risco ESG e o contexto do chat.
   - O classificador foi substituído por inferência estruturada no próprio **`qwen2.5:7b` (Ollama)** rodando 100% em GPU local, usando prompt *few-shot* de domínio de mobilidade urbana, `temperature=0.0`, `num_predict=150`, saída JSON obrigatória (`format="json"`), validação determinística em Python (`validar_classificacao_llm`) e cache persistente (`data/cache_classificacao.json`).
3. **Engenharia de Métrica Composta (Índice de Risco ESG):**
   - Calculado em `GET /analise-alertas` de 0 a 100 com peso `1.0` para eventos `Crítico / Urgente` e `0.5` para `Atenção / Moderado`:
     `Índice de Risco ESG = ((Críticos * 1.0 + Moderados * 0.5) / Total) * 100`

---

## 5. Validação Objetiva do Classificador em Gabarito Rotulado (`avaliar_classificador.py`)
Para comprovar o ganho de qualidade sobre o classificador anterior, foi executado um benchmark balanceado com **18 alertas rotulados manualmente** (6 `Crítico / Urgente`, 6 `Atenção / Moderado` — incluindo o alerta de obra na faixa exclusiva de ônibus — e 6 `Fluido / Positivo`):

* **Modelo avaliado:** `qwen2.5:7b` via Ollama (100% GPU local, `temperature=0.0`, JSON *few-shot*)
* **Acurácia obtida:** **18/18 acertos (100,0%)**
* **Confiança média reportada no gabarito:** **92,4%**
* **Caso crítico corrigido (M1 — obra reduzindo velocidade dos ônibus):** reclassificado corretamente para **`Atenção / Moderado`** (93% de confiança)
* **Evidência auditável:** resultados completos versionados em `data/avaliacao_classificador.json`

### Matriz de Confusão (18 exemplos rotulados)

| Real \ Previsto | Crítico / Urgente | Atenção / Moderado | Fluido / Positivo |
| :--- | :---: | :---: | :---: |
| **Crítico / Urgente** | **6** | 0 | 0 |
| **Atenção / Moderado** | 0 | **6** | 0 |
| **Fluido / Positivo** | 0 | 0 | **6** |

---

## 6. Dicionário de Dados Processados (`GET /analise-alertas` e `GET /clima-atual`)

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | `int` | Identificador sequencial do evento limpo na carga atual. |
| `origem` | `string` | Fonte de coleta (`Scraping INMET`, `Registro Operacional (API)`, `Base Inicial`). |
| `coletado_em` | `string / null` | Data e hora da coleta extraída do cabeçalho do `scraper.py` ou do registro operacional. |
| `texto` | `string` | Descrição sanitizada do evento urbano ou climático. |
| `classificacao` | `string` | Severidade inferida pelo `qwen2.5:7b` (`Crítico / Urgente`, `Atenção / Moderado`, `Fluido / Positivo`). |
| `score_confianca` | `float` | Confiança retornada no JSON validado (`0.0` a `1.0`). |
| `justificativa` | `string` | Explicação curta gerada pelo modelo para auditar a classificação no dashboard. |
| `indice_risco_esg` | `float` | Indicador consolidado de pressão operacional/ambiental (`0.0` a `100.0`). |
| `resumo_fontes` | `dict` | Contagem exata de registros por origem na carga atual. |

---

## 7. Limitações Conhecidas e Próximos Passos
- **Persistência em Arquivo Texto:** o arquivo `data/alertas.txt` (agora com cabeçalhos datados e deduplicação) atende ao MVP acadêmico; em escala municipal, recomenda-se migração para banco relacional (PostgreSQL) com agendamento contínuo via cron/Airflow.
- **Avaliação Contínua:** ampliar o gabarito rotulado de 18 para 100+ ocorrências reais ao longo de semanas de coleta para acompanhar deriva de conceito (*concept drift*) em diferentes estações do ano.