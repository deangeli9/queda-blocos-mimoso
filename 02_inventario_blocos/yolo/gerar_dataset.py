# Gera recortes 640 px (0,05 m) da ortofoto + rotulos YOLO-seg a partir das parcelas revisadas.
# Fora das parcelas revisadas e dentro de 'blocos_solo' a imagem vira cinza (sem informacao).
# Parcela 116 fica de fora (gabarito de teste).
import os, sys, random, numpy as np
from osgeo import gdal, ogr, osr
from PIL import Image
gdal.UseExceptions()
G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'; B = G + '09_raster/MDT/BLOCOS/'; import sys
D = B + 'yolo/' + (sys.argv[1] if len(sys.argv) > 1 else 'dataset') + '/'
ORTO = os.environ.get('ORTO_PATH', G + '09_raster/ORTO/ORTO.ecw'); RO = 0.05; T = 640; STEP = 512
TESTE = {int(v) for v in sys.argv[3].split(',')} if len(sys.argv) > 3 else {116}
for s in ('images/train', 'images/val', 'labels/train', 'labels/val'): os.makedirs(D + s, exist_ok=True)
ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos')
rev = {}
for f in par:
    if f.GetField('status') == 'revisada' and f.GetField('parcela') not in TESTE:
        k = f.GetField('parcela'); g = f.GetGeometryRef().Clone(); rev[k] = g if k not in rev else rev[k].Union(g)
U = None
for g in rev.values(): U = g.Buffer(0) if U is None else U.Union(g.Buffer(0))
def ok(g):
    try:
        v = g.MakeValid() if not g.IsValid() else g
    except Exception:
        v = g.Buffer(0)
    return v if v is not None and not v.IsEmpty() else g.Buffer(0)
bl.SetAttributeFilter("tipo = 'bloco'"); blocos = [ok(f.GetGeometryRef().Clone()) for f in bl]
bl.SetAttributeFilter("tipo IN ('blocos_solo', 'laje', 'afloramento')"); bsolo = [f.GetGeometryRef().Buffer(0.3) for f in bl]; ds = None
srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
def rast(geoms, x0, y0):
    m = gdal.GetDriverByName('MEM').Create('', T, T, 1, gdal.GDT_Byte); m.SetGeoTransform((x0, RO, 0, y0, 0, -RO))
    t = ogr.GetDriverByName('MEM').CreateDataSource('t'); l = t.CreateLayer('l', srs, ogr.wkbUnknown)
    for g in geoms:
        f = ogr.Feature(l.GetLayerDefn()); f.SetGeometry(g); l.CreateFeature(f)
    gdal.RasterizeLayer(m, [1], l, burn_values=[1]); return m.ReadAsArray() > 0
random.seed(3); val_par = set(random.sample(sorted(rev), max(1, len(rev) // 7)))
n_img = n_obj = 0
for k, g in sorted(rev.items()):
    xmin, xmax, ymin, ymax = g.GetEnvelope(); sub = 'val' if k in val_par else 'train'
    nx = max(1, int(np.ceil(((xmax - xmin) / RO - T) / STEP)) + 1); ny = max(1, int(np.ceil(((ymax - ymin) / RO - T) / STEP)) + 1)
    for iy in range(ny):
        for ix in range(nx):
            x0 = xmin + ix * STEP * RO; y0 = ymax - iy * STEP * RO; x1 = x0 + T * RO; y1 = y0 - T * RO
            ring = ogr.Geometry(ogr.wkbLinearRing)
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)): ring.AddPoint_2D(x, y)
            rect = ogr.Geometry(ogr.wkbPolygon); rect.AddGeometry(ring)
            if not rect.Intersects(g): continue
            valido = rast([U.Intersection(rect)], x0, y0)
            if valido.mean() < 0.3: continue
            bs = [b for b in bsolo if b.Intersects(rect)]
            if bs: valido &= ~rast(bs, x0, y0)
            img = gdal.Warp('', ORTO, format='MEM', outputBounds=(x0, y1, x1, y0), width=T, height=T, dstSRS='EPSG:31984', resampleAlg='average').ReadAsArray()[:3]
            img = np.transpose(img, (1, 2, 0)).copy(); img[~valido] = 114
            linhas = []
            for b in blocos:
                if not b.Intersects(rect): continue
                try: c = b.Intersection(rect)
                except Exception: c = b.Buffer(0).Intersection(rect)
                if c is None or c.IsEmpty(): continue
                partes = [c.GetGeometryRef(i) for i in range(c.GetGeometryCount())] if c.GetGeometryType() in (ogr.wkbMultiPolygon, ogr.wkbGeometryCollection) else [c]
                for p in partes:
                    if p.GetGeometryType() not in (ogr.wkbPolygon, ogr.wkbPolygon25D) or p.GetArea() < 0.02: continue
                    pts = np.array(p.GetGeometryRef(0).GetPoints())[:, :2]
                    cx = np.clip((pts[:, 0] - x0) / (T * RO), 0, 1); cy = np.clip((y0 - pts[:, 1]) / (T * RO), 0, 1)
                    pc = p.Centroid(); r_, c_ = int((y0 - pc.GetY()) / RO), int((pc.GetX() - x0) / RO)
                    if not (0 <= r_ < T and 0 <= c_ < T and valido[r_, c_]): continue
                    linhas.append('0 ' + ' '.join(f'{a:.5f} {b_:.5f}' for a, b_ in zip(cx, cy)))
            nome = f'p{k}_{iy}_{ix}'
            Image.fromarray(img.astype(np.uint8)).save(D + f'images/{sub}/{nome}.jpg', quality=95)
            open(D + f'labels/{sub}/{nome}.txt', 'w').write('\n'.join(linhas))
            n_img += 1; n_obj += len(linhas)
    print('parcela', k, sub, 'imagens ate agora', n_img, 'objetos', n_obj, flush=True)
open(B + 'yolo/' + (sys.argv[2] if len(sys.argv) > 2 else 'blocos.yaml'), 'w').write(f"path: {D}\ntrain: images/train\nval: images/val\nnames:\n  0: bloco\n")
print('FIM dataset imagens', n_img, 'objetos', n_obj, 'val parcelas', sorted(val_par), flush=True)
