#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import matplotlib.pyplot as plt
from collections import Counter

def coletar_arquivos_e_extensoes(caminho_raiz):
    dict_extensoes = Counter()
    total_arquivos = 0
    
    for root, dirs, files in os.walk(caminho_raiz):
        for file in files:
            extensao = os.path.splitext(file)[1].lower()
            if extensao == ".html":
                continue
            if not extensao:
                extensao = ".sem_extensao"
            
            total_arquivos += 1
            dict_extensoes[extensao] += 1
    
    return total_arquivos, dict_extensoes

def agrupar_top5(dict_extensoes):
    extensoes_ordenadas = sorted(dict_extensoes.items(), key=lambda x: x[1], reverse=True)
    if len(extensoes_ordenadas) <= 5:
        return dict_extensoes
    
    top5 = extensoes_ordenadas[:5]
    resto = extensoes_ordenadas[5:]
    soma_outros = sum(item[1] for item in resto)
    
    top5_dict = {ext: qtd for ext, qtd in top5}
    top5_dict["Outros"] = soma_outros
    
    return top5_dict

def plotar_grafico_barras_todas(dict_extensoes):
    """
    Cria e mostra um gráfico de barras com **todas** as extensões encontradas,
    escapando '$' para evitar erro de parse no Matplotlib.
    """
    if not dict_extensoes:
        print("Nenhuma extensão encontrada.")
        return
    
    # Ordena as extensões por contagem decrescente
    extensoes_ordenadas = sorted(dict_extensoes.items(), key=lambda x: x[1], reverse=True)
    
    # Escapa o caractere '$' para evitar que Matplotlib interprete como LaTeX
    labels = [ext[0].replace('$', r'\$') for ext in extensoes_ordenadas]
    valores = [ext[1] for ext in extensoes_ordenadas]
    
    plt.figure(figsize=(10, 6))
    x_positions = range(len(labels))
    
    plt.bar(x_positions, valores, color='steelblue')
    plt.xlabel("Extensões")
    plt.ylabel("Quantidade de Arquivos")
    plt.title("Todas as Extensões Encontradas")
    
    # Usa as labels escapadas no eixo X
    plt.xticks(x_positions, labels, rotation=45, ha='right')
    plt.tight_layout()
    plt.show()

def plotar_grafico_pizza_top5(dict_extensoes_top5):
    if not dict_extensoes_top5:
        print("Nenhuma extensão para exibir no gráfico de pizza.")
        return
    
    extensoes = list(dict_extensoes_top5.keys())
    # Escapa '$' nas extensões também no pizza, se houver
    extensoes_escapadas = [e.replace('$', r'\$') for e in extensoes]
    quantidades = list(dict_extensoes_top5.values())
    
    plt.figure(figsize=(8, 6))
    wedges, _, autotexts = plt.pie(
        quantidades,
        autopct='%1.1f%%',
        startangle=140
    )
    
    plt.legend(
        wedges,
        extensoes_escapadas,  # usa extensões escapadas
        title="Extensões",
        loc="center left",
        bbox_to_anchor=(1, 0.5)
    )
    
    plt.title("Top 5 Extensões + 'Outros'")
    plt.tight_layout()
    plt.show()

def main():
    caminho_raiz = input("Digite o caminho da pasta raiz: ").strip()
    
    total_arquivos, dict_extensoes = coletar_arquivos_e_extensoes(caminho_raiz)
    dict_top5 = agrupar_top5(dict_extensoes)
    
    print(f"\nTotal de arquivos encontrados (excluindo .html): {total_arquivos}")
    print("\nTodas as extensões e suas quantidades:")
    for ext, qtd in sorted(dict_extensoes.items(), key=lambda x: x[1], reverse=True):
        print(f"{ext}: {qtd}")
    
    # Gráfico de barras (todas)
    plotar_grafico_barras_todas(dict_extensoes)
    # Gráfico de pizza (top5 + 'Outros')
    plotar_grafico_pizza_top5(dict_top5)
    
    # Relatório
    nome_arquivo_relatorio = "relatorio_extensoes.txt"
    with open(nome_arquivo_relatorio, "w", encoding="utf-8") as f:
        f.write(f"Total de arquivos encontrados (excluindo .html): {total_arquivos}\n")
        f.write("-------------------------------------------------\n")
        f.write("Quantidade de arquivos por extensão:\n\n")
        
        extensoes_ordenadas = sorted(dict_extensoes.items(), key=lambda x: x[1], reverse=True)
        for ext, qtd in extensoes_ordenadas:
            f.write(f"{ext}: {qtd}\n")
    
    print(f"\nRelatório salvo em: {nome_arquivo_relatorio}")

if __name__ == "__main__":
    main()
