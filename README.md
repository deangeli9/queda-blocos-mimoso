# Modelagem do alcance de blocos rochosos em Mimoso do Sul (ES)

Scripts usados na dissertação de mestrado *Avaliação de modelagem computacional como ferramenta de análise do alcance de movimentação de blocos em áreas de risco* (Programa de Pós-Graduação em Geografia, Universidade Federal do Espírito Santo, 2026), de Arthur David De Angeli.

O repositório reúne o fluxo de preparação dos dados de entrada do Rockyfor3D a partir de aerolevantamento com drone: integração do MDT, inventário semiautomático de blocos, atributos dos blocos e zonas-fonte, parametrização do terreno, geração dos rasters do Rockyfor3D, testes de sensibilidade e caracterização das fraturas.

## Estrutura

| Pasta | Conteúdo | Seção da dissertação |
|---|---|---|
| `01_mdt_integracao` | Integração dos MDT da Área Topo e da Área Base | 4.4 |
| `02_inventario_blocos/rf_sam` | Parcelas, Random Forest, modelo híbrido com SAM e avaliação | 4.5.3 e Apêndice D |
| `02_inventario_blocos/yolo` | Dataset, treino, predição e avaliação do YOLO11 (segmentação) | 4.5.3 e Apêndice D |
| `03_atributos_e_fontes` | Medidas dos blocos, matacões no MDT e zonas-fonte de referência | 4.5.3 e Apêndice D |
| `04_terreno_rockyfor3d` | Unidades de terreno (soiltype) e rugosidade | 4.5.1 e 4.5.2 |
| `05_rockyfor3d` | Geração dos rasters de entrada, fila de simulações e análise de convergência | 4.6 |
| `06_fraturas` | Ajuste dos planos de fratura e mapas | 4.5.3 e Apêndice E |

## Ambiente

QGIS 3.44.15, GDAL 3.13.3, NumPy 2.4.6, scikit-learn, PyTorch 2.11.0, Ultralytics 8.4.228, modelo SAM ViT-B, Rockyfor3D 6.2.3 (linha de comando), Windows, placa gráfica RTX 3070 Ti de 8 GB.

## Observações

- Os scripts estão na forma em que foram executados. Os caminhos absolutos (`C:/Users/Arthur/Desktop/Mestrado/...`) seguem a estrutura de pastas do autor. Para reexecutar, substitua esse prefixo pela pasta local equivalente.
- Os dados (ortofoto, MDS, MDT, inventário) e os pesos dos modelos treinados não estão neste repositório por causa do tamanho.
- O modelo SAM ViT-B (`sam_vit_b.pth`) e os pesos-base do YOLO11 são distribuídos pelos respectivos autores (Meta AI e Ultralytics).
- O Rockyfor3D é software de terceiros (Nature Analytics) e não está incluído.

## Citação

DOI: https://doi.org/10.5281/zenodo.25464979

## Licença

MIT (ver `LICENSE`).
