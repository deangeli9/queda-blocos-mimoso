# -*- coding: utf-8 -*-
"""Generalizacao das unidades de terreno (v4 -> v5), mesma regra do mapa de unidades: partes com menos de 200 m2
(50 celulas de 2 m) sao incorporadas a vizinha com maior limite em comum (QGIS, Eliminar poligonos selecionados, modo
maior limite comum). Depois, partes vizinhas com os mesmos atributos sao dissolvidas. Os campos de apoio sao recalculados."""
import numpy as np, processing
from qgis.core import *
from qgis.PyQt.QtCore import QVariant
D = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/'
INV = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/revisao_blocos.gpkg'
src = QgsVectorLayer(D + 'rf3d_terreno_v4.gpkg|layername=terreno', 's', 'ogr')
sp = QgsVectorLayer('Polygon?crs=EPSG:31984', 'sp', 'memory'); pr = sp.dataProvider(); pr.addAttributes([f for f in src.fields().toList() if f.name() != 'fid']); sp.updateFields()
names = [f.name() for f in sp.fields()]; fs = []
for f in src.getFeatures():
    for part in f.geometry().makeValid().asGeometryCollection():
        if part.type() == QgsWkbTypes.PolygonGeometry and part.area() > 0.01:
            nf = QgsFeature(sp.fields()); nf.setGeometry(part); nf.setAttributes([f[n] for n in names]); fs.append(nf)
pr.addFeatures(fs)
for it in range(10):
    if not any(f.geometry().area() < 200 for f in sp.getFeatures()): break
    sp.selectByExpression('$area < 200')
    sp = processing.run('qgis:eliminateselectedpolygons', {'INPUT': sp, 'MODE': 2, 'OUTPUT': 'memory:'})['OUTPUT']
ds = processing.run('native:dissolve', {'INPUT': sp, 'FIELD': ['SOILTYPE', 'RG70', 'RG20', 'RG10', 'unidade', 'origem', 'obs'], 'SEPARATE_DISJOINT': True, 'OUTPUT': 'memory:'})['OUTPUT']
B = QgsVectorLayer(INV + '|layername=blocos', 'b', 'ogr')
AII = [0, .05, .08, .1, .15, .2, .25, .3, .35, .4, .5, .6, .7, .8, .9, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 2, 2.5, 3, 4, 5, 6, 7, 8, 9, 10]; anexo2 = lambda v: min(AII, key=lambda a: abs(a - v))
blocos = [(f.geometry(), float(f['h_exp'])) for f in B.getFeatures(QgsFeatureRequest().setFilterExpression("subclasse='bloco' AND h_exp IS NOT NULL"))]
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
for n, t in (('SOILTYPE', QVariant.Int), ('RG70', QVariant.Double), ('RG20', QVariant.Double), ('RG10', QVariant.Double), ('unidade', QVariant.String), ('origem', QVariant.String),
             ('n_blocos', QVariant.Int), ('cob_pct', QVariant.Double), ('rg70_inv', QVariant.Double), ('rg20_inv', QVariant.Double), ('rg10_inv', QVariant.Double), ('area_m2', QVariant.Double), ('obs', QVariant.String)):
    campos.append(QgsField(n, t))
opt = QgsVectorFileWriter.SaveVectorOptions(); opt.driverName = 'GPKG'; opt.layerName = 'terreno'
w = QgsVectorFileWriter.create(D + 'rf3d_terreno_v5.gpkg', campos, QgsWkbTypes.MultiPolygon, QgsCoordinateReferenceSystem('EPSG:31984'), QgsProject.instance().transformContext(), opt)
RES = {}
for f in ds.getFeatures():
    g = f.geometry(); g.convertToMultiType(); s = int(f['SOILTYPE'])
    inv, nb, cob = rug(g) if s not in (0, 7) else ([None] * 3, None, None)
    nf = QgsFeature(campos); nf.setGeometry(g)
    nf.setAttributes([s, f['RG70'], f['RG20'], f['RG10'], f['unidade'], f['origem'], nb, None if cob is None else round(cob, 1), inv[0], inv[1], inv[2], round(g.area(), 1), f['obs']])
    w.addFeature(nf); RES[s] = RES.get(s, 0) + g.area()
del w
print('unidades:', ds.featureCount(), {k: round(a / 1e4, 2) for k, a in sorted(RES.items())})
