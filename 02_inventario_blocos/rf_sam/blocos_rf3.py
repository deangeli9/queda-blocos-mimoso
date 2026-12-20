# -*- coding: utf-8 -*-
"""Deteccao de blocos individuais: atributos de cor, textura e altura (MDS) + Random Forest.
Uso:  python blocos_rf.py treinar
      python blocos_rf.py prever <nome> <xmin> <ymin> <xmax> <ymax>
"""
import sys, os, csv, json, time, pickle
import numpy as np
from osgeo import gdal, ogr, osr
from scipy import ndimage as ndi

gdal.UseExceptions()
G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'
MDS = G + '09_raster/MDS/MDS_TOTAL.tif'
ORTO = G + '09_raster/ORTO/ORTO.ecw'
B = G + '09_raster/MDT/BLOCOS/'
RES = 0.1
T0 = time.time()
LOG = open(B + 'rf3_log.txt', 'a', encoding='utf-8')


def log(*a):
    s = ' '.join(str(x) for x in a) + f'  [{time.time() - T0:.0f}s]'
    print(s, flush=True); LOG.write(s + '\n'); LOG.flush()


NOMES = ['r', 'g', 'b', 'brilho', 'sat', 'exg', 'brilho_m05', 'brilho_s05', 'brilho_s15', 'exg_m15',
         'h8', 'h20', 'rug', 'rug15', 'grad', 'curv']


def disco(r):
    k = int(round(r / RES)); y, x = np.mgrid[-k:k + 1, -k:k + 1]; return (x * x + y * y) <= k * k


def atributos(bounds, marg=12.0):
    """Atributos numa janela com margem (para o chao local), devolvidos sem a margem."""
    xmin, ymin, xmax, ymax = bounds
    bx = (xmin - marg, ymin - marg, xmax + marg, ymax + marg)
    W = int(round((bx[2] - bx[0]) / RES)); H = int(round((bx[3] - bx[1]) / RES))
    kw = dict(format='MEM', outputBounds=bx, width=W, height=H, dstSRS='EPSG:31984')
    z = gdal.Warp('', MDS, resampleAlg='bilinear', srcNodata=-32767, dstNodata=np.nan, outputType=gdal.GDT_Float32, **kw).ReadAsArray().astype(np.float32)
    o = gdal.Warp('', ORTO, resampleAlg='average', **kw).ReadAsArray().astype(np.float32)
    val = np.isfinite(z) & (o.sum(0) > 0)
    zf = np.where(np.isfinite(z), z, np.nanmedian(z)).astype(np.float32)
    R, Gc, Bc = o[0], o[1], o[2]; s = R + Gc + Bc + 1e-3
    F = {}
    F['r'] = R / s; F['g'] = Gc / s; F['b'] = Bc / s
    br = s / 3.0; F['brilho'] = br
    mx = np.maximum(np.maximum(R, Gc), Bc); mn = np.minimum(np.minimum(R, Gc), Bc); F['sat'] = (mx - mn) / (mx + 1)
    F['exg'] = (2 * Gc - R - Bc) / s
    k05 = int(0.5 / RES) | 1; k15 = int(1.5 / RES) | 1
    m05 = ndi.uniform_filter(br, k05); F['brilho_m05'] = m05
    F['brilho_s05'] = np.sqrt(np.clip(ndi.uniform_filter(br * br, k05) - m05 ** 2, 0, None))
    m15 = ndi.uniform_filter(br, k15); F['brilho_s15'] = np.sqrt(np.clip(ndi.uniform_filter(br * br, k15) - m15 ** 2, 0, None))
    F['exg_m15'] = ndi.uniform_filter(F['exg'], k15)
    f2 = 4  # chao calculado em 0,4 m (mais rapido) e reamostrado
    zs = zf[::f2, ::f2]
    for nome, jan in (('h8', 8.0), ('h20', 20.0)):
        k = int(round(jan / (RES * f2))) | 1
        ch = ndi.gaussian_filter(ndi.grey_opening(zs, size=(k, k)), 1.0 / (RES * f2))
        ch = np.repeat(np.repeat(ch, f2, 0), f2, 1)[:H, :W]
        F[nome] = zf - ch
    lis = ndi.gaussian_filter(zf, 0.3 / RES)
    F['rug'] = np.sqrt(ndi.uniform_filter((zf - lis) ** 2, int(0.6 / RES) | 1))
    lis15 = ndi.gaussian_filter(zf, 1.0 / RES)
    F['rug15'] = np.sqrt(ndi.uniform_filter((zf - lis15) ** 2, k15))
    gy, gx = np.gradient(ndi.gaussian_filter(zf, 1.5), RES); F['grad'] = np.hypot(gx, gy)
    F['curv'] = ndi.laplace(ndi.gaussian_filter(zf, 3)) / (RES * RES)
    m = int(round(marg / RES)); sl = (slice(m, H - m), slice(m, W - m))
    X = np.stack([F[n][sl] for n in NOMES], -1).astype(np.float32)
    gt = (xmin, RES, 0, ymax, 0, -RES)
    return X, val[sl], F['h8'][sl], F['h20'][sl], gt


