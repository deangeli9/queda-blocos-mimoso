@echo off

:w

tasklist /FI "IMAGENAME eq RF3D_cmd_64.exe" | find /I "RF3D_cmd_64.exe" >nul

if not errorlevel 1 (ping -n 21 127.0.0.1 >nul & goto w)

echo START 02_ref_paredao_P95 500 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/02_ref_paredao_P95/" -s 500 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\02_ref_paredao_P95\_log_rf3d_500sims.txt" 2>&1

echo END 02_ref_paredao_P95 500 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

echo START 04_caos 500 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/04_caos/" -s 500 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\04_caos\_log_rf3d_500sims.txt" 2>&1

echo END 04_caos 500 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

echo START 04_caos 1000 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/04_caos/" -s 1000 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\04_caos\_log_rf3d_1000sims.txt" 2>&1

echo END 04_caos 1000 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

echo START 01_ref_paredao_P50 100 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/01_ref_paredao_P50/" -s 100 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\01_ref_paredao_P50\_log_rf3d_100sims.txt" 2>&1

echo END 01_ref_paredao_P50 100 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

echo START 03_ref_blocos 1000 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/03_ref_blocos/" -s 1000 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\03_ref_blocos\_log_rf3d_1000sims.txt" 2>&1

echo END 03_ref_blocos 1000 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"

