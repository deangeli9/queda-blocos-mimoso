# -*- coding: utf-8 -*-
"""Unidades de terreno v2 para o Rockyfor3D (soiltype e rugosidade), a partir de:
 - terrain (rf3d_vector_templates_mimoso.gpkg): unidades mapeadas, soiltype e rugosidade por regra (Dorren, 2026)
 - inventario (revisao_blocos.gpkg): blocos, laje, afloramento, blocos_solo, matacoes aflorados, e parcelas de 80 m
Soiltype: o inventario sobrepoe o mapa de unidades (blocos_solo=4, laje=5, afloramento=6, matacao aflorado=6),
          so onde a unidade original e 1 a 6. Fora disso o soiltype original fica.
Rugosidade: na Area Topo, cada unidade e dividida pelas parcelas de 80 m. Em cada pedaco, a altura dos obstaculos e
          a altura exposta (h_exp) dos blocos da subclasse bloco, ponderada pela area coberta, e zero no restante.
          A distribuicao e dividida em 70% (parte mais baixa), 20% e 10% (parte mais alta) da area, e o valor de cada
          classe e a altura media naquela faixa (MOH medio, Dorren 2026), arredondada para o valor mais proximo do Anexo II.
          O valor final e o maior entre o calculado e o valor ja atribuido a unidade (regra do manual ou estimativa de campo),
          porque o inventario so registra blocos a partir de cerca de 0,5 m e nao ve o material mais fino.
          Fora da Area Topo a rugosidade por regra nao muda."""
import numpy as np
from qgis.core import QgsVectorLayer, QgsGeometry, QgsFeature, QgsField, QgsFields, QgsVectorFileWriter, QgsCoordinateReferenceSystem, QgsWkbTypes, QgsProject
from qgis.PyQt.QtCore import QVariant
R = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'
TER = R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_vector_templates_mimoso.gpkg|layername=terrain'
INV = R + '09_raster/MDT/BLOCOS/revisao_blocos.gpkg'
OUT = R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_terreno_v2.gpkg'
AII = [0, .05, .08, .1, .15, .2, .25, .3, .35, .4, .5, .6, .7, .8, .9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10]
def anexo2(v): return min(AII, key=lambda a: abs(a - v))
T = QgsVectorLayer(TER, 't', 'ogr'); B = QgsVectorLayer(INV + '|layername=blocos', 'b', 'ogr'); Pa = QgsVectorLayer(INV + '|layername=parcelas', 'p', 'ogr')
def uni(expr): return QgsGeometry.unaryUnion([f.geometry().makeValid() for f in B.getFeatures(expr)])
from qgis.core import QgsFeatureRequest as Q
camadas = [(uni(Q().setFilterExpression("tipo='blocos_solo'")), 4, 'blocos_solo'), (uni(Q().setFilterExpression("tipo='laje'")), 5, 'laje'),
           (uni(Q().setFilterExpression("tipo='afloramento'")), 6, 'afloramento'), (uni(Q().setFilterExpression("subclasse='matacao'")), 6, 'matacao')]
# rugosidade de partida das areas reclassificadas pelo inventario: valores ja usados no mapa de unidades para a mesma classe
REGRA = {4: (0.05, 0.15, 0.3), 5: (0.0, 0.05, 0.1), 6: (0.0, 0.0, 0.05)}
pecas = [(f.geometry().makeValid(), int(f['SOILTYPE']), (f['RG70'], f['RG20'], f['RG10']), 'unidade') for f in T.getFeatures()]
for G, s, nome in camadas:
    novo = []
    for g, s0, rg, org in pecas:
        if s0 in (1, 2, 3, 4, 5, 6) and g.intersects(G):
            a = g.difference(G); b = g.intersection(G)
            if not a.isEmpty() and a.area() > 0.01: novo.append((a, s0, rg, org))
            if not b.isEmpty() and b.area() > 0.01: novo.append((b, s, REGRA[s], 'inventario:' + nome))
        else: novo.append((g, s0, rg, org))
    pecas = novo
par = [(f['parcela'], f.geometry()) for f in Pa.getFeatures()]
topo = QgsGeometry.unaryUnion([g for _, g in par])
blocos = [(f.geometry(), float(f['h_exp'])) for f in B.getFeatures(Q().setFilterExpression("tipo='bloco' AND subclasse='bloco' AND h_exp IS NOT NULL"))]
from qgis.core import QgsSpatialIndex
idx = QgsSpatialIndex()
for i, (g, h) in enumerate(blocos):
    ft = QgsFeature(i); ft.setGeometry(g); idx.addFeature(ft)
def rug(g):
    A = g.area(); hs = []; ws = []
    for i in idx.intersects(g.boundingBox()):
        bg, h = blocos[i]
        if bg.intersects(g):
            a = bg.intersection(g).area()
            if a > 0: hs.append(max(h, 0)); ws.append(a)
    cob = sum(ws)
    hs = [0.0] + hs; ws = [max(A - cob, 0)] + ws
    o = np.argsort(hs); h = np.array(hs)[o]; w = np.array(ws)[o] / max(sum(ws), 1e-9); c0 = np.r_[0, np.cumsum(w)[:-1]]; c1 = np.cumsum(w)
    def media(lo, hi):
        ov = np.clip(np.minimum(c1, hi) - np.maximum(c0, lo), 0, None)
        return float((h * ov).sum() / ov.sum()) if ov.sum() > 0 else 0.0
    return [anexo2(media(0, .7)), anexo2(media(.7, .9)), anexo2(media(.9, 1))], len(hs) - 1, 100 * cob / A if A > 0 else 0
campos = QgsFields()
for n, t in (('SOILTYPE', QVariant.Int), ('RG70', QVariant.Double), ('RG20', QVariant.Double), ('RG10', QVariant.Double), ('orig_soil', QVariant.String),
             ('orig_rg', QVariant.String), ('parcela', QVariant.Int), ('n_blocos', QVariant.Int), ('cob_pct', QVariant.Double), ('area_m2', QVariant.Double)):
    campos.append(QgsField(n, t))
opt = QgsVectorFileWriter.SaveVectorOptions(); opt.driverName = 'GPKG'; opt.layerName = 'terreno'
w = QgsVectorFileWriter.create(OUT, campos, QgsWkbTypes.MultiPolygon, QgsCoordinateReferenceSystem('EPSG:31984'), QgsProject.instance().transformContext(), opt)
n = 0; resumo = []
for g, s, rg, org in pecas:
    partes = []
    if g.intersects(topo):
        for pid, pg in par:
            if g.intersects(pg):
                x = g.intersection(pg)
                if not x.isEmpty() and x.area() > 0.01: partes.append((x, pid))
        fora = g.difference(topo)
        if not fora.isEmpty() and fora.area() > 0.01: partes.append((fora, None))
    else: partes = [(g, None)]
    for x, pid in partes:
        f = QgsFeature(campos); x.convertToMultiType(); f.setGeometry(x)
        base = [float(v) for v in rg]
        if pid is None or s in (0, 7):
            val = base; orr = 'regra'; nb = None; cob = None
        else:
            calc, nb, cob = rug(x)
            val = [max(a, b) for a, b in zip(base, calc)]; orr = 'inventario' if val != base else 'regra'
        f.setAttributes([s, val[0], val[1], val[2], org, orr, pid, nb, None if cob is None else round(cob, 1), round(x.area(), 1)])
        w.addFeature(f); n += 1; resumo.append((s, x.area(), val, orr))
del w
print('unidades gravadas:', n)
