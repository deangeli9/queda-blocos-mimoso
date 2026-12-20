# -*- coding: utf-8 -*-
"""Unidades de terreno v4 para o Rockyfor3D (base para edicao manual).
Soiltype: unidades do mapa original (terrain), refinadas pelo inventario: blocos_solo=4, laje=5, afloramento=6, matacao aflorado=6
          (so onde a unidade original e 1 a 6). Pecas da mesma classe dentro da mesma unidade original ficam num so registro.
Na Area Topo, pecas originais das classes 5 e 6 sem rocha no inventario viram classe 2 (solo raso sobre rocha).
Rugosidade (RG70, RG20, RG10): valores padrao da unidade (Tabela 5 da dissertacao, Dorren 2026). Pecas reclassificadas pelo
          inventario recebem o valor padrao da nova classe.
Campos de apoio (nao usados na simulacao): n_blocos, cob_pct e rg70_inv/rg20_inv/rg10_inv, a rugosidade que resultaria da altura
          exposta dos blocos da subclasse bloco ponderada pela area (faixas de 70, 20 e 10% da area, media da faixa, Anexo II)."""
import numpy as np
from qgis.core import (QgsVectorLayer, QgsGeometry, QgsFeature, QgsField, QgsFields, QgsVectorFileWriter, QgsCoordinateReferenceSystem,
                       QgsWkbTypes, QgsProject, QgsSpatialIndex, QgsFeatureRequest as Q)
from qgis.PyQt.QtCore import QVariant
R = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'
TER = R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_vector_templates_mimoso.gpkg|layername=terrain'
INV = R + '09_raster/MDT/BLOCOS/revisao_blocos.gpkg'
OUT = R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_terreno_v4.gpkg'
AII = [0, .05, .08, .1, .15, .2, .25, .3, .35, .4, .5, .6, .7, .8, .9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10]
anexo2 = lambda v: min(AII, key=lambda a: abs(a - v))
REGRA = {4: (0.05, 0.15, 0.3), 5: (0.0, 0.05, 0.1), 6: (0.0, 0.0, 0.05)}
NOME = {0: 'canal fluvial', 1: 'pastagem e vegetacao sobre solo espesso', 2: 'solo raso junto a afloramento', 3: 'estrada de terra e solo exposto',
        4: 'talus', 5: 'rocha com cobertura delgada', 6: 'escarpa, afloramento e matacao', 7: 'area urbana'}
T = QgsVectorLayer(TER, 't', 'ogr'); B = QgsVectorLayer(INV + '|layername=blocos', 'b', 'ogr')
uni = lambda e: QgsGeometry.unaryUnion([f.geometry().makeValid() for f in B.getFeatures(Q().setFilterExpression(e))])
camadas = [(uni("tipo='blocos_solo'"), 4, 'blocos_solo'), (uni("tipo='laje'"), 5, 'laje'), (uni("tipo='afloramento'"), 6, 'afloramento'), (uni("subclasse='matacao'"), 6, 'matacao')]
pecas = [(f.id(), f.geometry().makeValid(), int(f['SOILTYPE']), (f['RG70'], f['RG20'], f['RG10']), 'mapa de unidades') for f in T.getFeatures()]
for G, s, nome in camadas:
    novo = []
    for u, g, s0, rg, org in pecas:
        if s0 in (1, 2, 3, 4, 5, 6) and g.intersects(G):
            a = g.difference(G); b = g.intersection(G)
            if not a.isEmpty() and a.area() > 0.01: novo.append((u, a, s0, rg, org))
            if not b.isEmpty() and b.area() > 0.01: novo.append((u, b, s, REGRA[s], 'inventario: ' + nome))
        else: novo.append((u, g, s0, rg, org))
    pecas = novo
