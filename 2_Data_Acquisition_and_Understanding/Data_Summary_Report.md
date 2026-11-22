# Data Summary Report — SmartTransit IA

**Projeto:** SmartTransit IA — Plataforma Inteligente de Mobilidade Urbana e ESG  
**Etapa TDSP:** Data Acquisition and Understanding (Consolidado TP5)  
**Autor:** Wendell Barbosa Costa

---

## 1. Visão Geral do Ciclo de Dados
O **SmartTransit IA** implementa o ciclo completo de Ciência de Dados, integrando múltiplas fontes heterogêneas (APIs REST públicas, web scraping de páginas dinâmicas e registros operacionais), executando etapas automatizadas de limpeza e enriquecimento por Processamento de Linguagem Natural (NLP) e disponibilizando os dados processados tanto em visualizações interativas quanto como contexto estruturado para um LLM com memória conversacional.

    [Fontes de Dados]               [Processamento / IA Local]              [Consumo & Decisão ESG]
    Open-Meteo API (JSON)    --+                                       +--> Dashboard Streamlit (KPIs e Gráficos)
    Scraping INMET (HTML)    --+--> Limpeza + Classificação (nlptown) -+
    API Operacional (POST)   --+    + Índice de Risco ESG              +--> Consultor LLM c/ Memória (qwen2.5:7b)

---

## 2. Inventário das Fontes de Dados Integradas

| Fonte de Dados | Mecanismo de Coleta | Formato / Destino | Variáveis Principais | Papel na Solução (ESG / ODS) |
| :--- | :--- | :--- | :--- | :--- |
| **Open-Meteo API** (`api.open-meteo.com`) | Consulta REST em tempo real (`GET /clima-atual`) | JSON (em memória, sem chave de API) | `temperature_2m`, `relative_humidity_2m`, `precipitation`, `wind_speed_10m`, `weather_code` | Avaliar risco climático imediato para a frota e estimar impacto na fluidez e emissões de CO₂ (**ODS 13**). |
| **Portal INMET** (`portal.inmet.gov.br`) | Web Scraping via Selenium (headless) + BeautifulSoup (`scraper.py`) | Texto estruturado gravado em `data/alertas.txt` (prefixo `Clima:`) | Avisos meteorológicos ativos | Capturar alertas oficiais de eventos climáticos extremos que afetam vias urbanas (**ODS 11 e 13**). |
| **Registros Operacionais** (`POST /enviar-alerta`) | Ingestão via API FastAPI e formulário Streamlit | Texto gravado em `data/alertas.txt` (prefixo `Alerta Registrado:`) | Relatos de falhas semafóricas, obras, alagamentos e operação de corredores | Consolidar ocorrências locais de mobilidade reportadas pela gestão operacional (**ODS 11**). |
| **Base Inicial de Referência** | Carga inicial controlada | Texto em `data/alertas.txt` (prefixo `Alerta Inicial:`) | Ocorrências representativas de trânsito e clima | Garantir validação reproduzível dos gráficos e análises mesmo em dias sem avisos ativos no INMET. |

---

## 3. Limpeza, Preparação e Enriquecimento dos Dados
As etapas de preparação são executadas de forma determinística na camada de serviço da API (`api/main.py`):

1. **Remoção de Ruído e Cabeçalhos (`ler_alertas_limpos`):**
   - Elimina linhas vazias, separadores gerados pelo scraper (`--- ATUALIZAÇÃO CLIMÁTICA (INMET) ---`) e mensagens informativas sem evento real (`Nenhum aviso meteorológico ativo...`).
2. **Padronização e Rastreabilidade de Origem:**
   - Identifica e separa o metadado `origem` de cada registro (`Scraping INMET`, `Registro Operacional (API)`, `Base Inicial` ou `Coleta Externa`), removendo os prefixos textuais antes da inferência para evitar viés no modelo NLP.
