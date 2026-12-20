# RF (r6) + SAM nas parcelas pendentes. Limiar prob RF >= 0,2 (melhor equilibrio no gabarito completo da 116).
# Parcela pendente sem nada desenhado a mao: troca os candidatos do modelo nao conferidos pelos do RF+SAM.
# Parcela pendente com desenho a mao (em revisao): so acrescenta o que nao encosta em nada existente.
import os, sys, time, importlib.util, pickle
from osgeo import ogr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
LIM = 0.2
spec = importlib.util.spec_from_file_location('h', B + 'sam_hibrido.py'); H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H); M = H.M
rf = pickle.load(open(B + 'rf3_blocos.pkl', 'rb'))
ds = ogr.Open(B + 'revisao_blocos.gpkg', 1); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos')
bl.SetAttributeFilter("origem = 'manual'"); em = {f.GetField('parcela') for f in bl}; bl.SetAttributeFilter(None)
alvo = {}
for f in par:
    if (f.GetField('status') or 'pendente') == 'pendente':
        k = f.GetField('parcela'); g = f.GetGeometryRef().Clone(); alvo[k] = g if k not in alvo else alvo[k].Union(g)
ds = None
M.log('=== RF+SAM pendentes ===', len(alvo), 'parcelas; em revisao:', sorted(k for k in alvo if k in em))
t0 = time.time()
for n, (pid, g) in enumerate(sorted(alvo.items()), 1):
    xmin, xmax, ymin, ymax = g.GetEnvelope()
    H.hibrido('_sam_tmp', (xmin - 2, ymin - 2, xmax + 2, ymax + 2), rf)
    ds = ogr.Open(B + 'revisao_blocos.gpkg', 1); bl = ds.GetLayerByName('blocos')
    if pid not in em:
        bl.SetAttributeFilter(f"parcela = {pid} AND origem = 'modelo' AND (conferido IS NULL OR conferido = 0)")
        for f in list(bl): bl.DeleteFeature(f.GetFID())
        bl.SetAttributeFilter(None)
    bl.SetSpatialFilterRect(xmin - 3, ymin - 3, xmax + 3, ymax + 3); ex = [f.GetGeometryRef().Clone() for f in bl]; bl.SetSpatialFilter(None)
    t = ogr.Open(B + '_sam_tmp.gpkg'); k = 0
    for f in t.GetLayer(0):
        gg = f.GetGeometryRef()
        if f.GetField('prob_media') < LIM or not gg.PointOnSurface().Within(g): continue
        if any(gg.Intersects(e) and gg.Intersection(e).GetArea() > 0.3 * min(gg.GetArea(), e.GetArea()) for e in ex): continue
        nf = ogr.Feature(bl.GetLayerDefn()); nf.SetGeometry(ogr.ForceToMultiPolygon(gg.Clone()))
        nf.SetField('parcela', pid); nf.SetField('origem', 'modelo'); nf.SetField('tipo', 'bloco'); nf.SetField('conferido', 0)
        nf.SetField('area_m2', f.GetField('area_m2')); nf.SetField('prob_media', f.GetField('prob_media')); nf.SetField('obs', 'RF+SAM')
        bl.CreateFeature(nf); k += 1
    t = None; ds = None
    M.log(f'parcela {pid} ({n}/{len(alvo)}): {k} blocos RF+SAM' + (' (so acrescentados)' if pid in em else '') + f'  [{(time.time()-t0)/60:.0f} min]')
ds = ogr.Open(B + 'revisao_blocos.gpkg', 1)
if ds.GetLayerByName('blocos_modelo_sam1'): ds.DeleteLayer('blocos_modelo_sam1')
src = ds.GetLayerByName('blocos'); src.SetAttributeFilter("origem = 'modelo' AND (conferido IS NULL OR conferido = 0)")
ds.CopyLayer(src, 'blocos_modelo_sam1'); ds = None
for e in ('.gpkg', '_prob.tif', '_rf.gpkg', '_rf_prob.tif'):
    try: os.remove(B + '_sam_tmp' + e)
    except OSError: pass
M.log('FIM RF+SAM pendentes')
