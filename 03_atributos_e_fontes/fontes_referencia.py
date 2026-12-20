# -*- coding: utf-8 -*-
"""Zonas-fonte do cenario de referencia.
 - Fonte rochosa: dentro dos paredoes delimitados (exceto o 5), celulas de 2 m com declividade >= 40 graus (limiar de Loye et al., 2009, populacao de escarpa por mistura
   de gaussianas na distribuicao de declividade do MDT, 4 populacoes) dentro das unidades de soiltype 5 e 6 (Terreno v5).
 - Fonte em blocos: blocos do inventario com indice de exposicao >= 0,5 e inclinacao >= 35 graus nas duas medidas independentes:
   declividade mediana do MDT de 2 m no entorno (decl_med) e inclinacao do plano de apoio no MDS (incl_base)."""
import numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions()
R = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'
LIM = 40.0
mdt = gdal.Open(R + '09_raster/MDT/MDT_unificado_v6_2m.tif'); gt = mdt.GetGeoTransform(); Z = mdt.GetRasterBand(1).ReadAsArray().astype(float)
nd = mdt.GetRasterBand(1).GetNoDataValue(); Z[Z == nd] = np.nan
gy, gx = np.gradient(Z, 2.0, 2.0); S = np.degrees(np.arctan(np.hypot(gx, gy)))
mem = gdal.GetDriverByName('MEM').Create('', Z.shape[1], Z.shape[0], 1, gdal.GDT_Byte); mem.SetGeoTransform(gt); mem.SetProjection(mdt.GetProjection())
ter = ogr.Open(R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_terreno_v5.gpkg'); tl = ter.GetLayer('terreno'); tl.SetAttributeFilter('SOILTYPE IN (5,6)')
gdal.RasterizeLayer(mem, [1], tl, burn_values=[1]); rocha = mem.GetRasterBand(1).ReadAsArray().astype(bool)
# so dentro dos paredoes delimitados (1 a 4 e 6; o 5 saiu por estar todo sob vegetacao). Fora deles, a declividade alta
# na rocha vem do proprio relevo de matacoes e afloramentos isolados, que entram como fonte em blocos se estiverem expostos.
pds = ogr.Open(R + '10_claudcompare/nuvens_paredoes/paredoes_fonte_ajustado.shp'); pl = pds.GetLayer(); pl.SetAttributeFilter('id <> 5')
mp = gdal.GetDriverByName('MEM').Create('', Z.shape[1], Z.shape[0], 1, gdal.GDT_Byte); mp.SetGeoTransform(gt); mp.SetProjection(mdt.GetProjection())
gdal.RasterizeLayer(mp, [1], pl, burn_values=[1]); dentro_par = mp.GetRasterBand(1).ReadAsArray().astype(bool)
fonte = rocha & (S >= LIM) & dentro_par
out = R + '09_raster/MDT/BLOCOS/fontes_referencia.gpkg'
drv = ogr.GetDriverByName('GPKG')
import os
if os.path.exists(out): drv.DeleteDataSource(out)
ds = drv.CreateDataSource(out); srs = osr.SpatialReference(); srs.ImportFromEPSG(31984)
m2 = gdal.GetDriverByName('MEM').Create('', Z.shape[1], Z.shape[0], 1, gdal.GDT_Byte); m2.SetGeoTransform(gt); m2.SetProjection(mdt.GetProjection()); m2.GetRasterBand(1).WriteArray(fonte.astype(np.uint8))
ly = ds.CreateLayer('fonte_rocha', srs, ogr.wkbPolygon); ly.CreateField(ogr.FieldDefn('v', ogr.OFTInteger))
gdal.Polygonize(m2.GetRasterBand(1), m2.GetRasterBand(1), ly, 0)
lb = ds.CreateLayer('fonte_blocos', srs, ogr.wkbMultiPolygon)
inv = ogr.Open(R + '09_raster/MDT/BLOCOS/revisao_blocos.gpkg'); bl = inv.GetLayer('blocos'); bl.SetAttributeFilter("tipo='bloco' AND ind_exp >= 0.5 AND decl_med >= 35 AND incl_base >= 35")
for fn in ('subclasse', 'comp_m', 'larg_m', 'h_exp', 'vol_m3', 'ind_exp', 'decl_med'):
    fd = bl.GetLayerDefn().GetFieldDefn(bl.GetLayerDefn().GetFieldIndex(fn)); lb.CreateField(fd)
nb = 0
for f in bl:
    nf = ogr.Feature(lb.GetLayerDefn()); nf.SetGeometry(ogr.ForceToMultiPolygon(f.GetGeometryRef().Clone()))
    for fn in ('subclasse', 'comp_m', 'larg_m', 'h_exp', 'vol_m3', 'ind_exp', 'decl_med'): nf.SetField(fn, f.GetField(fn))
    lb.CreateFeature(nf); nb += 1
ds = None
print(f'fonte rochosa: {int(fonte.sum())} celulas ({fonte.sum()*4/1e4:.2f} ha) de {int(rocha.sum())} celulas de rocha (5 e 6) | fonte em blocos: {nb}')
