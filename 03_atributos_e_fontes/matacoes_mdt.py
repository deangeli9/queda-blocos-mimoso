# -*- coding: utf-8 -*-
"""Matacoes aflorados: blocos com comprimento > 10 m (5 celulas do MDT de 2 m) passam a ser tratados como relevo.
1) grava subclasse = 'matacao' (ou 'bloco') na camada blocos de revisao_blocos.gpkg
2) gera MDT_unificado_v6_2m_matacoes.tif: dentro de cada matacao, MDT + (MDS medio na celula de 2 m - MDT),
   limitado a [0, h_exp] para cortar copas de arvores. Fora dos matacoes o MDT nao muda."""
import numpy as np
from osgeo import gdal, ogr
gdal.UseExceptions()
G = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/'; B = G + 'MDT/BLOCOS/'
LIM = 10.0
mdt = gdal.Open(G + 'MDT/MDT_unificado_v6_2m.tif'); gt = mdt.GetGeoTransform(); Z = mdt.GetRasterBand(1).ReadAsArray().astype(np.float64)
ndv = mdt.GetRasterBand(1).GetNoDataValue(); valido = Z != ndv
ds = ogr.Open(B + 'revisao_blocos.gpkg', 1); bl = ds.GetLayerByName('blocos')
if bl.GetLayerDefn().GetFieldIndex('subclasse') < 0:
    fd = ogr.FieldDefn('subclasse', ogr.OFTString); fd.SetWidth(20); bl.CreateField(fd)
mat = []; ds.StartTransaction()
for f in bl:
    if (f.GetField('tipo') or 'bloco') != 'bloco': f.SetFieldNull('subclasse')
    else:
        c = f.GetField('comp_m') or 0
        if c > LIM: f.SetField('subclasse', 'matacao'); mat.append((f.GetGeometryRef().Clone(), f.GetField('h_exp') or 0))
        else: f.SetField('subclasse', 'bloco')
    bl.SetFeature(f)
ds.CommitTransaction(); ds = None
Zn = Z.copy(); mudou = 0; alt = []
for g, h in mat:
    xmin, xmax, ymin, ymax = g.GetEnvelope()
    c0 = int((xmin - gt[0]) / gt[1]); c1 = int((xmax - gt[0]) / gt[1]) + 1; r0 = int((ymax - gt[3]) / gt[5]); r1 = int((ymin - gt[3]) / gt[5]) + 1
    W, H = c1 - c0, r1 - r0; x0 = gt[0] + c0 * gt[1]; y0 = gt[3] + r0 * gt[5]
    mem = gdal.GetDriverByName('MEM').Create('', W, H, 1, gdal.GDT_Byte); mem.SetGeoTransform((x0, gt[1], 0, y0, 0, gt[5]))
    mv = ogr.GetDriverByName('MEM').CreateDataSource('m'); ml = mv.CreateLayer('l'); ft = ogr.Feature(ml.GetLayerDefn()); ft.SetGeometry(g); ml.CreateFeature(ft)
    gdal.RasterizeLayer(mem, [1], ml, burn_values=[1]); msk = mem.ReadAsArray().astype(bool)
    s = gdal.Warp('', G + 'MDS/MDS_TOTAL.tif', format='MEM', outputBounds=(x0, y0 + H * gt[5], x0 + W * gt[1], y0), width=W, height=H,
                  resampleAlg='average', srcNodata=-32767, dstNodata=np.nan, outputType=gdal.GDT_Float32).ReadAsArray().astype(np.float64)
    sub = Z[r0:r1, c0:c1]; ok = msk & np.isfinite(s) & valido[r0:r1, c0:c1]
    dh = np.clip(s - sub, 0, max(h, 0)); nz = Zn[r0:r1, c0:c1]; nz[ok] = sub[ok] + dh[ok]
    mudou += int(ok.sum()); alt += list(dh[ok])
out = gdal.GetDriverByName('GTiff').Create(G + 'MDT/MDT_unificado_v6_2m_matacoes.tif', Z.shape[1], Z.shape[0], 1, gdal.GDT_Float32, ['COMPRESS=DEFLATE'])
out.SetGeoTransform(gt); out.SetProjection(mdt.GetProjection()); b = out.GetRasterBand(1); b.SetNoDataValue(ndv); b.WriteArray(Zn.astype(np.float32)); out = None
alt = np.array(alt)
print(f'matacoes: {len(mat)} | celulas alteradas: {mudou} | elevacao acrescida p50/p90/max: {np.percentile(alt,50):.1f} / {np.percentile(alt,90):.1f} / {alt.max():.1f} m')
