# Roda o YOLO v6m dentro dos poligonos blocos_solo (roxos) e grava num gpkg separado, sem mexer no revisao_blocos.
import os, sys, importlib.util
os.environ['ORTO_PATH'] = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/ORTO/orto_final.tif'
from osgeo import ogr, osr
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
def main():
    versao = sys.argv[1] if len(sys.argv) > 1 else 'v6m'; CONF = float(sys.argv[2]) if len(sys.argv) > 2 else 0.20
    spec = importlib.util.spec_from_file_location('yp', B + 'yolo/yolo_prever.py'); Y = importlib.util.module_from_spec(spec); spec.loader.exec_module(Y)
    peso = B + f'yolo/runs/segment/treinos/{versao}/weights/best.pt'
    ds = ogr.Open(B + 'revisao_blocos.gpkg'); bl = ds.GetLayerByName('blocos'); bl.SetAttributeFilter("tipo = 'blocos_solo'")
    roxos = [(f.GetFID(), f.GetField('parcela'), f.GetGeometryRef().Clone()) for f in bl]; ds = None
    saida = B + f'yolo/blocos_dentro_roxos_{versao}_{CONF}.gpkg'
    srs = osr.SpatialReference(); srs.ImportFromEPSG(31984); drv = ogr.GetDriverByName('GPKG')
    if os.path.exists(saida): drv.DeleteDataSource(saida)
    out = drv.CreateDataSource(saida); ly = out.CreateLayer('blocos_roxos', srs, ogr.wkbMultiPolygon)
    for n, t in (('roxo_fid', ogr.OFTInteger), ('parcela', ogr.OFTInteger), ('conf', ogr.OFTReal), ('area_m2', ogr.OFTReal), ('dentro_pct', ogr.OFTReal)): ly.CreateField(ogr.FieldDefn(n, t))
    tot = 0
    for i, (fid, par, g) in enumerate(roxos, 1):
        xmin, xmax, ymin, ymax = g.GetEnvelope()
        Y.prever(peso, (xmin - 3, ymin - 3, xmax + 3, ymax + 3), B + 'yolo/_tmp_roxos.gpkg', conf=CONF)
        t = ogr.Open(B + 'yolo/_tmp_roxos.gpkg'); k = 0
        for f in t.GetLayer(0):
            gg = f.GetGeometryRef()
            if not gg.Intersects(g): continue
            pct = gg.Intersection(g).GetArea() / max(gg.GetArea(), 1e-9)
            if pct < 0.5: continue
            nf = ogr.Feature(ly.GetLayerDefn()); nf.SetGeometry(ogr.ForceToMultiPolygon(gg.Clone()))
            nf.SetField('roxo_fid', fid); nf.SetField('parcela', par if par is not None else -1); nf.SetField('conf', f.GetField('conf'))
            nf.SetField('area_m2', f.GetField('area_m2')); nf.SetField('dentro_pct', round(100 * pct)); ly.CreateFeature(nf); k += 1
        t = None; tot += k
        print(f'roxo {fid} ({i}/{len(roxos)}): {k} blocos', flush=True)
    out = None
    print('FIM', tot, saida, flush=True)
if __name__ == '__main__':
    main()
