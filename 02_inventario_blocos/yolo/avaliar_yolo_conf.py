# Compara versoes do YOLO lendo a ortofoto ECW ou TIFF nas parcelas de teste (regua 30% e IoU 0,5).
import os, sys, json, importlib.util
from osgeo import ogr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'; G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/ORTO/'
def main():
    teste = [int(v) for v in sys.argv[1].split(',')]; casos = [c.split(':') for c in sys.argv[2].split(',')]  # versao:ecw|tif
    ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos'); geo, gold, ign = {}, {}, {}
    for f in par:
        k = f.GetField('parcela')
        if k in teste: geo[k] = f.GetGeometryRef().Clone() if k not in geo else geo[k].Union(f.GetGeometryRef())
    for k in teste:
        bl.SetAttributeFilter(f"parcela = {k} AND tipo = 'bloco'"); gold[k] = [f.GetGeometryRef().Clone() for f in bl]
        bl.SetAttributeFilter(f"parcela = {k} AND tipo IN ('blocos_solo', 'laje', 'afloramento')"); ign[k] = [f.GetGeometryRef().Buffer(0.3) for f in bl]
    ds = None
    def h30(a, lst): return any(a.Intersects(b) and a.Intersection(b).GetArea() > 0.3 * min(a.GetArea(), b.GetArea()) for b in lst)
    def h50(a, lst):
        for b in lst:
            if a.Intersects(b):
                i = a.Intersection(b).GetArea()
                if i / (a.GetArea() + b.GetArea() - i) > 0.5: return True
        return False
    res = {}
    for v, fmt, CF in [(a, b, float(c)) for a, b, c in casos]:
        os.environ['ORTO_PATH'] = G + ('orto_final.tif' if fmt == 'tif' else 'ORTO.ecw')
        sy = importlib.util.spec_from_file_location('yp' + v + fmt, B + 'yolo/yolo_prever.py'); Y = importlib.util.module_from_spec(sy); sy.loader.exec_module(Y)
        pred = {}
        for k in teste:
            xmin, xmax, ymin, ymax = geo[k].GetEnvelope(); out = B + f'yolo/_e_{v}_{fmt}_{CF}_{k}.gpkg'
            Y.prever(B + f'yolo/runs/segment/treinos/{v}/weights/best.pt', (xmin - 2, ymin - 2, xmax + 2, ymax + 2), out, conf=CF)
            t = ogr.Open(out); p = [x.GetGeometryRef().Clone() for x in t.GetLayer(0) if x.GetField('conf') >= CF]; t = None
            pred[k] = [g for g in p if g.PointOnSurface().Within(geo[k]) and not any(g.PointOnSurface().Within(i) for i in ign[k])]
        ha = sum(geo[k].GetArea() for k in teste) / 1e4
        for nome, hit in (('30', h30), ('iou50', h50)):
            P = sum(len(pred[k]) for k in teste); tp = sum(sum(hit(x, gold[k]) for x in pred[k]) for k in teste)
            V = sum(len(gold[k]) for k in teste); hh = [(hit(g, pred[k]), g.GetArea() < 1) for k in teste for g in gold[k]]
            ach = sum(h for h, _ in hh); sm = sum(1 for _, s in hh if s); asm = sum(1 for h, s in hh if h and s)
            pr, rc = tp / max(1, P), ach / max(1, V)
            res[f'{v} {fmt} {CF} {nome}'] = dict(precisao=round(pr, 3), revocacao=round(rc, 3), f1=round(2 * pr * rc / max(1e-9, pr + rc), 3), pequenos=f'{asm}/{sm}', falsos_por_ha=round((P - tp) / ha, 1))
            print('AVAL', v, fmt, CF, nome, res[f'{v} {fmt} {CF} {nome}'], flush=True)
    json.dump(res, open(B + 'yolo/aval_orto_conf.json', 'w'), indent=1); print('FIM AVAL ORTO', flush=True)
if __name__ == '__main__':
    main()
