import requests
from bs4 import BeautifulSoup
import logging
from urllib.parse import urljoin, urlparse
import os
import re
import argparse

# Configuração do Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def setup_tor_session():
    """
    Cria uma sessão do requests configurada para usar o proxy SOCKS5 do Tor.
    """
    session = requests.Session()
    session.proxies = {
        'http': 'socks5h://localhost:9050',
        'https': 'socks5h://localhost:9050'
    }
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.36'
    })
    return session

def fetch_page(url):
    """
    Faz uma requisição HTTP para a 'url' usando a sessão Tor, retornando o texto HTML se bem-sucedido.
    Retorna None em caso de falha.
    """
    session = setup_tor_session()
    try:
        response = session.get(url, timeout=60)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        logging.error(f"Erro ao acessar a página: {e}")
        return None

def read_visited():
    """
    Lê o arquivo 'visited.txt' e retorna um set com as URLs já visitadas.
    Se não existir, retorna um set vazio.
    """
    try:
        with open('visited.txt', 'r', encoding='utf-8') as file:
            visited = set(file.read().splitlines())
        return visited
    except FileNotFoundError:
        return set()

def write_visited(url):
    """
    Acrescenta a URL visitada no arquivo 'visited.txt'.
    """
    with open('visited.txt', 'a', encoding='utf-8') as file:
        file.write(url + '\n')

def read_queue():
    """
    Lê o arquivo 'queue.txt' e retorna uma lista de URLs pendentes.
    Se não existir, retorna uma lista vazia.
    """
    try:
        with open('queue.txt', 'r', encoding='utf-8') as file:
            queue = file.read().splitlines()
        return queue
    except FileNotFoundError:
        return []

def write_queue(queue):
    """
    Sobrescreve o arquivo 'queue.txt' com as URLs da lista 'queue'.
    """
    with open('queue.txt', 'w', encoding='utf-8') as file:
        for url in queue:
            file.write(url + '\n')

def sanitize_filename(name):
    """
    Gera um nome de arquivo/dir seguro, substituindo caracteres não alfanuméricos por '_'.
    """
    return re.sub(r'\W+', '_', name)

def normalize_url(url):
    """
    Remove parâmetros irrelevantes das URLs para evitar redundância.
    """
    parsed = urlparse(url)
    # Remova parâmetros como ?C= e ?O=
    filtered_query = "&".join(
        param for param in parsed.query.split("&") if not param.startswith(("C=", "O="))
    )
    normalized = parsed._replace(query=filtered_query)
    return normalized.geturl()

def ensure_local_path(url, base_folder='downloads'):
    """
    Dada uma URL, cria (se necessário) a estrutura de pastas local,
    retornando (local_folder, filename).
    Se o path estiver vazio ou terminar em '/', define 'index.html'.
    """
    parsed = urlparse(url)
    host_sanit = sanitize_filename(parsed.netloc)  # ex.: site_onion

    # Remove barra inicial e verifica "../"
    path = parsed.path.lstrip('/')
    if '../' in path:
        raise ValueError(f"Path inseguro detectado: {path}")

    # Se não existir path (ex: http://site.onion/) ou se terminar com '/',
    # definimos 'index.html'
    if not path or path.endswith('/'):
        if path.endswith('/'):
            path = path + 'index.html'
        else:
            path = 'index.html'

    local_base = os.path.join(base_folder, host_sanit)
    local_path = os.path.join(local_base, path)
    local_folder = os.path.dirname(local_path)
    filename = os.path.basename(local_path)

    # Se mesmo assim estiver vazio, define index.html
    if not filename:
        filename = 'index.html'
        local_path = os.path.join(local_folder, filename)

    os.makedirs(local_folder, exist_ok=True)
    return (local_folder, filename)

def download_file(url, session, base_folder='downloads'):
    """
    Faz o download do arquivo da URL usando a sessão (Tor) e salva
    na estrutura local, mantendo subpastas conforme path da URL.
    """
    try:
        local_folder, filename = ensure_local_path(url, base_folder)
        local_path = os.path.join(local_folder, filename)

        with session.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(local_path, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)

        logging.info(f"Arquivo baixado: {local_path}")
        return local_path
    except Exception as e:
        logging.error(f"Erro ao baixar {url}: {e}")
        return None

