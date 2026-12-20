# -*- coding: utf-8 -*-
"""Atributos geometricos e de exposicao dos blocos do inventario (camada blocos de revisao_blocos.gpkg).

Para cada feicao com tipo = 'bloco':
  area_m2   area do poligono em planta
  comp_m    comprimento (lado maior do retangulo envolvente de menor area, eixo a)
  larg_m    largura (lado menor do mesmo retangulo, eixo b)
  h_exp     altura exposta (eixo c): percentil 95 da altura do MDS dentro do bloco acima de um plano
            ajustado ao terreno de um anel de 0,4 a 2,5 m em volta do bloco (blocos vizinhos excluidos do anel)
  ind_exp   indice de exposicao = h_exp / larg_m (bloco quase enterrado ~0, bloco destacado >= ~0,5)
  vol_m3    volume aparente, elipsoide de eixos a, b e c: V = pi/6 * a * b * c
  massa_t   massa aparente = V * densidade (RHO, em t/m3)
  decl_med, decl_max  declividade (graus) do MDT de 2 m nas celulas ate 2 m do bloco
  incl_base inclinacao (graus) do plano ajustado ao terreno do anel em volta do bloco (estimativa do plano de apoio)
  along     alongamento em planta, b/a. forma_pl = 'alongado' se b/a < 0,5, senao 'equidimensional'
  posicao   'sobre rocha' se o bloco esta sobre laje ou afloramento do inventario, senao 'sobre solo' 
Para laje, afloramento e blocos_solo so area_m2 e declividade.
Antes de gravar, copia o gpkg para backup (API de backup do SQLite, consistente mesmo com o arquivo aberto no QGIS)."""
import sys, time, sqlite3, numpy as np
from osgeo import gdal, ogr
gdal.UseExceptions()
G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/'
B = G + 'MDT/BLOCOS/'
RHO = float(sys.argv[1]) if len(sys.argv) > 1 else 2.7  # t/m3
LOG = open(B + 'atributos_log.txt', 'w', encoding='utf-8')
def log(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); LOG.write(s + '\n'); LOG.flush()
t0 = time.time()

# backup
src = sqlite3.connect(B + 'revisao_blocos.gpkg'); dst = sqlite3.connect(B + 'revisao_blocos_backup_' + time.strftime('%Y%m%d_%H%M') + '.gpkg')
src.backup(dst); dst.close(); src.close(); log('backup ok')

mds = gdal.Open(G + 'MDS/MDS_TOTAL.tif'); bm = mds.GetRasterBand(1); gt = mds.GetGeoTransform(); nd = bm.GetNoDataValue()
mdt = gdal.Open(G + 'MDT/MDT_unificado_v6_2m.tif'); g2 = mdt.GetGeoTransform(); Z2 = mdt.GetRasterBand(1).ReadAsArray().astype(float)
nd2 = mdt.GetRasterBand(1).GetNoDataValue()
if nd2 is not None: Z2[Z2 == nd2] = np.nan
gy, gx = np.gradient(Z2, abs(g2[5]), g2[1]); SL = np.degrees(np.arctan(np.hypot(gx, gy)))

def retangulo(g):
    """lados do retangulo envolvente de menor area (pinças rotativas sobre o fecho convexo)"""
    h = g.ConvexHull()
    if h.GetGeometryType() not in (ogr.wkbPolygon, ogr.wkbPolygon25D): return 0.0, 0.0
    pts = np.array(h.GetGeometryRef(0).GetPoints())[:, :2]
    best = None
    for k in range(len(pts) - 1):
        e = pts[k + 1] - pts[k]; L = np.hypot(*e)
        if L < 1e-9: continue
        u = e / L; v = np.array([-u[1], u[0]])
        a = np.ptp(pts @ u); b = np.ptp(pts @ v)
        if best is None or a * b < best[0]: best = (a * b, max(a, b), min(a, b))
    return (best[1], best[2]) if best else (0.0, 0.0)

def mask(geoms, x0, y0, W, H, res):
    r = gdal.GetDriverByName('MEM').Create('', W, H, 1, gdal.GDT_Byte); r.SetGeoTransform((x0, res, 0, y0, 0, -res))
    mv = ogr.GetDriverByName('MEM').CreateDataSource('m'); ml = mv.CreateLayer('l')
    for g in geoms:
        f = ogr.Feature(ml.GetLayerDefn()); f.SetGeometry(g); ml.CreateFeature(f)
    gdal.RasterizeLayer(r, [1], ml, burn_values=[1]); a = r.ReadAsArray().astype(bool); r = None; mv = None
    return a

