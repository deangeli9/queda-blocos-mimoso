import os, sys
def main():
    os.chdir('C:/Users/Arthur/Desktop/Mestrado/01_GIS/09_raster/MDT/BLOCOS/yolo')
    from ultralytics import YOLO
    base, nome, lote, dados = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    m = YOLO(base)
    m.train(data=dados, imgsz=640, batch=lote, epochs=150, patience=30, workers=4, device=0, amp=True,
            project='treinos', name=nome, exist_ok=True, degrees=90, flipud=0.5, fliplr=0.5, mosaic=1.0, hsv_h=0.01, hsv_s=0.3, hsv_v=0.3, plots=True, verbose=False)
    print('FIM TREINO', nome, flush=True)
if __name__ == '__main__':
    main()