# Na Area Topo o inventario foi feito parcela a parcela e registra toda a rocha visivel. Ali, as classes 5 e 6 passam a vir so do
# inventario: as pecas do mapa original nas classes 5 e 6 que o inventario nao marcou como rocha viram classe 2 (solo raso sobre rocha).
Pa = QgsVectorLayer(INV + '|layername=parcelas', 'p', 'ogr'); topo = QgsGeometry.unaryUnion([f.geometry() for f in Pa.getFeatures()])
novo = []
for u, g, s0, rg, org in pecas:
    if s0 in (5, 6) and org == 'mapa de unidades' and g.intersects(topo):
        a = g.difference(topo); b = g.intersection(topo)
        if not a.isEmpty() and a.area() > 0.01: novo.append((u, a, s0, rg, org))
        if not b.isEmpty() and b.area() > 0.01: novo.append((u, b, 2, (0.0, 0.05, 0.1), 'mapa de unidades, sem rocha no inventario'))
    else: novo.append((u, g, s0, rg, org))
pecas = novo
grupo = {}
for u, g, s, rg, org in pecas:
    k = (u, s, org); grupo[k] = (grupo[k][0].combine(g), s, rg, org) if k in grupo else (g, s, rg, org)
blocos = [(f.geometry(), float(f['h_exp'])) for f in B.getFeatures(Q().setFilterExpression("subclasse='bloco' AND h_exp IS NOT NULL"))]
idx = QgsSpatialIndex()
for i, (g, h) in enumerate(blocos):
    ft = QgsFeature(i); ft.setGeometry(g); idx.addFeature(ft)
def rug(g):
    A = g.area(); hs = [0.0]; ws = [0.0]
    for i in idx.intersects(g.boundingBox()):
        bg, h = blocos[i]
        if bg.intersects(g):
            a = bg.intersection(g).area()
            if a > 0: hs.append(max(h, 0)); ws.append(a)
    cob = sum(ws); ws[0] = max(A - cob, 0)
    o = np.argsort(hs); h = np.array(hs)[o]; w = np.array(ws)[o] / max(sum(ws), 1e-9); c0 = np.r_[0, np.cumsum(w)[:-1]]; c1 = np.cumsum(w)
    def m(lo, hi):
        ov = np.clip(np.minimum(c1, hi) - np.maximum(c0, lo), 0, None); return float((h * ov).sum() / ov.sum()) if ov.sum() > 0 else 0.0
    return [anexo2(m(0, .7)), anexo2(m(.7, .9)), anexo2(m(.9, 1))], len(hs) - 1, 100 * cob / A if A else 0
campos = QgsFields()
for n, t in (('SOILTYPE', QVariant.Int), ('RG70', QVariant.Double), ('RG20', QVariant.Double), ('RG10', QVariant.Double), ('unidade', QVariant.String),
             ('origem', QVariant.String), ('n_blocos', QVariant.Int), ('cob_pct', QVariant.Double), ('rg70_inv', QVariant.Double),
             ('rg20_inv', QVariant.Double), ('rg10_inv', QVariant.Double), ('area_m2', QVariant.Double), ('obs', QVariant.String)):
    campos.append(QgsField(n, t))
opt = QgsVectorFileWriter.SaveVectorOptions(); opt.driverName = 'GPKG'; opt.layerName = 'terreno'
w = QgsVectorFileWriter.create(OUT, campos, QgsWkbTypes.MultiPolygon, QgsCoordinateReferenceSystem('EPSG:31984'), QgsProject.instance().transformContext(), opt)
n = 0
for (u, s, org), (g, s, rg, org) in grupo.items():
    f = QgsFeature(campos); g.convertToMultiType(); f.setGeometry(g)
    inv, nb, cob = rug(g) if s not in (0, 7) else ([None] * 3, None, None)
    f.setAttributes([s, float(rg[0]), float(rg[1]), float(rg[2]), NOME[s], org, nb, None if cob is None else round(cob, 1), inv[0], inv[1], inv[2], round(g.area(), 1), None])
    w.addFeature(f); n += 1
del w
print('unidades:', n)
