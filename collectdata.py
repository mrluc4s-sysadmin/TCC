#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
from typing import Optional
import multiprocessing

try:
    import PyPDF2
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False

try:
    import docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

try:
    from PIL import Image
    import pytesseract
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

try:
    from presidio_analyzer import AnalyzerEngine
    from presidio_analyzer.predefined_recognizers import SpacyRecognizer
    PRESIDIO_AVAILABLE = True
except ImportError:
    PRESIDIO_AVAILABLE = False

#############################
# CONFIGURA O PRESIDIO (API ANTIGA)
#############################
def configurar_presidio():
    """
    Inicializa o AnalyzerEngine do Presidio e adiciona um SpacyRecognizer
    sem parâmetros adicionais (API antiga). Ele carregará internamente
    o modelo spaCy padrão (geralmente en_core_web_lg).
    """
    if not PRESIDIO_AVAILABLE:
        print("[ERRO] Presidio não está instalado.")
        return None
    
    analyzer_engine = AnalyzerEngine()
    
    # Tentar instanciar o SpacyRecognizer sem parâmetros.
    try:
        spacy_recognizer = SpacyRecognizer(supported_language="en")
    except TypeError:
        # Se 'supported_language' gerar erro, tente sem nada
        spacy_recognizer = SpacyRecognizer()
    
    analyzer_engine.registry.add_recognizer(spacy_recognizer)
    print("[INFO] SpacyRecognizer (API antiga) foi adicionado ao Presidio.")
    return analyzer_engine

