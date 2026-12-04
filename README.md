# 🚦 SmartTransit IA — Mobilidade Urbana, ESG e LLMs Locais

**Autor:** Wendell Barbosa Costa  
**Instituição:** Instituto Infnet — Graduação em Ciência de Dados e Inteligência Artificial  
**Disciplina:** Projeto de Bloco: Inteligência Artificial Aplicada  
**Metodologia:** Team Data Science Process (TDSP)

---

## 1. Problema de Negócio e Impacto ESG / ODS
Centros urbanos brasileiros enfrentam congestionamentos recorrentes, falhas operacionais em corredores de transporte coletivo e eventos climáticos extremos que elevam a emissão de CO₂ e reduzem a eficiência da frota pública.

O **SmartTransit IA** resolve essa fragmentação de dados unificando coleta climática em tempo real, coleta rastreável de avisos meteorológicos do INMET, **classificação estruturada de severidade operacional via LLM local (`qwen2.5:7b` em JSON *few-shot*)** e um **Consultor Conversacional com Memória** voltado a gestores públicos de mobilidade:

- **Ambiental (E) & ODS 13 (Ação contra a Mudança Global do Clima):** correlação em tempo real entre clima, gargalos viários e risco de aumento nas emissões de gases de efeito estufa.
- **Social (S) & ODS 11 (Cidades e Comunidades Sustentáveis):** apoio à priorização de corredores de ônibus, manutenção preventiva e continuidade do serviço em regiões periféricas.
- **Governança (G):** rastreabilidade das fontes de dados (cabeçalhos datados por coleta), validação quantitativa em gabarito rotulado e soberania informacional com inferência **100% local**.

---

## 2. Arquitetura Unificada e Ciclo Completo de Ciência de Dados

1. **Coleta de Dados Rastreável:**
   - **Open-Meteo API (`GET /clima-atual`):** temperatura, umidade, precipitação, vento e código WMO em tempo real para capitais brasileiras (sem chave de API).
   - **Coleta INMET (`scraper.py`):** captura automatizada de avisos meteorológicos reais (Selenium headless + BeautifulSoup com fallback na API/RSS oficial do INMET), gravando cabeçalho datado (`--- ATUALIZAÇÃO CLIMÁTICA (INMET) ---`) e deduplicação em `data/alertas.txt`.
   - **API Operacional (`POST /enviar-alerta`):** ingestão dinâmica de ocorrências urbanas com timestamp (cadastro unitário ou importação em lote via `.csv`/`.txt`).
2. **Limpeza, Classificação Estruturada & Validação (`api/main.py` e `avaliar_classificador.py`):**
   - Extração de origem e timestamp, classificação de severidade (`Crítico / Urgente`, `Atenção / Moderado`, `Fluido / Positivo`) via **`qwen2.5:7b` (Ollama)** com prompt *few-shot*, `temperature=0.0`, JSON estrito, validação determinística em Python e cache persistente (`data/cache_classificacao.json`).
   - Cálculo do **Índice de Risco ESG (0–100)** e validação objetiva da acurácia em 18 alertas rotulados manualmente (`avaliar_classificador.py` — **18/18, 100,0%**).
3. **LLM com Memória Conversacional e Prompt Engineering (`POST /chat`):**
   - O *System Prompt* injeta dinamicamente o clima atual, os KPIs, a volumetria por fonte e os alertas classificados (*grounding*), mantendo o histórico por `session_id` (janela de 12 mensagens) para responder perguntas encadeadas e gerar boletins executivos.
4. **Visualização, Cache e Upload/Download (Streamlit):**
   - **Dashboard ESG & Trânsito (`pages/1_Dashboard.py`):** cache otimizado (`@st.cache_data` + `st.session_state`), filtros dinâmicos por fonte e severidade, 4 visualizações interativas em Altair (severidade, origem, análise léxica de termos frequentes e dispersão de confiança da IA), tabela auditável e exportação de relatórios em `.csv` e `.json`.
   - **Gestão de Dados (`pages/2_Gestao_Dados.py`):** cadastro unitário, upload em lote de `.csv`/`.txt` com pré-visualização e download de modelo, volumetria por fonte e exportação da base bruta (`.txt` / `.csv`).
   - **Consultor IA & LLMs (`pages/3_Visao_IA.py`):** chat conversacional com roteiro rápido de perguntas encadeadas, botão de limpeza de memória e aba de teste direto do classificador estruturado.

---

## 3. Artefatos do TDSP no Repositório

