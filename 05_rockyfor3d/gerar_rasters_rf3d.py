# -*- coding: utf-8 -*-
"""Rasters de entrada do Rockyfor3D (ESRI ASCII, grade do MDT de 2 m, NODATA -9999).
Comuns (pasta 00_comum): dem (MDT v6 2 m com matacoes reincorporados), soiltype, rg70, rg20, rg10 (Terreno v5).
Cenarios (uma pasta cada, com rockdensity, d1, d2, d3, blshape):
  01_ref_paredao_P50  fonte rochosa (paredoes, rocha 5/6, decl >= 40), bloco P50 da subclasse bloco
  02_ref_paredao_P95  fonte rochosa, bloco P95
  03_ref_blocos       138 blocos expostos (indice >= 0,5 e inclinacao >= 35 nas duas medidas), cada um com suas medidas
  04_caos             fonte rochosa com bloco P95 + todos os blocos do inventario (inclusive matacoes) com suas medidas
Blocos como fonte: uma celula por bloco (a que contem o ponto interno do poligono), d1 = comprimento, d2 = largura,
d3 = altura exposta (minimo de 0,1 m), limitadas a 20 m (limite do modelo). Forma elipsoidal (blshape 2). Densidade 2700 kg/m3."""
import os, numpy as np
from osgeo import gdal, ogr
gdal.UseExceptions()
R = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/'; OUT = R + '11_rockyfor3d/'
P50 = (1.98, 1.27, 0.50); P95 = (6.68, 4.16, 2.22); RHO = 2700; DMAX = 20.0
dem = gdal.Open(R + '09_raster/MDT/MDT_unificado_v6_2m_matacoes.tif'); gt = dem.GetGeoTransform(); Z = dem.ReadAsArray().astype(np.float64)
ny, nx = Z.shape; valido = Z != -9999
def salvar(pasta, nome, A, inteiro=False):
    os.makedirs(OUT + pasta, exist_ok=True); A = np.where(valido, A, -9999)
    with open(OUT + pasta + '/' + nome + '.asc', 'w') as f:
        f.write(f'ncols {nx}\nnrows {ny}\nxllcorner {gt[0]}\nyllcorner {gt[3] + ny * gt[5]}\ncellsize {gt[1]}\nNODATA_value -9999\n')
        np.savetxt(f, A, fmt='%d' if inteiro else '%.2f')
    open(OUT + pasta + '/' + nome + '.prj', 'w').write(dem.GetProjection())
def rasterizar(lyr, campo=None, val=1, tipo=gdal.GDT_Float64):
    m = gdal.GetDriverByName('MEM').Create('', nx, ny, 1, tipo); m.SetGeoTransform(gt); m.GetRasterBand(1).Fill(0)
    gdal.RasterizeLayer(m, [1], lyr, options=[f'ATTRIBUTE={campo}'] if campo else [], burn_values=[] if campo else [val]); return m.ReadAsArray()
# comuns
salvar('00_comum', 'dem', Z)
tds = ogr.Open(R + '02_base_dados/00_autoral/02_BASE_ROCKYFOR3D/rf3d_terreno_v5.gpkg'); tl = tds.GetLayer('terreno')
salvar('00_comum', 'soiltype', rasterizar(tl, 'SOILTYPE', tipo=gdal.GDT_Int16), inteiro=True)
for c in ('RG70', 'RG20', 'RG10'): salvar('00_comum', c.lower(), rasterizar(tl, c))
# fonte rochosa
fds = ogr.Open(R + '09_raster/MDT/BLOCOS/fontes_referencia.gpkg'); rocha = rasterizar(fds.GetLayer('fonte_rocha')) > 0
# blocos como fonte: uma celula por bloco
ids = ogr.Open(R + '09_raster/MDT/BLOCOS/revisao_blocos.gpkg'); bl = ids.GetLayer('blocos')
def celulas_blocos(filtro):
    bl.SetAttributeFilter(filtro); out = {}
    for f in bl:
        p = f.GetGeometryRef().PointOnSurface(); c = int((p.GetX() - gt[0]) / gt[1]); r = int((p.GetY() - gt[3]) / gt[5])
        a, b, h = f.GetField('comp_m') or 0, f.GetField('larg_m') or 0, f.GetField('h_exp') or 0
        d = (min(max(a, .1), DMAX), min(max(b, .1), DMAX), min(max(h, .1), DMAX))
        if (r, c) not in out or np.prod(d) > np.prod(out[(r, c)]): out[(r, c)] = d   # duas pedras na mesma celula: fica a maior
    return out
def cenario(pasta, dims_rocha, blocos):
    rho = np.zeros(Z.shape); D = [np.zeros(Z.shape) for _ in range(3)]
    if dims_rocha:
        rho[rocha] = RHO
        for i in range(3): D[i][rocha] = dims_rocha[i]
    for (r, c), d in blocos.items():
        rho[r, c] = RHO
        for i in range(3): D[i][r, c] = d[i]
    shp = np.where(rho > 0, 2, 0)
    salvar(pasta, 'rockdensity', rho, True); salvar(pasta, 'blshape', shp, True)
    for i in range(3): salvar(pasta, f'd{i+1}', D[i])
    import shutil, glob
    for fc in glob.glob(OUT + '00_comum/*'): shutil.copy(fc, OUT + pasta + '/')   # o Rockyfor3D le todos os rasters da mesma pasta
    return int((rho > 0).sum())
ref = celulas_blocos("tipo='bloco' AND ind_exp >= 0.5 AND decl_med >= 35 AND incl_base >= 35")
todos = celulas_blocos("tipo='bloco'")
n = {}
n['01_ref_paredao_P50'] = cenario('01_ref_paredao_P50', P50, {})
n['02_ref_paredao_P95'] = cenario('02_ref_paredao_P95', P95, {})
n['03_ref_blocos'] = cenario('03_ref_blocos', None, ref)
n['04_caos'] = cenario('04_caos', P95, todos)
print('celulas-fonte:', n, '| blocos ref:', len(ref), '| blocos caos:', len(todos), '| cortados em 20 m:', sum(1 for d in todos.values() if max(d) >= DMAX))
