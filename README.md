# 🚦 SmartTransit IA — Mobilidade Urbana, ESG e LLMs Locais (PB TP5)

**Autor:** Wendell Barbosa Costa  
**Instituição:** Instituto Infnet — Graduação em Ciência de Dados e Inteligência Artificial  
**Disciplina:** Projeto de Bloco: Inteligência Artificial Aplicada  
**Metodologia:** Team Data Science Process (TDSP)

---

## 1. Problema de Negócio e Impacto ESG / ODS
Centros urbanos brasileiros enfrentam congestionamentos recorrentes, falhas operacionais em corredores de transporte coletivo e eventos climáticos extremos que elevam a emissão de CO₂ e reduzem a eficiência da frota pública.

O **SmartTransit IA** resolve essa fragmentação de dados unificando coleta climática em tempo real, web scraping meteorológico, classificação automática por NLP local e um **Consultor Conversacional com Memória (LLM local + Prompt Engineering)** voltado a gestores públicos de mobilidade:

- **Ambiental (E) & ODS 13 (Ação contra a Mudança Global do Clima):** correlação em tempo real entre clima, gargalos viários e risco de aumento nas emissões de gases de efeito estufa.
- **Social (S) & ODS 11 (Cidades e Comunidades Sustentáveis):** apoio à priorização de corredores de ônibus, manutenção preventiva e continuidade do serviço em regiões periféricas.
- **Governança (G):** rastreabilidade das fontes de dados e soberania/privacidade informacional com inferência **100% local**, sem envio de dados operacionais a APIs pagas de terceiros.

---

## 2. Arquitetura Híbrida e Ciclo Completo de Ciência de Dados

1. **Coleta de Dados:**
   - **Open-Meteo API (`GET /clima-atual`):** temperatura, umidade, precipitação, vento e código WMO em tempo real para capitais brasileiras (sem chave de API).
   - **Web Scraping INMET (`scraper.py`):** captura de avisos meteorológicos via Selenium + BeautifulSoup.
   - **API Operacional (`POST /enviar-alerta`):** ingestão dinâmica de ocorrências urbanas pelo painel.
2. **Processamento & Classificação NLP Local (TP4):**
   - Limpeza de cabeçalhos/ruídos, separação da origem do dado e classificação de severidade (`Crítico / Urgente`, `Atenção / Moderado`, `Fluido / Positivo`) com o modelo local `nlptown/bert-base-multilingual-uncased-sentiment` (HuggingFace/PyTorch) e cálculo do **Índice de Risco ESG (0–100)**.
3. **LLM com Memória Conversacional e Prompt Engineering (TP5):**
   - Modelo local **`qwen2.5:7b`** via **Ollama** integrado à rota `POST /chat`.
   - O *System Prompt* injeta dinamicamente o clima atual, os KPIs e os alertas classificados (*grounding*), mantendo o histórico por `session_id` (janela de 12 mensagens) para responder perguntas encadeadas e gerar boletins executivos.
4. **Visualização e Experiência do Usuário (Streamlit):**
   - **Dashboard ESG & Trânsito (`pages/1_Dashboard.py`):** KPIs climáticos e operacionais, gráficos interativos (Altair) e tabela classificada.
   - **Gestão de Dados (`pages/2_Gestao_Dados.py`):** cadastro de novos alertas e visualização da base dinâmica.
   - **Consultor IA & LLMs (`pages/3_Visao_IA.py`):** chat conversacional com roteiro rápido de perguntas encadeadas, botão de limpeza de memória e aba dedicada ao classificador NLP do TP4.

---

## 3. Artefatos do TDSP no Repositório

- `1_Business_Understanding/Project_Charter.md` — Problema de negócio, metas, KPIs, escopo, alinhamento ESG/ODS e evolução TP1–TP5.
- `2_Data_Acquisition_and_Understanding/Data_Summary_Report.md` — Inventário de fontes, pipeline de limpeza, dicionário de dados, métrica de Risco ESG e integração ao LLM.
- `api/main.py` — Backend FastAPI com classificação local, Open-Meteo e motor conversacional com memória.
- `app.py` e `pages/` — Aplicação multipáginas em Streamlit.
- `scraper.py` — Coletor Selenium + BeautifulSoup (portal INMET).

---

## 4. Como Executar Localmente

### Pré-requisitos
- Python 3.10+ e ambiente virtual (`.venv`)
- [Ollama](https://ollama.com/) instalado localmente com o modelo `qwen2.5:7b`

### Passo a passo

1. Baixe o modelo local no Ollama:

    ollama pull qwen2.5:7b

2. Instale as dependências Python:

    pip install -r requirements.txt

3. Inicie a API FastAPI (em um terminal):

    uvicorn api.main:app --reload --port 8001

4. Inicie o Dashboard Streamlit (em outro terminal):

    SMARTTRANSIT_API_URL="http://127.0.0.1:8001" streamlit run app.py

5. Acesse:
   - **Aplicação Streamlit:** `http://localhost:8501`
   - **Documentação Swagger da API:** `http://127.0.0.1:8001/docs`

---

## 5. Principais Endpoints da API (`api/main.py`)

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `GET` | `/clima-atual?cidade=São Paulo` | Consulta clima em tempo real na Open-Meteo e calcula impacto na mobilidade. |
| `GET` | `/analise-alertas` | Executa limpeza e classificação em lote (`nlptown`) + Índice de Risco ESG. |
| `POST` | `/chat` | Consultor conversacional com memória por sessão (`qwen2.5:7b` + Prompt Engineering). |
| `GET` | `/chat/historico/{session_id}` | Retorna o histórico armazenado na memória da sessão. |
| `DELETE` | `/chat/{session_id}` | Limpa a memória conversacional da sessão. |
| `POST` | `/processar_texto` | Classificação individual via modelo local HuggingFace com Response Model (TP4). |
| `GET` / `POST` | `/dados-dinamicos` e `/enviar-alerta` | Leitura e registro de ocorrências na base operacional (TP3). |

---

## 6. Declaração de Uso de Ferramentas de IA (Sinal Verde 🟢)
Em conformidade com as diretrizes acadêmicas do Instituto Infnet (Sinal Verde), declara-se que assistentes de IA generativa (Google Gemini) foram utilizados como apoio à estruturação arquitetural, revisão de código (FastAPI/Streamlit), engenharia de prompts e organização da documentação TDSP. Todos os códigos, integrações, testes em ambiente local e validações funcionais foram executados, revisados e adaptados pelo autor.
