# -*- coding: utf-8 -*-
"""Hibrido Random Forest + Segment Anything (SAM vit_b) para contorno de blocos.
1) RF (blocos_rf3) gera mapa de probabilidade e candidatos;
2) prompts = centro dos candidatos RF + manchas escuras na ortofoto;
3) SAM recorta cada objeto na ortofoto (0,05 m);
4) cada mascara recebe a probabilidade media do RF e e filtrada."""
import os, time, importlib.util, numpy as np
from osgeo import gdal, ogr, osr
from scipy import ndimage as ndi
gdal.UseExceptions()
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'
spec = importlib.util.spec_from_file_location('m', B + 'blocos_rf3.py'); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
RO = 0.05; TILE = 1024; STEP = 720; MG = 150
_pred = None
def predictor():
    global _pred
    if _pred is None:
        import torch
        from segment_anything import sam_model_registry, SamPredictor
        torch.set_num_threads(max(1, os.cpu_count() - 1))
        sam = sam_model_registry['vit_b'](checkpoint=B + 'sam_vit_b.pth'); sam.eval(); _pred = SamPredictor(sam)
    return _pred

def hibrido(nome, bounds, rf, p_min=0.6, p_baixo=0.4):
    t0 = time.time()
    M.prever(nome + '_rf', bounds, p_min, p_baixo, area_min=0.3, altura_min=0.0, rf=rf)
    pr = gdal.Open(B + nome + '_rf_prob.tif'); P = pr.ReadAsArray().astype(np.float32) / 100; gp = pr.GetGeoTransform(); pr = None
    xmin, ymin, xmax, ymax = bounds
    W = int(round((xmax - xmin) / RO)); H = int(round((ymax - ymin) / RO))
    o = gdal.Warp('', M.ORTO, format='MEM', outputBounds=bounds, width=W, height=H, dstSRS='EPSG:31984', resampleAlg='average').ReadAsArray()[:3]
    img = np.ascontiguousarray(np.transpose(o, (1, 2, 0))).astype(np.uint8)
    of = o.astype(np.float32); br = of.mean(0); s = of.sum(0) + 1e-6; exg = (2 * of[1] - of[0] - of[2]) / s
    # probabilidade do RF reamostrada para a grade da orto
    def P_at(r, c):
        x = xmin + (c + .5) * RO; y = ymax - (r + .5) * RO
        cc = ((x - gp[0]) / gp[1]).astype(int); rr = ((y - gp[3]) / gp[5]).astype(int)
        ok = (rr >= 0) & (rr < P.shape[0]) & (cc >= 0) & (cc < P.shape[1]); out = np.zeros(len(r), np.float32); out[ok] = P[rr[ok], cc[ok]]; return out
    # prompts: centros dos candidatos RF + manchas escuras
    pts = []
    t = ogr.Open(B + nome + '_rf.gpkg')
    for f in t.GetLayer(0):
        p = f.GetGeometryRef().PointOnSurface(); pts.append(((ymax - p.GetY()) / RO, (p.GetX() - xmin) / RO, 'rf'))
    t = None
    k = int(3.0 / RO) | 1
    brs = ndi.zoom(ndi.median_filter(ndi.zoom(br, 0.2, order=1), size=k // 5 | 1), 5, order=1)[:H, :W]
    if brs.shape != br.shape: brs = np.pad(brs, ((0, H - brs.shape[0]), (0, W - brs.shape[1])), mode='edge')
    esc = ndi.binary_opening((br < brs - 25) & (exg < 0.06), iterations=2)
    lab, n = ndi.label(esc)
    if n:
        cm = ndi.center_of_mass(esc, lab, range(1, n + 1)); ar = ndi.sum(esc, lab, range(1, n + 1)) * RO * RO
        for (r, c), a in zip(cm, ar):
            if a >= 0.1: pts.append((r, c, 'esc'))
    # remove prompts duplicados (< 0,4 m)
    uniq = []
    for p in pts:
        if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (0.4 / RO) ** 2 for q in uniq): uniq.append(p)
    pts = uniq
    pred = predictor(); masks = []
    for r0 in range(0, max(1, H - TILE + STEP), STEP):
        for c0 in range(0, max(1, W - TILE + STEP), STEP):
            r1, c1 = min(r0 + TILE, H), min(c0 + TILE, W)
            mine = [p for p in pts if r0 + MG <= p[0] < r1 - MG or (r0 == 0 and p[0] < r1 - MG) or (r1 == H and p[0] >= r0 + MG)]
            mine = [p for p in mine if (c0 + MG <= p[1] < c1 - MG) or (c0 == 0 and p[1] < c1 - MG) or (c1 == W and p[1] >= c0 + MG)]
            mine = [p for p in mine if r0 <= p[0] < r1 and c0 <= p[1] < c1]
            if not mine: continue
            pred.set_image(img[r0:r1, c0:c1])
            for (r, c, src) in mine:
                ms, sc, _ = pred.predict(point_coords=np.array([[c - c0, r - r0]]), point_labels=np.array([1]), multimask_output=True)
                best = None
                for m_, s_ in sorted(zip(ms, sc), key=lambda z: -z[1]):
                    a = m_.sum() * RO * RO
                    if 0.1 <= a <= 400: best = (m_, s_); break
                if best is None or best[1] < 0.75: continue
                m_ = best[0]; ys, xs = np.nonzero(m_)
                masks.append(dict(r0=r0 + ys.min(), c0=c0 + xs.min(), m=m_[ys.min():ys.max() + 1, xs.min():xs.max() + 1], sc=float(best[1]), src=src))
    # supressao de duplicados (IoU > 0,5 ou pequeno 80% dentro do grande)
    masks.sort(key=lambda d: -d['sc']); keep = []
    for d in masks:
        dup = False
        for e in keep:
            ra, rb = max(d['r0'], e['r0']), min(d['r0'] + d['m'].shape[0], e['r0'] + e['m'].shape[0])
            ca, cb = max(d['c0'], e['c0']), min(d['c0'] + d['m'].shape[1], e['c0'] + e['m'].shape[1])
            if ra >= rb or ca >= cb: continue
            i = (d['m'][ra - d['r0']:rb - d['r0'], ca - d['c0']:cb - d['c0']] & e['m'][ra - e['r0']:rb - e['r0'], ca - e['c0']:cb - e['c0']]).sum()
            if i == 0: continue
            sd, se = d['m'].sum(), e['m'].sum()
            if i / (sd + se - i) > 0.5 or i / min(sd, se) > 0.8: dup = True; break
        if not dup: keep.append(d)
    srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
    p = B + nome + '.gpkg'; drv = ogr.GetDriverByName('GPKG')
    if os.path.exists(p): drv.DeleteDataSource(p)
    ds = drv.CreateDataSource(p); ly = ds.CreateLayer('blocos', srs, ogr.wkbPolygon)
    for nm, tp in (('area_m2', ogr.OFTReal), ('sam_score', ogr.OFTReal), ('prob_media', ogr.OFTReal), ('exg', ogr.OFTReal), ('contraste', ogr.OFTReal), ('fonte', ogr.OFTString)):
        ly.CreateField(ogr.FieldDefn(nm, tp))
    for d in keep:
        m_ = d['m']; ys, xs = np.nonzero(m_); R = ys + d['r0']; C = xs + d['c0']
        pm = float(P_at(R, C).mean()); eg = float(exg[R, C].mean())
        ring = ndi.binary_dilation(m_, iterations=int(0.6 / RO)) & ~m_; ry, rx = np.nonzero(ring)
        ry += d['r0']; rx += d['c0']; okr = (ry < H) & (rx < W)
        ctr = float(br[ry[okr], rx[okr]].mean() - br[R, C].mean()) if okr.any() else 0.0
        mem = gdal.GetDriverByName('MEM').Create('', m_.shape[1], m_.shape[0], 1, gdal.GDT_Byte)
        mem.SetGeoTransform((xmin + d['c0'] * RO, RO, 0, ymax - d['r0'] * RO, 0, -RO)); mem.GetRasterBand(1).WriteArray(m_.astype(np.uint8))
        tmp = ogr.GetDriverByName('MEM').CreateDataSource('t'); tl = tmp.CreateLayer('p', srs, ogr.wkbPolygon); tl.CreateField(ogr.FieldDefn('v', ogr.OFTInteger))
        gdal.Polygonize(mem.GetRasterBand(1), mem.GetRasterBand(1), tl, 0)
        gs = [f.GetGeometryRef().Clone() for f in tl if f.GetField('v') == 1]
        if not gs: continue
        g = max(gs, key=lambda x: x.GetArea()).SimplifyPreserveTopology(0.04)
        f = ogr.Feature(ly.GetLayerDefn()); f.SetGeometry(g)
        f.SetField('area_m2', round(g.GetArea(), 2)); f.SetField('sam_score', round(d['sc'], 3)); f.SetField('prob_media', round(pm, 3))
        f.SetField('exg', round(eg, 3)); f.SetField('contraste', round(ctr, 1)); f.SetField('fonte', d['src']); ly.CreateFeature(f)
    ds = None
    M.log('hibrido', nome, 'prompts', len(pts), 'mascaras', len(masks), 'mantidas', len(keep), f'[{time.time()-t0:.0f}s]')
    return p
