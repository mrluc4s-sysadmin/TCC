#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import re
import matplotlib.pyplot as plt
from collections import Counter

def analisar_relatorio(caminho_relatorio, score_minimo=0.70):
    padrao_linha = re.compile(
        r"^\s*-\s*Entidade:\s*([A-Za-z0-9_]+),\s*Score:\s*([\d.]+),.*Valor:"
    )
    contagem = Counter()
    
    with open(caminho_relatorio, "r", encoding="utf-8") as f:
        for linha in f:
            match = padrao_linha.match(linha.strip())
            if match:
                entidade = match.group(1)
                score_str = match.group(2)
                try:
                    score = float(score_str)
                except ValueError:
                    continue
                
                if score >= score_minimo:
                    contagem[entidade] += 1
    
    return contagem

def agrupar_slices_pequenas(contagem, min_percent=3.0):
    """
    Dado um Counter {entidade: quantidade}, agrupa todas as entidades que
    representam menos de 'min_percent'% do total na fatia 'OTHERS'.
    Retorna um novo dict.
    """
    total = sum(contagem.values())
    if total == 0:
        return contagem
    
    agrupado = {}
    others_count = 0
    
    for entidade, qtd in contagem.items():
        pct = (qtd / total) * 100
        if pct < min_percent:
            others_count += qtd
        else:
            agrupado[entidade] = qtd
    
    if others_count > 0:
        agrupado["OTHERS"] = others_count
    
    return agrupado

def plotar_grafico_pizza(contagem):
    """
    Plota um gráfico de pizza colocando a legenda ao lado e agrupando
    slices pequenas em 'OTHERS'.
    """
    if not contagem:
        print("Nenhuma entidade com score >= definido foi encontrada.")
        return
    
    # Agrupa slices que tenham menos de 3% do total
    contagem_agrupada = agrupar_slices_pequenas(contagem, min_percent=3.0)
    
    labels = list(contagem_agrupada.keys())
    sizes = list(contagem_agrupada.values())
    
    fig, ax = plt.subplots(figsize=(8, 6))
    
    # Criamos o gráfico de pizza SEM labels (usaremos a legenda)
    wedges, _, autotexts = ax.pie(
        sizes,
        autopct='%1.1f%%',
        startangle=140
    )
    
    # Criar legenda ao lado associando cada wedge ao seu label
    plt.legend(
        wedges,
        labels,
        title="Entidades",
        loc="center left",
        bbox_to_anchor=(1, 0.5)
    )
    
    ax.set_title("Distribuição de Entidades (score >= 0.70) - Gráfico de Pizza")
    
    # Ajusta o layout para não cortar a legenda
    plt.tight_layout()
    plt.show()

def plotar_grafico_barras(contagem):
    if not contagem:
        print("Nenhuma entidade com score >= definido foi encontrada.")
        return
    
    entidades = list(contagem.keys())
    valores = list(contagem.values())
    
    plt.figure(figsize=(8, 6))
    plt.bar(entidades, valores)
    plt.xlabel("Tipo de Entidade")
    plt.ylabel("Quantidade")
    plt.title("Entidades (score >= 0.70) - Gráfico de Barras")
    plt.xticks(rotation=45, ha='right')
    
    # Remove a notação científica do eixo Y
    plt.ticklabel_format(style='plain', axis='y')
    
    plt.tight_layout()
    plt.show()

def main():
    caminho_relatorio = "relatorio_presidio.txt"
    contagem = analisar_relatorio(caminho_relatorio, score_minimo=0.70)
    
    print("\nEntidades encontradas (score >= 0.70):")
    for entidade, qtd in contagem.items():
        print(f"{entidade}: {qtd}")
    
    # Gráfico de Barras
    plotar_grafico_barras(contagem)
    
    # Gráfico de Pizza (com legenda ao lado e slices pequenas agrupadas)
    plotar_grafico_pizza(contagem)

if __name__ == "__main__":
    main()

