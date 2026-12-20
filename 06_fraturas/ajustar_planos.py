"""Ajuste de planos aos traços de fratura exportados do plugin Compass (CloudCompare).
Método: mínimos quadrados ortogonais (decomposição em valores singulares) sobre os vértices
de cada traço, como no ajuste de planos do Compass (Thiele et al., 2017).
Saídas por traço: direção de mergulho (0-360), mergulho (0-90), centro, comprimento,
índice de não-colinearidade (s2/s1) e RMS do ajuste."""
import csv, sys, collections, numpy as np
def ler_tracos(caminho):
    tr = collections.defaultdict(list)
    for x in csv.DictReader(open(caminho, encoding='utf-8', errors='ignore')):
        tr[x['Trace_id']].append((float(x['Start_x']), float(x['Start_y']), float(x['Start_z'])))
        tr[x['Trace_id']].append((float(x['End_x']), float(x['End_y']), float(x['End_z'])))
    return tr
def ajustar(P):
    P = np.unique(np.round(np.array(P), 4), axis=0)
    if len(P) < 4: return None
    c = P.mean(0); u, s, vt = np.linalg.svd(P - c, full_matrices=False)
    n = vt[2]
    if n[2] < 0: n = -n
    dip = float(np.degrees(np.arccos(np.clip(n[2], -1, 1))))
    dd = float(np.degrees(np.arctan2(n[0], n[1])) % 360)
    rms = float(np.sqrt(np.mean(((P - c) @ n) ** 2)))
    L = float(np.ptp((P - c) @ vt[0]))
    return dict(dip_dir=round(dd, 1), dip=round(dip, 1), cx=c[0], cy=c[1], cz=c[2], comprimento_m=round(L, 2),
                nao_colinear=round(float(s[1] / s[0]), 3), rms_m=round(rms, 3), n_pontos=len(P))
