# 🚦 SmartTransit IA — API FastAPI Integrada com Modelo LLM Local

**Disciplina:** Projeto de Bloco: Inteligência Artificial Aplicada  
**Instituição:** Instituto Infnet — Ciência de Dados e Inteligência Artificial  
**Aluno:** Wendell Barbosa Costa  

---

## 1. Visão Geral

O **SmartTransit IA** combina coleta de dados, interface interativa em Streamlit e uma API REST em **FastAPI** integrada a um modelo de Processamento de Linguagem Natural (NLP/LLM) executado **100% localmente**, sem chaves de API externas nem custos de nuvem.

A rota `POST /processar_texto` recebe relatos de trânsito e alertas climáticos em português, executa a inferência local via HuggingFace `transformers` + `PyTorch` e devolve um retorno padronizado por **Pydantic Response Models** (`ProcessarTextoResponse` com o objeto aninhado `AnaliseResultado`), convertendo a saída do modelo em três níveis operacionais:
- **`Crítico / Urgente`** (1 ou 2 estrelas)
- **`Atenção / Moderado`** (3 estrelas)
- **`Fluido / Positivo`** (4 ou 5 estrelas)

---

## 2. Escolha do Modelo LLM Local, Comparativo e Licença

O modelo selecionado foi o **`nlptown/bert-base-multilingual-uncased-sentiment`**, baseado na arquitetura BERT multilíngue com suporte nativo ao português, disponibilizado no HuggingFace Hub sob **licença MIT** (permissiva para uso acadêmico e comercial).

### Comparação com Modelos Alternativos

| Critério | `nlptown/bert-base-multilingual-uncased-sentiment` (Escolhido) | `cardiffnlp/twitter-xlm-roberta-base-sentiment` | LLMs Generativos Locais (ex.: `Mistral-7B` / `Llama-3-8B`) |
| :--- | :--- | :--- | :--- |
| **Licença** | **MIT** | Aberta (conforme model card no HuggingFace) | Apache 2.0 / Meta Llama Community License |
| **Tamanho em Disco** | **~670 MB** | ~1,1 GB | ~4,5 GB (4-bit) a ~15 GB (FP16) |
| **RAM / VRAM Necessária** | **~1,5 GB a 2 GB de RAM (CPU)** | ~2,5 GB a 3 GB de RAM (CPU) | 8 GB a 16 GB+ (exige GPU dedicada para boa latência) |
| **Suporte a Português** | Nativo (multilíngue) | Nativo (multilíngue) | Nativo |
| **Latência em CPU Local** | **< 1 segundo** por alerta curto | ~1 a 2 segundos | ~5 a 20+ segundos sem GPU |
| **Custo de API / Chaves** | Zero (offline) | Zero (offline) | Zero (offline) |
| **Veredito para o Projeto** | Melhor equilíbrio entre leveza, precisão em português e execução direta em CPU | Mais pesado em disco e memória para a mesma tarefa de classificação | Custo computacional excessivo apenas para classificar severidade de alertas |

---

## 3. Requisitos de Hardware, Memória e Tempo de Carga

- **Processador:** CPU x64 convencional (não requer GPU dedicada / CUDA).
- **Memória RAM:** mínimo recomendado de **4 GB livres no sistema**; em execução, o servidor FastAPI + PyTorch + pesos do modelo consome aproximadamente **1,5 GB a 2 GB de RAM**.
- **Espaço em Disco:** ~2 GB livres (ambiente virtual + dependências `torch`/`transformers` + cache do modelo).
- **Download e Tempo de Carga:**
  - **Primeira execução:** ao iniciar a API, a biblioteca `transformers` realiza automaticamente o download dos pesos e do tokenizador (~670 MB) do HuggingFace Hub para o cache local (`~/.cache/huggingface`). Essa carga inicial leva cerca de **1 a 3 minutos**, dependendo da velocidade da conexão.
  - **Execuções seguintes (cache local / offline):** o modelo é carregado do disco para a memória RAM em cerca de **3 a 10 segundos** em CPU local.
- **Ajustes de compatibilidade com hardware local (`api/main.py`):**
  - O `pipeline` é instanciado **uma única vez na inicialização do servidor** (evitando recarregamento a cada requisição e reduzindo uso de CPU/RAM).
  - A carga é protegida por `try/except` com flag `MODELO_CARREGADO`: caso ocorra falta de memória ou falha no carregamento, a API continua responsiva e retorna **`HTTP 503 Service Unavailable`** de forma controlada.

---

## 4. Bibliotecas Principais Utilizadas

Definidas em `requirements.txt`:
- **Backend e Validação:** `fastapi`, `uvicorn`, `pydantic`
- **IA / Inferência Local:** `transformers`, `torch`
- **Interface e Dados:** `streamlit`, `pandas`, `requests`, `selenium`, `beautifulsoup4`, `webdriver-manager`

---

## 5. Passo a Passo para Configuração e Execução Local

### 5.1. Clonar o repositório
```bash
git clone [https://github.com/wendellcosta-commits/SmartTransit_IA_TP3.git](https://github.com/wendellcosta-commits/SmartTransit_IA_TP3.git)
cd SmartTransit_IA_TP3