from datetime import datetime
import os
import time
from typing import List, Tuple

from bs4 import BeautifulSoup
import requests
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

DATA_FILE = "data/alertas.txt"
INMET_PORTAL_URL = "https://portal.inmet.gov.br/"
INMET_API_AVISOS_URL = "https://apiprevmet3.inmet.gov.br/avisos/ativos"
INMET_RSS_URL = "https://apiprevmet3.inmet.gov.br/avisos/rss"

# Estados prioritários alinhados às capitais monitoradas no dashboard (SP, RJ, DF, MG)
ESTADOS_PRIORITARIOS = ("SP", "RJ", "DF", "MG", "São Paulo", "Rio de Janeiro", "Distrito Federal", "Minas Gerais")


def _carregar_linhas_existentes(caminho: str) -> set:
    if not os.path.exists(caminho):
        return set()
    with open(caminho, "r", encoding="utf-8") as f:
        return {linha.strip() for linha in f if linha.strip()}


def _coletar_via_selenium() -> Tuple[List[str], str]:
    """Tenta coletar avisos meteorológicos diretamente da página dinâmica do INMET via Selenium + BeautifulSoup."""
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")

    driver = None
    avisos_encontrados: List[str] = []
    try:
        driver = webdriver.Chrome(
            service=Service(ChromeDriverManager().install()),
            options=chrome_options,
        )
        driver.set_page_load_timeout(20)
        driver.get(INMET_PORTAL_URL)
        time.sleep(4)

        soup = BeautifulSoup(driver.page_source, "html.parser")
        seletores = [
            soup.find_all("div", class_="aviso-texto"),
            soup.select(".aviso-texto, .alert-text, .card-aviso"),
        ]
        vistos = set()
        for grupo in seletores:
            for item in grupo:
                texto = " ".join(item.get_text(" ", strip=True).split())
                if texto and len(texto) > 15 and texto not in vistos:
                    vistos.add(texto)
                    avisos_encontrados.append(texto)
    except Exception as e:
        print(f"[INMET Selenium] Aviso: não foi possível extrair via Selenium ({e}).")
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

    return avisos_encontrados, INMET_PORTAL_URL


def _coletar_via_api_inmet(limite: int = 8) -> Tuple[List[str], str]:
    """Coleta avisos meteorológicos ativos diretamente da API pública oficial do INMET."""
    try:
        resp = requests.get(INMET_API_AVISOS_URL, timeout=15)
        resp.raise_for_status()
        payload = resp.json()

        brutos = []
        if isinstance(payload, dict):
            for chave in ("hoje", "futuro"):
                itens = payload.get(chave, [])
                if isinstance(itens, list):
                    brutos.extend(itens)
        elif isinstance(payload, list):
            brutos = payload

        # Ordena dando prioridade aos estados monitorados no dashboard
        def _peso_prioridade(aviso: dict) -> int:
            estados = str(aviso.get("estados", "") or aviso.get("regioes", ""))
            for est in ESTADOS_PRIORITARIOS:
                if est.lower() in estados.lower():
                    return 0
            return 1

        brutos.sort(key=_peso_prioridade)

        formatados: List[str] = []
        vistos = set()
        for av in brutos:
            descricao = str(av.get("descricao", "")).strip()
            severidade = str(av.get("severidade", "Aviso")).strip()
            estados = str(av.get("estados", "")).strip()
            inicio = str(av.get("inicio", "")).strip()[:16]
            fim = str(av.get("fim", "")).strip()[:16]

            riscos_raw = av.get("riscos", [])
            if isinstance(riscos_raw, list) and riscos_raw:
                risco_principal = str(riscos_raw[0]).strip().rstrip(".")
            elif isinstance(riscos_raw, str) and riscos_raw.strip():
                risco_principal = riscos_raw.strip().rstrip(".")
            else:
                risco_principal = ""

            if not descricao:
                continue

            partes = [f"[{severidade}]", descricao]
            if estados:
                partes.append(f"Estados: {estados}.")
            if risco_principal:
                partes.append(f"Risco: {risco_principal}.")
            if inicio and fim:
                partes.append(f"Vigência: {inicio} até {fim}.")

            linha = " ".join(" ".join(partes).split())
            if linha not in vistos:
                vistos.add(linha)
                formatados.append(linha)
            if len(formatados) >= limite:
                break

        return formatados, INMET_API_AVISOS_URL
    except Exception as e:
        print(f"[INMET API] Aviso: falha ao consultar API oficial do INMET ({e}).")
        return [], INMET_API_AVISOS_URL