def amostras():
    pts = list(csv.DictReader(open(B + 'amostras_treino_v3.csv', encoding='utf-8')))
    jan = {'p1': (254480, 7668120, 254620, 7668225), 'p2': (253620, 7668520, 253760, 7668625), 'v3': (253540, 7668455, 253610, 7668507.5)}
    Xs, ys, gs = [], [], []
    for k, bx in jan.items():
        X, val, _, _, gt = atributos(bx)
        H, W = X.shape[:2]
        for p in pts:
            if not p['chip'].startswith(k): continue
            c = int(p['classe']); r = 0.35 if c == 1 else 0.8
            cx = int((float(p['x']) - gt[0]) / RES); cy = int((gt[3] - float(p['y'])) / RES)
            d = disco(r); kk = d.shape[0] // 2
            for dy, dx in zip(*np.nonzero(d)):
                yy, xx = cy + dy - kk, cx + dx - kk
                if 0 <= yy < H and 0 <= xx < W and val[yy, xx]:
                    Xs.append(X[yy, xx]); ys.append(c); gs.append(k)
        log('janela', k, 'amostras ate agora', len(ys))
    return np.array(Xs), np.array(ys), np.array(gs)


def treinar():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.metrics import classification_report, confusion_matrix
    X, y, g = amostras()
    log('pixels de treino por classe', {int(c): int((y == c).sum()) for c in np.unique(y)})
    yb = (y == 1).astype(int)
    res = {}
    for te in ('p1', 'p2', 'v3'):
        rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=3, class_weight='balanced', n_jobs=-1, random_state=1)
        rf.fit(X[g != te], y[g != te]); pr = rf.predict(X[g == te]); tr = 'outras'
        pb = (pr == 1).astype(int); t = yb[g == te]
        tp = int(((pb == 1) & (t == 1)).sum()); fp = int(((pb == 1) & (t == 0)).sum()); fn = int(((pb == 0) & (t == 1)).sum())
        res[f'{tr}->{te}'] = dict(precisao_bloco=round(tp / max(1, tp + fp), 3), revocacao_bloco=round(tp / max(1, tp + fn), 3))
        log('validacao cruzada entre janelas', tr, '->', te, res[f'{tr}->{te}'])
        log(confusion_matrix(y[g == te], pr).tolist())
    rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight='balanced', n_jobs=-1, random_state=1)
    rf.fit(X, y)
    imp = sorted(zip(NOMES, rf.feature_importances_), key=lambda t: -t[1])
    log('importancia dos atributos', [(n, round(float(v), 3)) for n, v in imp])
    pickle.dump(rf, open(B + 'rf3_blocos.pkl', 'wb'))
    json.dump(dict(cv=res, importancia=[(n, float(v)) for n, v in imp]), open(B + 'rf3_treino.json', 'w'), indent=1)
    log('modelo salvo')


