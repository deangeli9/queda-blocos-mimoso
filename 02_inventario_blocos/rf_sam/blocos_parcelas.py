# -*- coding: utf-8 -*-
"""Roda o modelo nas parcelas de talus e grava os blocos detectados na camada 'blocos' de revisao_blocos.gpkg.
Uso: python blocos_parcelas.py <modelo.py> [pendentes|todas]
So reescreve blocos de parcelas com status 'pendente' (as revisadas pelo autor nunca sao tocadas)."""
import sys, os, importlib.util
from osgeo import ogr, osr

B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
spec = importlib.util.spec_from_file_location('modelo', B + sys.argv[1]); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
GP = B + 'revisao_blocos.gpkg'
ds = ogr.Open(GP, 1)
par = ds.GetLayerByName('parcelas')
srs = par.GetSpatialRef()
bl = ds.GetLayerByName('blocos')
if bl is None:
    bl = ds.CreateLayer('blocos', srs, ogr.wkbMultiPolygon)
    for n, t in (('parcela', ogr.OFTInteger), ('origem', ogr.OFTString), ('area_m2', ogr.OFTReal), ('eixo_maior', ogr.OFTReal),
                 ('eixo_menor', ogr.OFTReal), ('altura_max', ogr.OFTReal), ('altura_p90', ogr.OFTReal), ('prob_media', ogr.OFTReal), ('obs', ogr.OFTString)):
        bl.CreateField(ogr.FieldDefn(n, t))
todas = len(sys.argv) > 2 and sys.argv[2] == 'todas'
SETOR = sys.argv[3] if len(sys.argv) > 3 else None
bl.SetAttributeFilter("origem = 'manual'"); em_revisao = {f.GetField('parcela') for f in bl}; bl.SetAttributeFilter(None)
alvo = []
for f in par:
    if f.GetField('parcela') in em_revisao and not todas: continue
    if todas or ((f.GetField('status') or 'pendente') == 'pendente' and (SETOR is None or f.GetField('setor') == SETOR)):
        alvo.append((f.GetField('parcela'), f.GetGeometryRef().Clone()))
M.log('parcelas a processar:', len(alvo))
for k, (pid, g) in enumerate(alvo, 1):
    bl.SetAttributeFilter(f"parcela = {pid} AND origem = 'modelo' AND (conferido IS NULL OR conferido = 0)")
    for f in list(bl): bl.DeleteFeature(f.GetFID())
    bl.SetAttributeFilter(None)
    xmin, xmax, ymin, ymax = g.GetEnvelope()
    nome = f'_tmp_parcela'
    M.prever(nome, (xmin - 2, ymin - 2, xmax + 2, ymax + 2))
    t = ogr.Open(B + nome + '.gpkg'); tl = t.GetLayer(0); n = 0
    for f in tl:
        gg = f.GetGeometryRef()
        if not gg.Centroid().Within(g): continue
        nf = ogr.Feature(bl.GetLayerDefn()); nf.SetGeometry(ogr.ForceToMultiPolygon(gg.Clone()))
        nf.SetField('parcela', pid); nf.SetField('origem', 'modelo')
        if bl.GetLayerDefn().GetFieldIndex('conferido') >= 0: nf.SetField('conferido', 0)
        if bl.GetLayerDefn().GetFieldIndex('tipo') >= 0: nf.SetField('tipo', 'bloco')
        for c in ('area_m2', 'eixo_maior', 'eixo_menor', 'altura_max', 'altura_p90', 'prob_media'): nf.SetField(c, f.GetField(c))
        bl.CreateFeature(nf); n += 1
    t = None
    M.log(f'parcela {pid} ({k}/{len(alvo)}): {n} blocos')
ds = None
for e in ('.gpkg', '_prob.tif'):
    try: os.remove(B + '_tmp_parcela' + e)
    except OSError: pass
M.log('FIM parcelas')