def h_exposta(fid, g, todos):
    res = gt[1]; xmin, xmax, ymin, ymax = g.GetEnvelope(); m = 2.6
    c0 = max(int((xmin - m - gt[0]) / res), 0); r0 = max(int((gt[3] - (ymax + m)) / res), 0)
    c1 = min(int((xmax + m - gt[0]) / res) + 1, mds.RasterXSize); r1 = min(int((gt[3] - (ymin - m)) / res) + 1, mds.RasterYSize)
    W, H = c1 - c0, r1 - r0
    if W <= 3 or H <= 3 or W * H > 6e6: return None
    z = bm.ReadAsArray(c0, r0, W, H).astype(float)
    if nd is not None: z[z == nd] = np.nan
    x0 = gt[0] + c0 * res; y0 = gt[3] + r0 * gt[5]
    env = ogr.CreateGeometryFromWkt(f'POLYGON(({x0} {y0},{x0+W*res} {y0},{x0+W*res} {y0-H*res},{x0} {y0-H*res},{x0} {y0}))')
    viz = [h for i, h in todos.items() if i != fid and h.Intersects(env)]
    dentro = mask([g], x0, y0, W, H, res)
    anel = mask([g.Buffer(2.5, 8).Difference(g.Buffer(0.4, 8))], x0, y0, W, H, res)
    if viz: anel &= ~mask(viz, x0, y0, W, H, res)
    anel &= np.isfinite(z); dentro &= np.isfinite(z)
    if anel.sum() <= 30 or dentro.sum() <= 5: return None
    yy, xx = np.nonzero(anel); A = np.c_[xx * res, yy * res, np.ones(len(xx))]; zz = z[anel]; sel = np.ones(len(zz), bool)
    for _ in range(3):  # ajuste robusto: descarta vegetacao/blocos do anel (fica com os 60% mais baixos)
        cf = np.linalg.lstsq(A[sel], zz[sel], rcond=None)[0]; rr = zz - A @ cf
        sel = rr <= np.percentile(rr[sel], 60)
    yi, xi = np.nonzero(dentro); hb = z[dentro] - np.c_[xi * res, yi * res, np.ones(len(xi))] @ cf
    return float(np.percentile(hb, 95)), float(np.degrees(np.arctan(np.hypot(cf[0], cf[1]))))

def declividade(g):
    bb = g.Buffer(2.0, 4); bx0, bx1, by0, by1 = bb.GetEnvelope()
    cc0 = max(int((bx0 - g2[0]) / g2[1]), 0); cc1 = min(int((bx1 - g2[0]) / g2[1]) + 1, SL.shape[1])
    rr0 = max(int((g2[3] - by1) / -g2[5]), 0); rr1 = min(int((g2[3] - by0) / -g2[5]) + 1, SL.shape[0])
    if (cc1 - cc0) * (rr1 - rr0) > 2e5: return None
    sv = []
    for rr in range(rr0, rr1):
        for cc in range(cc0, cc1):
            p = ogr.Geometry(ogr.wkbPoint); p.AddPoint_2D(g2[0] + (cc + .5) * g2[1], g2[3] + (rr + .5) * g2[5])
            if bb.Contains(p) and np.isfinite(SL[rr, cc]): sv.append(SL[rr, cc])
    return (float(np.median(sv)), float(np.max(sv))) if sv else None

ds = ogr.Open(B + 'revisao_blocos.gpkg', 1); bl = ds.GetLayerByName('blocos'); dfn = bl.GetLayerDefn()
for nm in ('area_m2', 'comp_m', 'larg_m', 'h_exp', 'ind_exp', 'vol_m3', 'massa_t', 'decl_med', 'decl_max', 'incl_base', 'along'):
    if dfn.GetFieldIndex(nm) < 0: bl.CreateField(ogr.FieldDefn(nm, ogr.OFTReal))
for nm in ('forma_pl', 'posicao'):
    if dfn.GetFieldIndex(nm) < 0:
        fd = ogr.FieldDefn(nm, ogr.OFTString); fd.SetWidth(20); bl.CreateField(fd)
todos = {}; tipos = {}
for f in bl:
    g = f.GetGeometryRef()
    if g is None: continue
    todos[f.GetFID()] = g.Clone(); tipos[f.GetFID()] = (f.GetField('tipo') or 'bloco')
rocha = [todos[i] for i, t in tipos.items() if t in ('laje', 'afloramento')]
log('feicoes:', len(todos), '| densidade (t/m3):', RHO)
ds.StartTransaction(); k = 0; semh = 0
for fid, g in todos.items():
    k += 1; f = bl.GetFeature(fid); v = {'area_m2': round(g.GetArea(), 2)}
    for nm in ('comp_m', 'larg_m', 'h_exp', 'ind_exp', 'vol_m3', 'massa_t', 'incl_base', 'along', 'forma_pl', 'posicao'): f.SetFieldNull(nm)
    if tipos[fid] == 'bloco':
        a, b = retangulo(g); v['comp_m'] = round(a, 2); v['larg_m'] = round(b, 2)
        if b > 0 and a > 0: v['along'] = round(b / a, 2); v['forma_pl'] = 'alongado' if b / a < 0.5 else 'equidimensional'
        pt = g.PointOnSurface(); v['posicao'] = 'sobre rocha' if any(pt.Within(r) for r in rocha) else 'sobre solo'
        hh = h_exposta(fid, g, todos)
        if hh is None: semh += 1
        else:
            h, ib = hh; v['incl_base'] = round(ib, 1)
            h = max(h, 0.0); v['h_exp'] = round(h, 2)
            if b > 0: v['ind_exp'] = round(h / b, 3)
            vol = np.pi / 6 * a * b * h; v['vol_m3'] = round(vol, 3); v['massa_t'] = round(vol * RHO, 3)
    d = declividade(g)
    if d: v['decl_med'] = round(d[0], 1); v['decl_max'] = round(d[1], 1)
    for nm, val in v.items(): f.SetField(nm, val)
    bl.SetFeature(f)
    if k % 250 == 0: log(f'{k}/{len(todos)} [{time.time()-t0:.0f}s]')
ds.CommitTransaction(); ds = None
log(f'FIM: {k} feicoes, {semh} blocos sem altura (MDS sem dado ou bloco grande demais) [{time.time()-t0:.0f}s]')
