cat << 'EOF' > 1_Business_Understanding/Project_Charter.md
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
- **Governança (G):** Transparência operacional, rastreabilidade das fontes de dados e soberania/privacidade informacional por meio de inferência com modelos 100% locais.

**Objetivos de Desenvolvimento Sustentável (Agenda 2030 — ONU):**
- **ODS 11 (Cidades e Comunidades Sustentáveis):** Promover sistemas de transporte seguros, acessíveis e resilientes a eventos críticos.
- **ODS 13 (Ação contra a Mudança Global do Clima):** Integrar dados climáticos à gestão da mobilidade urbana para mitigar emissões e riscos ambientais.

---

## 2. Metas e Indicadores de Sucesso (KPIs)
- **Meta Principal:** Entregar uma aplicação de Ciência de Dados ponta a ponta que colete dados urbanos e climáticos reais, classifique automaticamente a severidade dos eventos com IA local e ofereça um consultor conversacional baseado em LLM e Engenharia de Prompts para apoiar decisões de gestores públicos.
- **Indicadores (KPIs) Monitorados no Sistema:**
  - **Total de Eventos Monitorados e Distribuição de Severidade:** proporção de alertas classificados como `Crítico / Urgente`, `Atenção / Moderado` e `Fluido / Positivo`.
  - **Índice de Risco Operacional/ESG (0 a 100):** indicador composto ponderado pela gravidade dos eventos ativos.
  - **Confiança Média da Classificação NLP (%):** acompanhamento da assertividade do modelo local.
  - **Impacto Climático em Tempo Real:** correlação entre precipitação, vento e condição de pista na fluidez da frota e no potencial aumento de emissões de CO₂.

---

## 3. Público-Alvo e Stakeholders
- **Público-Alvo:** Gestores públicos de mobilidade urbana, secretarias de transportes, centros de operações municipais e equipes de planejamento urbano.
- **Stakeholders:** População usuária do transporte público, operadoras de frotas, defesa civil e organizações dedicadas à sustentabilidade urbana.

---

## 4. Arquitetura da Solução e Papel da IA / Prompt Engineering
Para resolver o problema de negócio de forma escalável, transparente e sem dependência de custos de nuvem, o SmartTransit IA adota uma **arquitetura híbrida de IA local** integrada ao ciclo completo de Ciência de Dados:

1. **Coleta e Ingestão:** Integração de API climática em tempo real (**Open-Meteo**), web scraping de avisos meteorológicos (**INMET** via Selenium + BeautifulSoup) e ingestão dinâmica de ocorrências operacionais via **FastAPI** (`POST /enviar-alerta`).
2. **Processamento e Classificação NLP (TP4):** Limpeza dos registros brutos e classificação automática de severidade pelo modelo local **`nlptown/bert-base-multilingual-uncased-sentiment`** (HuggingFace / PyTorch, licença MIT), validada por Pydantic Response Models.
3. **LLM com Memória Conversacional e Prompt Engineering (TP5):** Integração do modelo local **`qwen2.5:7b`** (via Ollama em GPU local) na rota `POST /chat`. Por meio de **Engenharia de Prompts estruturada**, o *System Prompt* injeta dinamicamente o clima atual, os KPIs consolidados e todos os alertas classificados, restringindo alucinações e orientando o modelo a propor recomendações executivas alinhadas à **ODS 11**, **ODS 13** e **ESG**, mantendo memória contínua por sessão (`session_id`).
4. **Apresentação e Experiência do Usuário:** Dashboard interativo multipáginas em **Streamlit** com KPIs, gráficos claros, gestão de dados e chat consultivo com roteiro rápido de perguntas encadeadas.

---

## 5. Escopo do Projeto
**Incluído (In-Scope):**
- Pipeline completo de Ciência de Dados (coleta, limpeza, classificação NLP, análise conversacional e visualização).
- Backend REST em FastAPI com tratamento estruturado de erros HTTP (`400`, `500`, `503`, `504`) e persistência de memória por sessão.
- Frontend multipáginas em Streamlit com gráficos interativos, seleção de cidades brasileiras e consultor IA com memória.
- Documentação TDSP completa (`Project_Charter.md`, `Data_Summary_Report.md` e `README.md`).

**Fora de Escopo (Out-of-Scope nesta fase MVP):**
- Alteração física de semáforos, compra de veículos ou integração direta com telemetria embarcada (IoT) em ônibus.
- Aplicativo nativo móvel (Android/iOS) para passageiros finais.

---

## 6. Evolução Consolidada (TP1 a TP5)
- **TP1 – TP2:** Definição do problema ESG/ODS, concepção inicial do dashboard e estruturação dos artefatos do TDSP.
- **TP3:** Refatoração para aplicação multipáginas com `st.session_state`, criação da API FastAPI e implementação de coleta via web scraping com Selenium.
- **TP4:** Integração do modelo local HuggingFace (`nlptown`) na rota `/processar_texto`, validação rigorosa com Pydantic Response Models e tratamento completo de falhas.
- **TP5 (Entrega Final):** Integração de dados climáticos reais em tempo real (Open-Meteo), análise consolidada em lote (`/analise-alertas`), implementação de **Memória Conversacional com LLM local (`qwen2.5:7b` via Ollama)** orientada por Prompt Engineering (`/chat`), evolução do dashboard com KPIs ESG e gráficos interativos, e conclusão dos artefatos do TDSP.
EOF