def _coletar_via_rss_inmet(limite: int = 8) -> Tuple[List[str], str]:
    """Fallback oficial via feed RSS de alertas do INMET (BeautifulSoup XML)."""
    try:
        resp = requests.get(INMET_RSS_URL, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.content, "xml")
        itens = soup.find_all("item")

        formatados: List[str] = []
        vistos = set()
        for item in itens:
            titulo = item.title.get_text(" ", strip=True) if item.title else ""
            if titulo and titulo not in vistos:
                vistos.add(titulo)
                formatados.append(titulo)
            if len(formatados) >= limite:
                break
        return formatados, INMET_RSS_URL
    except Exception as e:
        print(f"[INMET RSS] Aviso: falha ao consultar RSS do INMET ({e}).")
        return [], INMET_RSS_URL


def resumir_fontes(caminho: str = DATA_FILE) -> dict:
    contagem = {
        "Scraping INMET": 0,
        "Registro Operacional (API)": 0,
        "Base Inicial": 0,
        "Coleta Externa": 0,
    }
    if not os.path.exists(caminho):
        return contagem
    with open(caminho, "r", encoding="utf-8") as f:
        for linha in f:
            t = linha.strip()
            if not t or t.startswith("---") or "Nenhum aviso meteorológico ativo" in t:
                continue
            if t.startswith("Clima:"):
                contagem["Scraping INMET"] += 1
            elif t.startswith("Alerta Registrado:"):
                contagem["Registro Operacional (API)"] += 1
            elif t.startswith("Alerta Inicial:"):
                contagem["Base Inicial"] += 1
            else:
                contagem["Coleta Externa"] += 1
    return contagem


def coletar_clima(limite_avisos: int = 6) -> None:
    """Coleta avisos climáticos reais do INMET e grava com cabeçalho rastreável em data/alertas.txt."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(DATA_FILE), exist_ok=True)

    # 1. Tenta Selenium + BeautifulSoup no portal INMET
    avisos, origem_url = _coletar_via_selenium()
    metodo = "Selenium + BeautifulSoup"

    # 2. Fallback para API oficial de avisos ativos do INMET (dados reais estruturados)
    if not avisos:
        avisos, origem_url = _coletar_via_api_inmet(limite=limite_avisos)
        metodo = "API Oficial de Avisos Ativos INMET"

    # 3. Segundo fallback via RSS oficial do INMET
    if not avisos:
        avisos, origem_url = _coletar_via_rss_inmet(limite=limite_avisos)
        metodo = "RSS Oficial de Avisos INMET"

    avisos = avisos[:limite_avisos]
    existentes = _carregar_linhas_existentes(DATA_FILE)
    novos = [av for av in avisos if f"Clima: {av}" not in existentes]

    with open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(
            f"\n--- ATUALIZAÇÃO CLIMÁTICA (INMET) | Coleta: {timestamp} | Método: {metodo} | Fonte: {origem_url} ---\n"
        )
        if not avisos:
            f.write("Nenhum aviso meteorológico ativo encontrado no momento.\n")
        elif not novos:
            f.write(f"--- Coleta sem novos avisos inéditos ({len(avisos)} avisos já registrados anteriormente) ---\n")
        else:
            for aviso in novos:
                f.write(f"Clima: {aviso}\n")

    print(f"Coleta INMET concluída em {timestamp} via {metodo}.")
    print(f"Avisos encontrados: {len(avisos)} | Novos gravados em {DATA_FILE}: {len(novos)}")
    print("Contagem atual de registros válidos por fonte:", resumir_fontes(DATA_FILE))


if __name__ == "__main__":
    coletar_clima()
