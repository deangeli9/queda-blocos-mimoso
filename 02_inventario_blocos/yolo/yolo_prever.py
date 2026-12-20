# Previsao YOLO-seg em recortes 640 px (0,05 m) sobre uma janela; junta recortes e remove duplicados.
import os, numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions()
G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'; ORTO = os.environ.get('ORTO_PATH', G + '09_raster/ORTO/ORTO.ecw'); RO = 0.05; T = 640; STEP = 320
_m = {}
def modelo(peso):
    if peso not in _m:
        from ultralytics import YOLO
        _m[peso] = YOLO(peso)
    return _m[peso]
def prever(peso, bounds, saida, conf=0.05):
    xmin, ymin, xmax, ymax = bounds; m = modelo(peso)
    W = int(round((xmax - xmin) / RO)); H = int(round((ymax - ymin) / RO))
    o = gdal.Warp('', ORTO, format='MEM', outputBounds=bounds, width=W, height=H, dstSRS='EPSG:31984', resampleAlg='average').ReadAsArray()[:3]
    img = np.ascontiguousarray(np.transpose(o, (1, 2, 0))[:, :, ::-1])  # BGR para o ultralytics
    polys = []
    rs = list(range(0, max(1, H - T), STEP)) + [max(0, H - T)]; cs = list(range(0, max(1, W - T), STEP)) + [max(0, W - T)]
    for r0 in sorted(set(rs)):
        for c0 in sorted(set(cs)):
            tile = img[r0:r0 + T, c0:c0 + T]
            if tile.shape[0] < T or tile.shape[1] < T: tile = np.pad(tile, ((0, T - tile.shape[0]), (0, T - tile.shape[1]), (0, 0)), constant_values=114)
            res = m.predict(tile, imgsz=T, conf=conf, iou=0.5, device=0, verbose=False, retina_masks=True)[0]
            if res.masks is None: continue
            for xy, cf in zip(res.masks.xy, res.boxes.conf.cpu().numpy()):
                if len(xy) < 3: continue
                # descarta objeto cortado na borda interna do recorte (o recorte vizinho pega inteiro)
                bx0, by0, bx1, by1 = xy[:, 0].min(), xy[:, 1].min(), xy[:, 0].max(), xy[:, 1].max()
                borda = (bx0 < 3 and c0 > 0) or (by0 < 3 and r0 > 0) or (bx1 > T - 3 and c0 + T < W) or (by1 > T - 3 and r0 + T < H)
                ring = ogr.Geometry(ogr.wkbLinearRing)
                for x, y in xy: ring.AddPoint_2D(float(xmin + (c0 + x) * RO), float(ymax - (r0 + y) * RO))
                ring.CloseRings(); g = ogr.Geometry(ogr.wkbPolygon); g.AddGeometry(ring); g = g.Buffer(0)
                if g.IsEmpty() or g.GetArea() < 0.05: continue
                polys.append((g, float(cf), borda))
    # pedacos tocando a borda interna: une com quem sobrepoe (bloco maior que a sobreposicao dos recortes)
    bor = [p for p in polys if p[2]]; ok = [p for p in polys if not p[2]]
    usados = set()
    for i, (g, cf, b) in enumerate(bor):
        if i in usados: continue
        gg, cc = g, cf
        for j in range(i + 1, len(bor)):
            if j not in usados and gg.Intersects(bor[j][0]) and gg.Intersection(bor[j][0]).GetArea() > 0.05:
                gg = gg.Union(bor[j][0]); cc = max(cc, bor[j][1]); usados.add(j)
        ok.append((gg, cc, True))
    polys = ok
    polys.sort(key=lambda p: (-p[0].GetArea() if False else 0, p[2], -p[1])); keep = []
    for g, cf, b in polys:
        if any(g.Intersects(k[0]) and g.Intersection(k[0]).GetArea() > 0.5 * min(g.GetArea(), k[0].GetArea()) for k in keep): continue
        keep.append((g, cf, b))
    srs = osr.SpatialReference(); srs.ImportFromEPSG(31984); drv = ogr.GetDriverByName('GPKG')
    if os.path.exists(saida): drv.DeleteDataSource(saida)
    ds = drv.CreateDataSource(saida); ly = ds.CreateLayer('blocos', srs, ogr.wkbPolygon)
    ly.CreateField(ogr.FieldDefn('conf', ogr.OFTReal)); ly.CreateField(ogr.FieldDefn('area_m2', ogr.OFTReal))
    for g, cf, b in keep:
        f = ogr.Feature(ly.GetLayerDefn()); f.SetGeometry(g.SimplifyPreserveTopology(0.03)); f.SetField('conf', round(cf, 3)); f.SetField('area_m2', round(g.GetArea(), 2)); ly.CreateFeature(f)
    ds = None
    return len(keep)
