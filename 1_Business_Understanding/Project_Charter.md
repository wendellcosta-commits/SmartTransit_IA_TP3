# Project Charter: SmartTransit IA

**Projeto:** SmartTransit IA — Plataforma Inteligente de Mobilidade Urbana e ESG  
**Disciplina:** Projeto de Bloco: Inteligência Artificial Aplicada  
**Instituição:** Instituto Infnet — Ciência de Dados e Inteligência Artificial  
**Autor:** Wendell Barbosa Costa  
**Metodologia:** Team Data Science Process (TDSP)

---

## 1. Problema de Negócio e Alinhamento ESG / ODS
**Problema:** Grandes centros urbanos enfrentam congestionamentos recorrentes, falhas operacionais em corredores de transporte público e eventos climáticos extremos (chuvas intensas e alagamentos) que reduzem a eficiência da frota, elevam a emissão de gases de efeito estufa (GEE) e agravam os "desertos de mobilidade" em áreas periféricas. Os gestores públicos frequentemente lidam com dados dispersos (clima, relatos operacionais e avisos meteorológicos) sem uma camada analítica ágil para priorizar ações.

**Pilares ESG Atendidos:**
- **Ambiental (E):** Redução de emissões de CO₂ por meio da identificação rápida de gargalos, mitigação de lentidão e apoio ao roteamento mais eficiente da frota.
- **Social (S):** Garantia de continuidade e qualidade do transporte coletivo, com atenção especial a corredores urbanos e regiões periféricas.
- **Governança (G):** Transparência operacional, rastreabilidade das fontes de dados (com cabeçalhos datados e origem explícita) e soberania/privacidade informacional por meio de inferência com modelo 100% local.

**Objetivos de Desenvolvimento Sustentável (Agenda 2030 — ONU):**
- **ODS 11 (Cidades e Comunidades Sustentáveis):** Promover sistemas de transporte seguros, acessíveis e resilientes a eventos críticos.
- **ODS 13 (Ação contra a Mudança Global do Clima):** Integrar dados climáticos à gestão da mobilidade urbana para mitigar emissões e riscos ambientais.

---

## 2. Metas e Indicadores de Sucesso (KPIs)
- **Meta Principal:** Entregar uma aplicação de Ciência de Dados ponta a ponta que colete dados urbanos e climáticos reais e rastreáveis, classifique automaticamente a severidade operacional dos eventos com IA local validada em gabarito e ofereça um consultor conversacional baseado em LLM e Engenharia de Prompts para apoiar decisões de gestores públicos.
- **Indicadores (KPIs) Monitorados no Sistema:**
  - **Total de Eventos Monitorados e Distribuição de Severidade:** proporção de alertas classificados como `Crítico / Urgente`, `Atenção / Moderado` e `Fluido / Positivo`.
  - **Índice de Risco Operacional/ESG (0 a 100):** indicador composto ponderado pela gravidade dos eventos ativos.
  - **Acurácia Validada em Gabarito Rotulado (%) e Confiança Média:** acompanhamento objetivo da assertividade do classificador via script dedicado (`avaliar_classificador.py`).
  - **Impacto Climático em Tempo Real:** correlação entre precipitação, vento e condição de pista na fluidez da frota e no potencial aumento de emissões de CO₂.

---

## 3. Público-Alvo e Stakeholders
- **Público-Alvo:** Gestores públicos de mobilidade urbana, secretarias de transportes, centros de operações municipais e equipes de planejamento urbano.
- **Stakeholders:** População usuária do transporte público, operadoras de frotas, defesa civil e organizações dedicadas à sustentabilidade urbana.

---

## 4. Arquitetura da Solução e Papel da IA / Prompt Engineering
Para resolver o problema de negócio de forma precisa, leve e sem dependência de APIs pagas em nuvem, o SmartTransit IA adota uma **arquitetura unificada de LLM local** integrada ao ciclo completo de Ciência de Dados:

1. **Coleta e Ingestão Rastreável:** Integração de API climática em tempo real (**Open-Meteo**), coleta automatizada de avisos meteorológicos reais do **INMET** (`scraper.py` com Selenium + BeautifulSoup e fallback na API/RSS oficial do INMET, gravando cabeçalho datado e deduplicação) e ingestão dinâmica de ocorrências operacionais via **FastAPI** (`POST /enviar-alerta` com timestamp).
2. **Classificação de Severidade Operacional via Prompt Engineering (`qwen2.5:7b`):** Em substituição ao classificador genérico de sentimento (`nlptown`, que apresentava erros semânticos em relatos técnicos de trânsito), o backend passou a utilizar o modelo local **`qwen2.5:7b`** (via Ollama em GPU local) com prompt *few-shot*, `temperature=0.0`, contrato JSON estrito (`format="json"`), validação determinística em Python e cache persistente em disco (`data/cache_classificacao.json`).
3. **LLM com Memória Conversacional (`POST /chat`):** Por meio de **Engenharia de Prompts estruturada**, o *System Prompt* injeta dinamicamente o clima atual, os KPIs consolidados, a origem dos registros e todos os alertas classificados (*grounding*), restringindo alucinações e orientando o modelo a propor recomendações executivas alinhadas à **ODS 11**, **ODS 13** e **ESG**, mantendo memória contínua por sessão (`session_id`).
4. **Apresentação e Experiência do Usuário:** Dashboard interativo multipáginas em **Streamlit** com KPIs, gráficos claros, justificativa da classificação, gestão de dados com volumetria por fonte e chat consultivo com roteiro rápido de perguntas encadeadas.

---

## 5. Escopo do Projeto
**Incluído (In-Scope):**
- Pipeline completo de Ciência de Dados (coleta rastreável, limpeza, classificação estruturada via LLM, validação em gabarito rotulado, análise conversacional e visualização).
- Backend REST em FastAPI com validação Pydantic Response Models, tratamento estruturado de erros HTTP (`400`, `500`, `503`, `504`) e memória por sessão.
- Frontend multipáginas em Streamlit com gráficos interativos, seleção de cidades brasileiras e consultor IA com memória.
- Documentação TDSP completa (`Project_Charter.md`, `Data_Summary_Report.md` e `README.md`).

**Fora de Escopo (Out-of-Scope nesta fase MVP):**
- Alteração física de semáforos, compra de veículos ou integração direta com telemetria embarcada (IoT) em ônibus.
- Aplicativo nativo móvel (Android/iOS) para passageiros finais.

---

## 6. Evolução Consolidada (TP1 a Entrega Final)
- **TP1 – TP2:** Definição do problema ESG/ODS, concepção inicial do dashboard e estruturação dos artefatos do TDSP.
- **TP3:** Refatoração para aplicação multipáginas com `st.session_state`, criação da API FastAPI e implementação de coleta via web scraping com Selenium.
- **TP4:** Primeira integração de classificação NLP local na rota `/processar_texto`, validação rigorosa com Pydantic Response Models e tratamento de falhas.
- **TP5 & Refinamento Final:** Integração de clima real (Open-Meteo), memória conversacional com `qwen2.5:7b` via Ollama (`/chat`), **substituição do classificador de sentimento por classificação de severidade operacional via `qwen2.5:7b` (JSON *few-shot* + cache)**, validação objetiva em gabarito rotulado (`avaliar_classificador.py`), coletas rastreáveis do INMET com cabeçalhos datados e documentação TDSP revisada.
