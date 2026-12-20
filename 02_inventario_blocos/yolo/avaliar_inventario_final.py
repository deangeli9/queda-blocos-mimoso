# Reavalia os detectores nas oito parcelas de teste contra o inventario final (revisao_blocos.gpkg),
# usando as predicoes ja gravadas. Duas reguas: sobreposicao > 30% do menor poligono e IoU > 0,5.
# Saida: aval_final_inventario_2026-12-20.json
import json, geopandas as gpd
B = 'C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/'; Y = B + 'yolo/'
teste = [106, 116, 127, 138, 147, 157, 165, 169]
par = gpd.read_file(B + 'revisao_blocos.gpkg', layer='parcelas'); bl = gpd.read_file(B + 'revisao_blocos.gpkg', layer='blocos')
geo = {k: par[par.parcela == k].union_all() for k in teste}
gold = {k: list(bl[(bl.parcela == k) & (bl.tipo == 'bloco')].geometry) for k in teste}
ign = {k: [g.buffer(0.3) for g in bl[(bl.parcela == k) & (bl.tipo.isin(['blocos_solo', 'laje', 'afloramento']))].geometry] for k in teste}

def ler(fn, campo, lim, k):
    d = gpd.read_file(Y + fn); d = d[d[campo] >= lim]; out = []
    for g in d.geometry:
        if g is None or g.is_empty: continue
        if not g.is_valid: g = g.buffer(0)
        p = g.representative_point()
        if p.within(geo[k]) and not any(p.within(i) for i in ign[k]): out.append(g)
    return out

def h30(a, lst): return any(a.intersects(b) and a.intersection(b).area > 0.3 * min(a.area, b.area) for b in lst)
def h50(a, lst):
    for b in lst:
        if a.intersects(b):
            i = a.intersection(b).area
            if i / (a.area + b.area - i) > 0.5: return True
    return False

casos = {'RF + SAM (ECW)': ('_t_sam_{k}.gpkg', 'prob_media', 0.2), 'YOLO11s v3 (ECW)': ('_o_v3s_ecw_{k}.gpkg', 'conf', 0.05),
         'YOLO11s v3 (TIFF)': ('_o_v3s_tif_{k}.gpkg', 'conf', 0.05), 'YOLO11s v4 (TIFF)': ('_o_v4s_tif_{k}.gpkg', 'conf', 0.05),
         'YOLO11s v4, 0,03 (TIFF)': ('_o_v4s_tif_0.03_{k}.gpkg', 'conf', 0.03), 'YOLO11s v5, 0,15 (TIFF)': ('_e_v5s_tif_0.15_{k}.gpkg', 'conf', 0.15),
         'YOLO11m v6, 0,20 (TIFF)': ('_e_v6m_tif_0.2_{k}.gpkg', 'conf', 0.2), 'YOLO11l v6, 0,20 (TIFF)': ('_e_v6l_tif_0.2_{k}.gpkg', 'conf', 0.2)}
pred = {m: {k: ler(fn.format(k=k), c, l, k) for k in teste} for m, (fn, c, l) in casos.items()}
pred['RF + SAM + YOLO11s v3 (ECW)'] = {k: pred['RF + SAM (ECW)'][k] + [g for g in pred['YOLO11s v3 (ECW)'][k] if not h30(g, pred['RF + SAM (ECW)'][k])] for k in teste}
ha = sum(geo[k].area for k in teste) / 1e4; res = {}
for m in pred:
    for nome, hit in (('30', h30), ('iou50', h50)):
        P = tp = V = ach = Vs = As = 0
        for k in teste:
            p = pred[m][k]; g = gold[k]; P += len(p); tp += sum(hit(x, g) for x in p)
            hh = [hit(v, p) for v in g]; V += len(g); ach += sum(hh); Vs += sum(v.area < 1 for v in g); As += sum(h for h, v in zip(hh, g) if v.area < 1)
        pr, rc = tp / max(1, P), ach / max(1, V)
        res[f'{m} | {nome}'] = dict(precisao=round(pr, 2), revocacao=round(rc, 2), f1=round(2 * pr * rc / max(1e-9, pr + rc), 3),
                                    pequenos=f'{As}/{Vs}', falsos_ha=round((P - tp) / ha, 1), marcados=P, blocos=V)
        print(m, nome, res[f'{m} | {nome}'])
json.dump(res, open(Y + 'aval_final_inventario_2026-12-20.json', 'w'), indent=1)