- `1_Business_Understanding/Project_Charter.md` — Problema de negócio, metas, KPIs, escopo, alinhamento ESG/ODS e arquitetura final.
- `2_Data_Acquisition_and_Understanding/Data_Summary_Report.md` — Inventário de fontes, volumetria por fonte, pipeline de limpeza, validação no gabarito rotulado (18/18) e dicionário de dados.
- `api/main.py` — Backend FastAPI com classificação estruturada (`qwen2.5:7b`), Open-Meteo, *Response Models* Pydantic e tratamento robusto de erros HTTP.
- `app.py` e `pages/` — Aplicação multipáginas em Streamlit com cache, estado de sessão e upload/download.
- `scraper.py` — Coletor rastreável de avisos meteorológicos do INMET.
- `avaliar_classificador.py` e `data/avaliacao_classificador.json` — Benchmark em 18 exemplos rotulados (acurácia e matriz de confusão).

---

## 4. Como Executar Localmente (Windows PowerShell)

### Pré-requisitos
- Python 3.10+
- [Ollama](https://ollama.com/) instalado e em execução local com o modelo `qwen2.5:7b` (recomendado ≥ 6 GB VRAM ou ≥ 8 GB RAM)

### Passo a passo no PowerShell

1. Clone o repositório, crie e ative o ambiente virtual e instale as dependências:

```powershell
git clone https://github.com/wendellcosta-commits/SmartTransit_IA_TP3.git
cd SmartTransit_IA_TP3
python -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Baixe o modelo local no Ollama:

```powershell
ollama pull qwen2.5:7b
```

3. Execute a coleta rastreável de avisos meteorológicos reais do INMET:

```powershell
python scraper.py
```

4. *(Opcional)* Execute a avaliação do classificador no gabarito rotulado (18 alertas):

```powershell
python avaliar_classificador.py
```

5. Inicie a API FastAPI (Terminal 1 — PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn api.main:app --reload --port 8000
```

6. Inicie o Dashboard Streamlit (Terminal 2 — PowerShell):

```powershell
.\.venv\Scripts\Activate.ps1
$env:SMARTTRANSIT_API_URL="http://127.0.0.1:8000"
streamlit run app.py
```

> **Linux / macOS / Git Bash (equivalente para o passo 6):**  
> `SMARTTRANSIT_API_URL="http://127.0.0.1:8000" streamlit run app.py`

7. Acesse no navegador:
   - **Aplicação Streamlit:** `http://localhost:8501`
   - **Documentação Swagger da API:** `http://127.0.0.1:8000/docs`

### Solução de Problemas Comuns (Execução Local / Deploy)
- **Bloqueio de script no PowerShell ao ativar `.venv`:** execute `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` antes de `.\.venv\Scripts\Activate.ps1`.
- **Erro `[WinError 10061]` no Streamlit:** indica que a API FastAPI ainda não foi iniciada no Terminal 1 (`uvicorn api.main:app --reload --port 8000`).
- **Timeout na primeira chamada ao Ollama (`HTTP 504`):** aqueça o modelo com `ollama run qwen2.5:7b "OK"` e confira `ollama ps` para validar o carregamento na GPU; as classificações seguintes ficam em cache (`data/cache_classificacao.json` + `@st.cache_data`).
- **Deploy em nuvem (Streamlit Community Cloud):** como a inferência é 100% local via Ollama (decisão de Governança e custo zero), a variável `SMARTTRANSIT_API_URL` permite apontar o frontend para uma instância remota da API caso deseje hospedar o backend em servidor com GPU.

---

## 5. Principais Endpoints da API (`api/main.py`)

| Método | Endpoint | Descrição |
| :--- | :--- | :--- |
| `GET` | `/clima-atual?cidade=São Paulo` | Consulta clima em tempo real na Open-Meteo e calcula impacto na mobilidade. |
| `GET` | `/analise-alertas` | Executa limpeza, contagem por fonte e classificação em lote (`qwen2.5:7b`) + Índice de Risco ESG. |
| `GET` | `/resumo-fontes` | Retorna a volumetria exata de registros válidos por fonte de coleta. |
| `POST` | `/chat` | Consultor conversacional com memória por sessão (`qwen2.5:7b` + Prompt Engineering). |
| `GET` | `/chat/historico/{session_id}` | Retorna o histórico armazenado na memória da sessão. |
| `DELETE` | `/chat/{session_id}` | Limpa a memória conversacional da sessão. |
| `POST` | `/processar_texto` | Classificação individual de severidade via `qwen2.5:7b` (JSON *few-shot* + Pydantic Response Model). |
| `DELETE` | `/cache-classificacao` | Limpa o cache persistente de classificações para forçar reprocessamento. |
| `GET` / `POST` | `/dados-dinamicos` e `/enviar-alerta` | Leitura e registro de ocorrências na base operacional. |

---

## 6. Declaração de Uso de Ferramentas de IA (Sinal Verde 🟢)
Em conformidade com as diretrizes acadêmicas do Instituto Infnet (Sinal Verde), declara-se que assistentes de IA generativa (Google Gemini) foram utilizados como apoio à estruturação arquitetural, revisão e refatoração de código (FastAPI/Streamlit), engenharia de prompts e organização da documentação TDSP. Todos os códigos, coletas reais, avaliações locais em GPU e validações funcionais foram executados, revisados e adaptados pelo autor.
