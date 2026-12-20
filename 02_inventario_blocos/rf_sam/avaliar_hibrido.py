# Compara RF (r6b) x RF sem filtro de altura x hibrido RF+SAM em parcelas revisadas que o RF nao viu no treino.
import json, importlib.util, numpy as np
from osgeo import ogr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
spec = importlib.util.spec_from_file_location('h', B + 'sam_hibrido.py'); H = importlib.util.module_from_spec(spec); spec.loader.exec_module(H); M = H.M
TESTE_TODOS = [1, 3, 10, 21, 23, 39, 43, 56, 58, 60, 62, 78, 80, 82, 90, 92, 94, 101, 103, 110, 112, 120, 131]
AVAL = [1, 3, 10, 21, 39, 56, 60, 80, 94, 103, 112, 131]
M.log('=== AVALIACAO HIBRIDO ===')
ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos')
geo = {}
for f in par:
    k = f.GetField('parcela')
    if k in AVAL: geo[k] = f.GetGeometryRef().Clone() if k not in geo else geo[k].Union(f.GetGeometryRef())
ver, bsol = {}, {}
for k in AVAL:
    bl.SetAttributeFilter(f"parcela = {k} AND tipo = 'bloco'"); ver[k] = [f.GetGeometryRef().Clone() for f in bl if f.GetGeometryRef().GetArea() >= 0.3]
    bl.SetAttributeFilter(f"parcela = {k} AND tipo = 'blocos_solo'"); bsol[k] = [f.GetGeometryRef().Buffer(0.5) for f in bl]
ds = None
rf = M.treinar_revisao(excluir=tuple(TESTE_TODOS), salvar=False)
def ov(a, lst): return any(a.Intersects(b) and a.Intersection(b).GetArea() > 0.3 * min(a.GetArea(), b.GetArea()) for b in lst)
def ler(p, filtro=lambda f: True):
    t = ogr.Open(p); out = []
    for f in t.GetLayer(0):
        if filtro(f): out.append(f.GetGeometryRef().Clone())
    return out
def avaliar(pred):
    P = tp = V = ach = 0; Vg = Ag = 0
    for k in AVAL:
        g = geo[k]; pk = [x for x in pred[k] if x.Centroid().Within(g) and not any(x.Centroid().Within(b) for b in bsol[k])]
        P += len(pk); tp += sum(ov(x, ver[k]) for x in pk); V += len(ver[k]); hits = [ov(v, pk) for v in ver[k]]; ach += sum(hits)
        Vg += sum(1 for v in ver[k] if v.GetArea() >= 1); Ag += sum(h for v, h in zip(ver[k], hits) if v.GetArea() >= 1)
    pr = tp / max(1, P); rc = ach / max(1, V)
    return dict(previstos=P, certos=tp, verdade=V, achados=ach, precisao=round(pr, 3), revocacao=round(rc, 3), f1=round(2 * pr * rc / max(1e-9, pr + rc), 3), revocacao_maiores_1m2=round(Ag / max(1, Vg), 3))
A, A0, Hm = {}, {}, {}
for k in AVAL:
    xmin, xmax, ymin, ymax = geo[k].GetEnvelope(); bb = (xmin - 2, ymin - 2, xmax + 2, ymax + 2)
    M.prever(f'_avA_{k}', bb, 0.6, 0.4, area_min=0.3, altura_min=0.25, rf=rf); A[k] = ler(B + f'_avA_{k}.gpkg')
    M.prever(f'_avA0_{k}', bb, 0.6, 0.4, area_min=0.3, altura_min=0.0, rf=rf); A0[k] = ler(B + f'_avA0_{k}.gpkg')
    H.hibrido(f'_avH_{k}', bb, rf)
    t = ogr.Open(B + f'_avH_{k}.gpkg'); Hm[k] = [(f.GetGeometryRef().Clone(), f.GetField('prob_media'), f.GetField('contraste'), f.GetField('exg'), f.GetField('fonte')) for f in t.GetLayer(0)]; t = None
res = {'RF atual (altura>=0,25)': avaliar(A), 'RF sem filtro de altura': avaliar(A0)}
for th in (0.1, 0.2, 0.3, 0.4, 0.5):
    res[f'RF+SAM prob>={th}'] = avaliar({k: [g for g, pm, c, e, s in Hm[k] if pm >= th] for k in AVAL})
for th in (0.1, 0.2, 0.3):
    res[f'RF+SAM prob>={th} ou escuro'] = avaliar({k: [g for g, pm, c, e, s in Hm[k] if pm >= th or (c >= 30 and e < 0.03)] for k in AVAL})
for k, v in res.items(): M.log('AVAL', k, v)
json.dump(res, open(B + 'avaliacao_hibrido.json', 'w'), indent=1)
M.log('FIM AVALIACAO')