def _hull_frac(m):
    from scipy.spatial import ConvexHull
    ys, xs = np.nonzero(m)
    if len(xs) < 6: return 1.0
    try: return m.sum() / max(1.0, ConvexHull(np.c_[xs, ys]).volume + 0.5 * len(xs) ** 0.5)
    except Exception: return 1.0


def prever(nome, bounds, p_min=None, p_baixo=None, area_min=0.3, altura_min=0.25, solidez_min=0.6, rf=None):
    if rf is None: rf = pickle.load(open(B + 'rf3_blocos.pkl', 'rb'))
    lim = getattr(rf, 'limiares_', (0.5, 0.25))
    p_min = lim[0] if p_min is None else p_min; p_baixo = lim[1] if p_baixo is None else p_baixo
    X, val, h8, h20, gt = atributos(bounds)
    H, W = X.shape[:2]
    P = np.zeros((H, W), np.float32)
    idx = np.nonzero(val.ravel())[0]; Xf = X.reshape(-1, X.shape[-1])
    ci = list(rf.classes_).index(1)
    for i in range(0, len(idx), 400000):
        j = idx[i:i + 400000]; P.ravel()[j] = rf.predict_proba(Xf[j])[:, ci]
    P = ndi.gaussian_filter(P, 1.0)
    h = np.maximum(h8, np.where(h20 < h8 + 3, h20, h8))
    # histerese: sementes com probabilidade alta, crescimento ate probabilidade baixa (contorno mais fiel)
    sem = ndi.binary_opening((P > p_min) & val, iterations=1)
    m = ndi.binary_propagation(sem, mask=((P > p_baixo) & val) | sem)
    m = ndi.binary_opening(m, iterations=1); m = ndi.binary_fill_holes(ndi.binary_closing(m, iterations=2))
    lab, n = ndi.label(m)
    srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
    mem = gdal.GetDriverByName('MEM').Create('', W, H, 1, gdal.GDT_Int32); mem.SetGeoTransform(gt); mem.SetProjection(srs.ExportToWkt())
    mem.GetRasterBand(1).WriteArray(lab)
    pt = gdal.GetDriverByName('GTiff').Create(B + nome + '_prob.tif', W, H, 1, gdal.GDT_Byte, ['COMPRESS=LZW'])
    pt.SetGeoTransform(gt); pt.SetProjection(srs.ExportToWkt()); pt.GetRasterBand(1).WriteArray((P * 100).astype(np.uint8)); pt = None
    tmp = (ogr.GetDriverByName('MEM') or ogr.GetDriverByName('Memory')).CreateDataSource('t')
    tl = tmp.CreateLayer('p', srs, ogr.wkbPolygon); tl.CreateField(ogr.FieldDefn('id', ogr.OFTInteger))
    gdal.Polygonize(mem.GetRasterBand(1), mem.GetRasterBand(1), tl, 0)
    geoms = {}
    for f in tl:
        i = f.GetField('id'); g = f.GetGeometryRef().Clone(); geoms[i] = g if i not in geoms else geoms[i].Union(g)
    p = B + nome + '.gpkg'; drv = ogr.GetDriverByName('GPKG')
    if os.path.exists(p): drv.DeleteDataSource(p)
    ds = drv.CreateDataSource(p); ly = ds.CreateLayer('blocos', srs, ogr.wkbPolygon)
    for nm, tp in (('area_m2', ogr.OFTReal), ('eixo_maior', ogr.OFTReal), ('eixo_menor', ogr.OFTReal), ('altura_max', ogr.OFTReal),
                   ('altura_p90', ogr.OFTReal), ('prob_media', ogr.OFTReal)):
        ly.CreateField(ogr.FieldDefn(nm, tp))
    sl = ndi.find_objects(lab); nok = 0
    for i, g in geoms.items():
        if i <= 0: continue
        mm = lab[sl[i - 1]] == i; a = mm.sum() * RES * RES
        if a < area_min: continue
        hh = h[sl[i - 1]][mm]
        if np.percentile(hh, 95) < altura_min: continue
        if _hull_frac(mm) < solidez_min: continue
        ys, xs = np.nonzero(mm); c = np.cov(np.vstack([xs, ys]) * RES)
        ev = np.sort(np.linalg.eigvalsh(c))[::-1]
        f = ogr.Feature(ly.GetLayerDefn()); f.SetGeometry(g.SimplifyPreserveTopology(0.05))
        f.SetField('area_m2', round(float(a), 2)); f.SetField('eixo_maior', round(float(4 * np.sqrt(max(ev[0], 0))), 2))
        f.SetField('eixo_menor', round(float(4 * np.sqrt(max(ev[1], 0))), 2))
        f.SetField('altura_max', round(float(np.percentile(hh, 98)), 2)); f.SetField('altura_p90', round(float(np.percentile(hh, 90)), 2))
        f.SetField('prob_media', round(float(P[sl[i - 1]][mm].mean()), 2)); ly.CreateFeature(f); nok += 1
    ds = None
    log('prever', nome, bounds, 'blocos:', nok)
    return nok


