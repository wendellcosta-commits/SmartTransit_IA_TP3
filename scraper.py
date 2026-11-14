from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager
from bs4 import BeautifulSoup
import time
import os

def coletar_clima():
    # Coleta dados climáticos reais usando Selenium e BeautifulSoup
    chrome_options = Options()
    chrome_options.add_argument("--headless")
    
    # URL de clima real do INMET
    url = "https://portal.inmet.gov.br/"
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.get(url)
    time.sleep(3) # Aguarda carregamento
    
    soup = BeautifulSoup(driver.page_source, 'html.parser')
    
    # Coletando avisos meteorológicos da página inicial
    avisos = soup.find_all('div', class_='aviso-texto')
    
    os.makedirs("data", exist_ok=True)
    with open("data/alertas.txt", "a", encoding="utf-8") as f:
        f.write("\n--- ATUALIZAÇÃO CLIMÁTICA (INMET) ---\n")
        if not avisos:
            f.write("Nenhum aviso meteorológico ativo encontrado no momento.\n")
        else:
            for aviso in avisos:
                texto = aviso.text.strip()
                if texto:
                     f.write(f"Clima: {texto}\n")
                     
    driver.quit()
    print("Coleta de clima finalizada com sucesso.")

if __name__ == "__main__":
    coletar_clima()
