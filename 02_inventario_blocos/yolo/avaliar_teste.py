# Avalia RF+SAM, YOLO (versoes) e somas em parcelas revisadas fora do treino. Duas reguas: sobreposicao >30% do menor e IoU >0,5.
import sys, json, pickle, importlib.util
from osgeo import ogr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
def main():
    teste = [int(v) for v in sys.argv[1].split(',')]; yv = sys.argv[2].split(','); rfpkl = sys.argv[3]; saida = sys.argv[4]
    sh = importlib.util.spec_from_file_location('h', B + 'sam_hibrido.py'); H = importlib.util.module_from_spec(sh); sh.loader.exec_module(H)
    sy = importlib.util.spec_from_file_location('yp', B + 'yolo/yolo_prever.py'); Y = importlib.util.module_from_spec(sy); sy.loader.exec_module(Y)
    rf = pickle.load(open(rfpkl, 'rb'))
    ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos'); geo, gold, ign = {}, {}, {}
    for f in par:
        k = f.GetField('parcela')
        if k in teste: geo[k] = f.GetGeometryRef().Clone() if k not in geo else geo[k].Union(f.GetGeometryRef())
    for k in teste:
        bl.SetAttributeFilter(f"parcela = {k} AND tipo = 'bloco'"); gold[k] = [f.GetGeometryRef().Clone() for f in bl]
        bl.SetAttributeFilter(f"parcela = {k} AND tipo IN ('blocos_solo', 'laje', 'afloramento')"); ign[k] = [f.GetGeometryRef().Buffer(0.3) for f in bl]
    ds = None
    pred = {}
    for k in teste:
        xmin, xmax, ymin, ymax = geo[k].GetEnvelope(); bb = (xmin - 2, ymin - 2, xmax + 2, ymax + 2)
        def ler(p, campo, lim):
            t = ogr.Open(p); out = [x.GetGeometryRef().Clone() for x in t.GetLayer(0) if x.GetField(campo) >= lim]; t = None
            return [g for g in out if g.PointOnSurface().Within(geo[k]) and not any(g.PointOnSurface().Within(i) for i in ign[k])]
        H.hibrido(f'yolo/_t_sam_{k}', bb, rf); pred[('RF+SAM', k)] = ler(B + f'yolo/_t_sam_{k}.gpkg', 'prob_media', 0.2)
        for v in yv:
            Y.prever(B + f'yolo/runs/segment/treinos/{v}/weights/best.pt', bb, B + f'yolo/_t_{v}_{k}.gpkg'); pred[(v, k)] = ler(B + f'yolo/_t_{v}_{k}.gpkg', 'conf', 0.05)
        print('parcela', k, 'pronta', flush=True)
    def h30(a, lst): return any(a.Intersects(b) and a.Intersection(b).GetArea() > 0.3 * min(a.GetArea(), b.GetArea()) for b in lst)
    def iou(a, b):
        if not a.Intersects(b): return 0
        i = a.Intersection(b).GetArea(); return i / (a.GetArea() + b.GetArea() - i)
    def h50(a, lst): return any(iou(a, b) > 0.5 for b in lst)
    metodos = ['RF+SAM'] + yv + [f'soma RF+SAM+{v}' for v in yv]
    for v in yv:
        for k in teste: pred[(f'soma RF+SAM+{v}', k)] = pred[('RF+SAM', k)] + [g for g in pred[(v, k)] if not h30(g, pred[('RF+SAM', k)])]
    res = {}
    for m in metodos:
        for nome, hit in (('30', h30), ('iou50', h50)):
            P = tp = V = ach = Vs = As = 0; por = {}
            for k in teste:
                p = pred[(m, k)]; g = gold[k]; t_ = sum(hit(x, g) for x in p); hh = [hit(v, p) for v in g]
                P += len(p); tp += t_; V += len(g); ach += sum(hh); Vs += sum(1 for v in g if v.GetArea() < 1); As += sum(x for x, v in zip(hh, g) if v.GetArea() < 1)
                por[k] = (len(p), t_, len(g), sum(hh))
            pr = tp / max(1, P); rc = ach / max(1, V); ha = sum(geo[k].GetArea() for k in teste) / 1e4
            res[f'{m} | {nome}'] = dict(precisao=round(pr, 3), revocacao=round(rc, 3), f1=round(2 * pr * rc / max(1e-9, pr + rc), 3), pequenos=f'{As}/{Vs}', marcados=P, blocos=V, falsos_por_ha=round((P - tp) / ha, 1), por_parcela=por)
            print('AVAL', m, nome, {x: res[f'{m} | {nome}'][x] for x in ('precisao', 'revocacao', 'f1', 'pequenos', 'marcados', 'blocos', 'falsos_por_ha')}, flush=True)
    json.dump(res, open(saida, 'w'), indent=1); print('FIM AVAL', flush=True)
if __name__ == '__main__':
    main()
