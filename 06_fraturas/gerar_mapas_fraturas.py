
"""Gera os mapas das fraturas por afloramento no QGIS (rodar no console Python do QGIS).
Usa as camadas 'Fraturas' (fraturas_tracos_final.gpkg), 'Paredões-fonte' e 'Ortofoto' já carregadas."""
from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont
import os
from collections import defaultdict
P=QgsProject.instance(); L={l.name().split(',')[0]:l for l in P.mapLayers().values()}
tr=L['Fraturas']; par=L['Paredões-fonte']; orto=L['Ortofoto']; tr.setName('Fraturas')
OUT='C:/Users/Arthur/Desktop/Mestrado/01_GIS/10_claudcompare/fraturas_final/mapas/'; os.makedirs(OUT,exist_ok=True)
def txt(lay,s,x,y,w,h,size,bold=False,cor=QColor(0,0,0)):
    it=QgsLayoutItemLabel(lay); it.setText(s)
    f=QgsTextFormat(); fo=QFont('Arial'); fo.setBold(bold); f.setFont(fo); f.setSize(size); f.setColor(cor); it.setTextFormat(f)
    lay.addLayoutItem(it); it.attemptMove(QgsLayoutPoint(x,y)); it.attemptResize(QgsLayoutSize(w,h)); return it
def mapa(nome,titulo,sub,ext,fname):
    old=P.layoutManager().layoutByName(nome)
    if old: P.layoutManager().removeLayout(old)
    lay=QgsPrintLayout(P); lay.initializeDefaults(); lay.setName(nome)
    lay.pageCollection().page(0).setPageSize('A4',QgsLayoutItemPage.Landscape)
    txt(lay,titulo,10,7,277,10,16,True,QColor(31,56,100)); txt(lay,sub,10,17,277,7,8.5)
    m=QgsLayoutItemMap(lay); lay.addLayoutItem(m); m.attemptMove(QgsLayoutPoint(10,26)); m.attemptResize(QgsLayoutSize(210,172))
    m.setLayers([tr,par,orto]); m.setKeepLayerSet(True)
    ar=210/172; cx,cy=ext.center().x(),ext.center().y(); w,h=ext.width(),ext.height()
    if w/h<ar: w=h*ar
    else: h=w/ar
    m.setExtent(QgsRectangle(cx-w/2,cy-h/2,cx+w/2,cy+h/2)); m.setFrameEnabled(True)
    g=QgsLayoutItemMapGrid('grade',m); m.grids().addGrid(g)
    g.setStyle(QgsLayoutItemMapGrid.FrameAnnotationsOnly); g.setAnnotationEnabled(True)
    cand=[10,20,25,50,100,200,250,500]; iv=min(cand,key=lambda c:abs(w/4-c))
    g.setIntervalX(iv); g.setIntervalY(iv); g.setAnnotationPrecision(0)
    fa=QgsTextFormat(); fa.setFont(QFont('Arial')); fa.setSize(6); g.setAnnotationTextFormat(fa)
    g.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll,QgsLayoutItemMapGrid.Right); g.setAnnotationDisplay(QgsLayoutItemMapGrid.HideAll,QgsLayoutItemMapGrid.Top)
    g.setAnnotationDirection(QgsLayoutItemMapGrid.Vertical,QgsLayoutItemMapGrid.Left)
    lg=QgsLayoutItemLegend(lay); lay.addLayoutItem(lg); lg.setLinkedMap(m); lg.setTitle('Legenda'); lg.setAutoUpdateModel(False)
    root=lg.model().rootGroup(); root.clear(); root.addLayer(tr); root.addLayer(par)
    root.findLayer(tr).setCustomProperty('legend/title-label','Fraturas, por família\n(dir. de mergulho/mergulho)')
    lg.setLegendFilterByMapEnabled(True); lg.attemptMove(QgsLayoutPoint(226,28)); lg.setResizeToContents(True)
    for st in (QgsLegendStyle.Title,QgsLegendStyle.Group,QgsLegendStyle.Subgroup,QgsLegendStyle.SymbolLabel):
        tf=lg.style(st).textFormat(); tf.setFont(QFont('Arial')); tf.setSize(10 if st==QgsLegendStyle.Title else 8); lg.rstyle(st).setTextFormat(tf)
    sb=QgsLayoutItemScaleBar(lay); lay.addLayoutItem(sb); sb.setStyle('Single Box'); sb.setLinkedMap(m); sb.setUnits(QgsUnitTypes.DistanceMeters)
    sb.setUnitLabel('m'); sb.setNumberOfSegmentsLeft(0); sb.setNumberOfSegments(2); alvo=w/210*25; sb.setUnitsPerSegment(min([5,10,20,25,50,100,200,250,500],key=lambda c:abs(c-alvo)))
    sbf=QgsTextFormat(); sbf.setFont(QFont('Arial')); sbf.setSize(8); sb.setTextFormat(sbf); sb.setHeight(3); sb.setSegmentSizeMode(QgsScaleBarSettings.SegmentSizeFixed); sb.attemptMove(QgsLayoutPoint(228,148)); sb.update()
    na=QgsLayoutItemPicture(lay); lay.addLayoutItem(na); na.setPicturePath(':/images/north_arrows/layout_default_north_arrow.svg')
    na.attemptMove(QgsLayoutPoint(270,120)); na.attemptResize(QgsLayoutSize(10,16)); na.setLinkedMap(m)
    txt(lay,'SIRGAS 2000 / UTM 24S (EPSG:31984)\nBase: ortofoto de VANT\nTraços: CloudCompare, plugin Compass\nElaboração: o autor (2026)',226,172,65,25,7)
    P.layoutManager().addLayout(lay)
    ex=QgsLayoutExporter(lay); s=QgsLayoutExporter.ImageExportSettings(); s.dpi=200
    return ex.exportToImage(OUT+fname+'.png',s), ex.exportToPdf(OUT+fname+'.pdf',QgsLayoutExporter.PdfExportSettings())