def save_directory_tree(directories_file, path, depth):
    """
    Salva uma linha no arquivo 'directories_file' com indentação
    representando a profundidade da URL.
    """
    with open(directories_file, 'a', encoding='utf-8') as f:
        f.write('    ' * depth + path + '\n')

def is_potential_file(url):
    """
    Verifica se a URL potencialmente é um arquivo.
    """
    return bool(re.search(r'\.[^/]+$', url))

def crawl_site(start_url, directories_file):
    """
    Faz o rastreamento (crawl) a partir da URL inicial (start_url), implementando uma busca em profundidade (DFS):
      - Adiciona subdiretórios (links) na frente da fila, para "aprofundar" primeiro.
      - Baixa arquivos e páginas no caminho.
      - Gera um arquivo 'directories_file' com a hierarquia dos paths.
    """
    visited = read_visited()
    queue = read_queue()

    # Se a fila estiver vazia, começamos pela start_url
    if not queue:
        queue.append(start_url)
        write_queue(queue)

    while queue:
        current_url = queue.pop(0)  # remove o primeiro
        current_url = normalize_url(current_url)  # Normaliza a URL
        if current_url in visited:
            write_queue(queue)
            continue

        visited.add(current_url)
        write_visited(current_url)
        write_queue(queue)

        parsed_current = urlparse(current_url)
        depth = parsed_current.path.count('/')
        path_no_slash = parsed_current.path.lstrip('/')
        if not path_no_slash:
            path_no_slash = '(root)'

        logging.info(f"Visitando: {current_url}")

        # Se é arquivo, baixamos
        session = setup_tor_session()
        downloaded_path = download_file(current_url, session)

        # Salva na árvore de diretórios
        save_directory_tree(directories_file, path_no_slash, depth)

        # Tenta interpretar conteúdo como HTML para seguir sublinks
        page_content = fetch_page(current_url)
        if not page_content:
            continue

        soup = BeautifulSoup(page_content, 'html.parser')

        # Encontra links no mesmo domínio
        subdirs = []
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = normalize_url(urljoin(current_url, href))
            parsed_url = urlparse(full_url)

            # Ignorar URLs que contenham "../" no path
            if '../' in parsed_url.path:
                logging.warning(f"Ignorando link potencialmente inseguro: {full_url}")
                continue

            # Checa se está no mesmo domínio
            if parsed_url.netloc == urlparse(start_url).netloc:
                if full_url not in visited:
                    subdirs.append(full_url)

        # DFS: adiciona subdiretórios/link à FRENTE da fila
        queue = subdirs + queue
        write_queue(queue)

def process_urls(file_with_urls):
    """
    Lê um arquivo de texto com várias URLs (uma por linha).
    Para cada URL, cria um arquivo '_directories.txt' e faz o crawl.
    """
    with open(file_with_urls, 'r', encoding='utf-8') as file:
        urls = file.read().splitlines()

    for url_onion in urls:
        logging.info(f"Processando: {url_onion}")

        # Define nome do arquivo de diretórios
        host_sanit = sanitize_filename(urlparse(url_onion).netloc)
        directories_file = f'{host_sanit}_directories.txt'

        # Cria/zera o arquivo de árvore
        with open(directories_file, 'w', encoding='utf-8') as f:
            f.write(f"Árvore de diretórios de {url_onion}\n")

        crawl_site(url_onion, directories_file)

def main():
    parser = argparse.ArgumentParser(description='Crawler DFS para sites .onion: baixa tudo e gera árvore de diretórios.')
    parser.add_argument('file_with_urls', type=str, help='Caminho para o arquivo contendo URLs .onion (uma por linha)')
    args = parser.parse_args()

    process_urls(args.file_with_urls)

if __name__ == "__main__":
    main()

 