3. **Enriquecimento Semântico com NLP Local (`classificar_texto_local`):**
   - Cada texto limpo é classificado pelo modelo local `nlptown/bert-base-multilingual-uncased-sentiment` (com truncamento seguro e cache em memória `ANALISE_CACHE` para baixa latência no dashboard).
   - O rótulo de 1 a 5 estrelas é mapeado em regras de negócio: `1–2 stars` -> **`Crítico / Urgente`**, `3 stars` -> **`Atenção / Moderado`**, `4–5 stars` -> **`Fluido / Positivo`**.
4. **Engenharia de Métrica Composta (Índice de Risco ESG):**
   - Na rota `GET /analise-alertas`, os alertas enriquecidos geram um indicador agregado de 0 a 100 ponderando peso `1.0` para eventos críticos e `0.5` para moderados:
     `Índice de Risco ESG = ((Críticos * 1.0 + Moderados * 0.5) / Total) * 100`
5. **Mapeamento Climático (WMO -> Diagnóstico Operacional):**
   - Os códigos meteorológicos WMO e o volume de precipitação da Open-Meteo são traduzidos em descrições em português e em um diagnóstico direto de impacto na velocidade da frota e nas emissões.

---

## 4. Dicionário de Dados Processados (`GET /analise-alertas` e `GET /clima-atual`)

| Campo | Tipo | Descrição |
| :--- | :--- | :--- |
| `id` | `int` | Identificador sequencial do evento limpo na carga atual. |
| `origem` | `string` | Fonte de coleta do registro (`Scraping INMET`, `Registro Operacional (API)`, `Base Inicial`). |
| `texto` | `string` | Descrição sanitizada do evento urbano ou climático. |
| `classificacao` | `string` | Severidade inferida pelo modelo local (`Crítico / Urgente`, `Atenção / Moderado`, `Fluido / Positivo`). |
| `score_confianca` | `float` | Probabilidade de confiança retornada pelo classificador (`0.0` a `1.0`). |
| `indice_risco_esg` | `float` | Indicador consolidado de pressão operacional/ambiental (`0.0` a `100.0`). |
| `temperatura_c` / `precipitacao_mm` / `vento_kmh` | `float` | Variáveis meteorológicas em tempo real da cidade selecionada (Open-Meteo). |

---

## 5. Integração dos Dados ao LLM com Memória Conversacional
Os dados limpos e classificados não ficam restritos às tabelas e gráficos: na rota `POST /chat`, a função `construir_system_prompt()` injeta dinamicamente no contexto do modelo local **`qwen2.5:7b` (Ollama)**:
- As condições climáticas em tempo real da cidade selecionada;
- Os KPIs consolidados (total de eventos, contagem por severidade e Índice de Risco ESG);
- A lista dos últimos eventos classificados com origem e percentual de confiança.

Esse desenho garante **aterramento em dados reais** (*grounding*), evitando invenção de ocorrências e permitindo que a memória conversacional (`MEMORIA_CONVERSACIONAL[session_id]`, com janela deslizante das últimas 12 mensagens) conduza análises progressivas — do diagnóstico de gargalos até a geração de planos de ação e boletins executivos para a Secretaria de Transportes.

---

## 6. Limitações Conhecidas e Próximos Passos
- **Persistência em Arquivo Texto:** o armazenamento atual em `data/alertas.txt` atende ao MVP acadêmico; em produção, recomenda-se migração para banco relacional/NoSQL (ex.: PostgreSQL com histórico temporal de alertas).
- **Disponibilidade do Scraper INMET:** páginas dinâmicas externas podem não exibir avisos ativos em dias de tempo estável; por isso, a combinação com a API Open-Meteo e os registros operacionais assegura continuidade analítica.
- **Sensibilidade do Classificador:** o modelo `nlptown` é um classificador de sentimento genérico adaptado para severidade operacional; em fases futuras, recomenda-se *fine-tuning* supervisionado com ocorrências rotuladas de trânsito brasileiro para elevar a confiança média.