bb={}; n=defaultdict(int)
for f in tr.getFeatures():
    a=f['afloramento']; e=f.geometry().boundingBox(); n[a]+=f['usar']
    if a in bb: bb[a].combineExtentWith(e)
    else: bb[a]=QgsRectangle(e)
desc={'P1a':'paredão 1, setor oeste','P1b':'paredão 1, setor central','P2':'paredão 2','P3':'paredão 3','P4':'paredão 4'}
SUB='Traços mapeados sobre a nuvem de pontos, projetados na ortofoto e coloridos pela família. Famílias preliminares, a confirmar no OpenStereo. n = {} medidas.'
def gerar(lista=None):
    for a in (lista or sorted(bb)):
        e=QgsRectangle(bb[a]); e.grow(12)
        print(a, mapa(f'Fraturas {a}',f'Fraturas do afloramento {a} ({desc[a]})',SUB.format(n[a]),e,f'mapa_fraturas_{a}'))

def geral():
    rend=tr.renderer().clone()
    root=QgsRuleBasedRenderer.Rule(None)
    for exp,cor,lab,wd in (("left(familia,2)='F1'",'215,25,28','F1 (ver cada afloramento)','0.7'),("left(familia,2)='F2'",'43,131,186','F2 (ver cada afloramento)','0.7'),("left(familia,2)='F3'",'26,150,65','F3 baixo mergulho (< 30°)','0.7'),("familia='não usada'",'160,160,160','Não usada (traço quase reto)','0.3')):
        root.appendChild(QgsRuleBasedRenderer.Rule(QgsLineSymbol.createSimple({'color':cor,'width':wd}),filterExp=exp,label=lab))
    tr.setRenderer(QgsRuleBasedRenderer(root))
    pl=QgsPalLayerSettings(); pl.fieldName="'Paredão '||\"id\""; pl.isExpression=True
    tf=QgsTextFormat(); tf.setFont(QFont('Arial')); tf.setSize(9); tf.setColor(QColor(255,255,255)); b=QgsTextBufferSettings(); b.setEnabled(True); b.setColor(QColor(0,0,0)); b.setSize(1); tf.setBuffer(b); fo=tf.font(); fo.setBold(True); tf.setFont(fo); pl.setFormat(tf)
    pl.placement=QgsPalLayerSettings.Horizontal if hasattr(QgsPalLayerSettings,'Horizontal') else Qgis.LabelPlacement.Horizontal
    par.setLabeling(QgsVectorLayerSimpleLabeling(pl)); par.setLabelsEnabled(True)
    e=QgsRectangle(tr.extent()); e.combineExtentWith(par.extent()); e.grow(30)
    try:
        print('geral', mapa('Fraturas geral','Fraturas mapeadas nos paredões-fonte','Traços sobre a ortofoto. As famílias F1 e F2 têm atitudes diferentes em cada afloramento (ver mapas individuais). Famílias preliminares, a confirmar no OpenStereo. n = {} medidas.'.format(sum(n.values())),e,'mapa_fraturas_geral'))
    finally:
        tr.setRenderer(rend); par.setLabelsEnabled(False); tr.triggerRepaint(); par.triggerRepaint()
