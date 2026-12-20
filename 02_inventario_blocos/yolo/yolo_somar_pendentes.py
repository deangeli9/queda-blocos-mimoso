# Acrescenta nas parcelas pendentes os blocos do YOLO que nao encostam em nenhum bloco existente (soma YOLO + RF+SAM).
import sys, importlib.util
from osgeo import ogr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
def main():
    versao = sys.argv[1] if len(sys.argv) > 1 else 'v1'; CONF = float(sys.argv[2]) if len(sys.argv) > 2 else 0.05
    spec = importlib.util.spec_from_file_location('yp', B + 'yolo/yolo_prever.py'); Y = importlib.util.module_from_spec(spec); spec.loader.exec_module(Y)
    peso = B + f'yolo/runs/segment/treinos/{versao}/weights/best.pt'
    ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); alvo = {}
    for f in par:
        if (f.GetField('status') or 'pendente') == 'pendente':
            k = f.GetField('parcela'); g = f.GetGeometryRef().Clone(); alvo[k] = g if k not in alvo else alvo[k].Union(g)
    ds = None; tot = 0
    alvo = {k: v for k, v in alvo.items() if k is not None}
    for n, (pid, g) in enumerate(sorted(alvo.items()), 1):
        xmin, xmax, ymin, ymax = g.GetEnvelope()
        Y.prever(peso, (xmin - 2, ymin - 2, xmax + 2, ymax + 2), B + 'yolo/_tmp_yolo.gpkg', conf=CONF)
        ds = ogr.Open(B + 'revisao_blocos.gpkg', 1); bl = ds.GetLayerByName('blocos')
        bl.SetSpatialFilterRect(xmin - 3, ymin - 3, xmax + 3, ymax + 3); ex = [f.GetGeometryRef().Clone() for f in bl]; bl.SetSpatialFilter(None)
        t = ogr.Open(B + 'yolo/_tmp_yolo.gpkg'); k = 0
        for f in t.GetLayer(0):
            gg = f.GetGeometryRef()
            if not gg.PointOnSurface().Within(g): continue
            if any(gg.Intersects(e) and gg.Intersection(e).GetArea() > 0.3 * min(gg.GetArea(), e.GetArea()) for e in ex): continue
            nf = ogr.Feature(bl.GetLayerDefn()); nf.SetGeometry(ogr.ForceToMultiPolygon(gg.Clone()))
            nf.SetField('parcela', pid); nf.SetField('origem', 'modelo'); nf.SetField('tipo', 'bloco'); nf.SetField('conferido', 0)
            nf.SetField('area_m2', f.GetField('area_m2')); nf.SetField('prob_media', f.GetField('conf')); nf.SetField('obs', f'YOLO {versao}')
            bl.CreateFeature(nf); k += 1
        t = None; ds = None; tot += k
        print(f'parcela {pid} ({n}/{len(alvo)}): +{k} YOLO', flush=True)
    print('FIM SOMA YOLO', tot, flush=True)
if __name__ == '__main__':
    main()