#############################
# EXTRAÇÃO DE TEXTO
#############################
def extrair_texto_arquivo(caminho_arquivo: str) -> Optional[str]:
    """
    Tenta extrair texto de acordo com a extensão.
    - Se .xml, parse com xml.etree.ElementTree, ignorando tags e pegando elem.text
    - Caso contrário, PDF, DOCX, TXT, OCR etc.
    - Retorna None se não for possível extrair ou não fizer sentido.
    """
    extensao = os.path.splitext(caminho_arquivo)[1].lower()
    
    if extensao == ".html":
        return None  # Ignora HTML (exemplo)
    
    # Se for XML, parseamos e coletamos .text
    if extensao == ".xml":
        try:
            import xml.etree.ElementTree as ET
            tree = ET.parse(caminho_arquivo)
            root = tree.getroot()
            relevant_texts = []
            for elem in root.iter():
                if elem.text and elem.text.strip():
                    relevant_texts.append(elem.text.strip())
            xml_text = "\n".join(relevant_texts)
            return xml_text
        except:
            return None
    
    # Caso não seja XML, processamos as outras extensões.
    
    # 1) Arquivos texto simples
    if extensao in {".txt", ".csv", ".json", ".log", ".sql"} or not extensao:
        try:
            with open(caminho_arquivo, "r", encoding="utf-8", errors="replace") as f:
                return f.read()
        except:
            return None
    
    # 2) PDF
    if extensao == ".pdf" and PDF_AVAILABLE:
        try:
            text = ""
            with open(caminho_arquivo, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text += page_text + "\n"
            return text
        except:
            return None
    
    # 3) DOCX
    if extensao == ".docx" and DOCX_AVAILABLE:
        try:
            doc = docx.Document(caminho_arquivo)
            return "\n".join(p.text for p in doc.paragraphs)
        except:
            return None
    
    # 4) Imagens (png, jpg, etc.) via OCR
    if extensao in {".png", ".jpg", ".jpeg", ".tiff"} and OCR_AVAILABLE:
        try:
            img = Image.open(caminho_arquivo)
            return pytesseract.image_to_string(img)
        except:
            return None
    
    return None

#############################
# WORKER PARA ANALISAR UM CHUNK
#############################
def _analyze_chunk_worker(shared_dict, analyzer, text_chunk):
    """
    Worker que roda em outro processo: 
    - chama analyzer.analyze() no text_chunk
    - armazena resultado em shared_dict["results"]
    """
    results = analyzer.analyze(text=text_chunk, language="en")
    shared_dict["results"] = results

def analyze_chunk_with_timeout(analyzer, text_chunk, max_time=30):
    """
    Cria um subprocesso para analisar 'text_chunk'.
    Se não terminar em 'max_time' segundos, termina o processo e retorna None.
    Caso contrário, retorna a lista de results.
    """
    manager = multiprocessing.Manager()
    shared_dict = manager.dict()
    
    p = multiprocessing.Process(target=_analyze_chunk_worker,
                                args=(shared_dict, analyzer, text_chunk))
    p.start()
    p.join(max_time)
    
    if p.is_alive():
        # Timeout estourado
        p.terminate()
        p.join()
        return None
    else:
        return shared_dict.get("results", [])

#############################
# ANALISAR EM BLOCOS (CHUNKS)
#############################
def analyze_in_chunks(analyzer, full_text: str, chunk_size=200_000, max_time_per_chunk=30):
    """
    Divide 'full_text' em blocos de 'chunk_size' caracteres.
    Para cada bloco, chamamos analyze_chunk_with_timeout (limitando a X segundos).
    Se um chunk estoura o tempo, retornamos None e abortamos o arquivo.
    """
    all_results = []
    offset = 0
    length = len(full_text)
    
    while offset < length:
        chunk = full_text[offset : offset + chunk_size]
        
        local_results = analyze_chunk_with_timeout(analyzer, chunk, max_time=max_time_per_chunk)
        
        if local_results is None:
            # Timeout nesse chunk => aborta este arquivo
            print(f"[TIMEOUT] Estourou {max_time_per_chunk}s no offset={offset}. "
                  "Pulando o restante do arquivo.")
            return None
        else:
            # Ajusta índices
            for r in local_results:
                r.start += offset
                r.end += offset
                all_results.append(r)
        
        offset += chunk_size
    
    return all_results

#############################
# ESCREVER RESULTADOS
#############################
def registrar_resultados(f_txt, caminho_arquivo: str, conteudo: str, ents: list):
    if not ents:
        return
    
    f_txt.write(f"Arquivo: {caminho_arquivo}\n")
    f_txt.write("-" * 80 + "\n")
    
    for r in ents:
        entidade_texto = conteudo[r.start : r.end]
        f_txt.write(
            f" - Entidade: {r.entity_type}, Score: {r.score:.2f}, "
            f"Posição: {r.start}-{r.end}, Valor: '{entidade_texto}'\n"
        )
    f_txt.write("\n")

#############################
# SCRIPT PRINCIPAL
#############################
def main():
    # Para evitar problemas no Windows/macos ao criar processos
    multiprocessing.set_start_method("spawn", force=True)
    
    analyzer = configurar_presidio()
    if not analyzer:
        print("[ERRO] Presidio não pôde ser configurado.")
        return
    
    caminho_raiz = input("Digite o caminho da pasta raiz: ").strip()
    
    arquivos_encontrados = []
    for root, dirs, files in os.walk(caminho_raiz):
        for file in files:
            arquivos_encontrados.append(os.path.join(root, file))
    
    nome_relatorio = "relatorio_presidio.txt"
    with open(nome_relatorio, "w", encoding="utf-8") as f_out:
        for arq in arquivos_encontrados:
            texto = extrair_texto_arquivo(arq)
            if not texto:
                continue
            
            # Tenta analisar em blocos (200k chars) com 30s de timeout p/ chunk
            results = analyze_in_chunks(analyzer, texto, chunk_size=200_000, max_time_per_chunk=30)
            
            if results is None:
                # Timeout ocorreu => pulamos este arquivo
                print(f"[AVISO] Arquivo {arq} interrompido por demora excessiva.\n")
                continue
            
            # Se houve resultados sem timeout, registramos
            registrar_resultados(f_out, arq, texto, results)
    
    print(f"\n[INFO] Finalizado. Resultados em '{nome_relatorio}'.")

if __name__ == "__main__":
    main()