def treinar_revisao(n_pos=800, n_neg=2500, excluir=(), salvar=True, n_dif=2500):
    """Treino com as amostras de ponto originais + parcelas revisadas pelo autor (status 'revisada').
    Positivo: pixels dentro dos blocos que ficaram na parcela. Negativo: resto da parcela (fora de 0,4 m dos blocos)."""
    from sklearn.ensemble import RandomForestClassifier
    X0, y0, g0 = amostras(); y0 = (y0 == 1).astype(int)
    ds = ogr.Open(B + 'revisao_blocos.gpkg'); par = ds.GetLayerByName('parcelas'); bl = ds.GetLayerByName('blocos')
    rev = [(f.GetField('parcela'), f.GetGeometryRef().Clone()) for f in par if (f.GetField('status') or '') == 'revisada' and f.GetField('parcela') not in excluir]
    log('parcelas revisadas:', len(rev))
    Xs, ys, gs = [X0], [y0], [g0]
    rng = np.random.default_rng(7)
    for pid, g in rev:
        xmin, xmax, ymin, ymax = g.GetEnvelope(); bx = (xmin, ymin, xmax, ymax)
        X, val, _, _, gt = atributos(bx); H, W = X.shape[:2]
        srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
        def rast(geoms):
            m = gdal.GetDriverByName('MEM').Create('', W, H, 1, gdal.GDT_Byte); m.SetGeoTransform(gt); m.SetProjection(srs.ExportToWkt())
            t = (ogr.GetDriverByName('MEM') or ogr.GetDriverByName('Memory')).CreateDataSource('t'); l = t.CreateLayer('l', srs, ogr.wkbUnknown)
            for gg in geoms:
                f = ogr.Feature(l.GetLayerDefn()); f.SetGeometry(gg); l.CreateFeature(f)
            gdal.RasterizeLayer(m, [1], l, burn_values=[1]); return m.ReadAsArray() > 0
        bl.SetAttributeFilter(f"parcela = {pid} AND (tipo IS NULL OR tipo = 'bloco')")
        blocos = [f.GetGeometryRef().Clone() for f in bl]
        dentro = rast([g]) & val
        pos = rast(blocos) & dentro if blocos else np.zeros_like(dentro)
        neg = dentro & ~ndi.binary_dilation(pos, iterations=4)
        # areas de blocos_solo: tem pedra que nao foi individualizada, entao nao servem de negativo
        bl.SetAttributeFilter(f"parcela = {pid} AND tipo IN ('blocos_solo', 'laje', 'afloramento')")
        bsolo = [f.GetGeometryRef().Buffer(0.5) for f in bl]; bl.SetAttributeFilter(None)
        if bsolo: neg &= ~rast(bsolo)
        # negativos dificeis: o que modelos anteriores marcaram e o autor apagou
        apag = []
        for snap in ('blocos_modelo_r3', 'blocos_modelo_r4', 'blocos_modelo_r5', 'blocos_modelo_r6', 'blocos_modelo_r6b', 'blocos_modelo_sam1'):
            sl = ds.GetLayerByName(snap)
            if sl is None: continue
            sl.SetSpatialFilter(g); apag += [f.GetGeometryRef().Clone() for f in sl]; sl.SetSpatialFilter(None)
        dif = (rast(apag) & neg) if apag else np.zeros_like(neg)
        for m_, lab, n in ((pos, 1, n_pos), (neg, 0, n_neg), (dif, 0, n_dif)):
            idx = np.flatnonzero(m_)
            if len(idx) == 0: continue
            sel = rng.choice(idx, min(n, len(idx)), replace=False)
            Xs.append(X.reshape(-1, X.shape[-1])[sel]); ys.append(np.full(len(sel), lab)); gs.append(np.full(len(sel), f'par{pid}'))
    # blocos desenhados a mao em parcelas ainda nao revisadas: entram so como positivos (o resto da parcela nao e confiavel)
    revs = {p for p, _ in rev}
    bl.SetAttributeFilter("origem = 'manual' AND (tipo IS NULL OR tipo = 'bloco')")
    extra = {}
    for f in bl:
        p = f.GetField('parcela')
        if p in revs or p in excluir or p is None: continue
        extra.setdefault(p, []).append(f.GetGeometryRef().Clone())
    bl.SetAttributeFilter(None)
    for p, geoms in extra.items():
        env = [gg.GetEnvelope() for gg in geoms]
        bx = (min(e[0] for e in env) - 3, min(e[2] for e in env) - 3, max(e[1] for e in env) + 3, max(e[3] for e in env) + 3)
        X, val, _, _, gt = atributos(bx); H, W = X.shape[:2]
        srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
        m = gdal.GetDriverByName('MEM').Create('', W, H, 1, gdal.GDT_Byte); m.SetGeoTransform(gt); m.SetProjection(srs.ExportToWkt())
        t = (ogr.GetDriverByName('MEM') or ogr.GetDriverByName('Memory')).CreateDataSource('t'); l = t.CreateLayer('l', srs, ogr.wkbUnknown)
        for gg in geoms:
            ff = ogr.Feature(l.GetLayerDefn()); ff.SetGeometry(gg); l.CreateFeature(ff)
        gdal.RasterizeLayer(m, [1], l, burn_values=[1]); pos = ndi.binary_erosion(m.ReadAsArray() > 0, iterations=2) & val
        idx = np.flatnonzero(pos)
        if len(idx) == 0: continue
        sel = rng.choice(idx, min(1500, len(idx)), replace=False)
        Xs.append(X.reshape(-1, X.shape[-1])[sel]); ys.append(np.ones(len(sel), int)); gs.append(np.full(len(sel), f'man{p}'))
        log('positivos extras da parcela', p, len(sel))
    X = np.vstack(Xs); y = np.concatenate(ys); g = np.concatenate(gs)
    log('treino: positivos', int(y.sum()), 'negativos', int((y == 0).sum()))
    rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight='balanced', n_jobs=-1, random_state=1)
    rf.fit(X, y)
    if salvar:
        pickle.dump(rf, open(B + 'rf3_blocos.pkl', 'wb')); log('modelo rf3 salvo')
    return rf


if __name__ == '__main__':
    if sys.argv[1] == 'treinar':
        treinar()
    elif sys.argv[1] == 'retreinar':
        treinar_revisao()
    elif sys.argv[1] == 'prever':
        prever(sys.argv[2], tuple(float(v) for v in sys.argv[3:7]))
    log('FIM')
