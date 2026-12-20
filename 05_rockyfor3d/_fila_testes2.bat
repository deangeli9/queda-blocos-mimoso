@echo off
:w
findstr \C:"END 03_ref_blocos" "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt" >nul 2>&1
if errorlevel 1 (ping -n 31 127.0.0.1 >nul & goto w)
echo START altura i0 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i0/" -s 100 -w 0 -t 0 -n 0 -v 2 -i 0 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i0/_log_rf3d.txt" 2>&1
echo END altura i0 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
echo START altura i0.5 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i0.5/" -s 100 -w 0 -t 0 -n 0 -v 2 -i 0.5 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i0.5/_log_rf3d.txt" 2>&1
echo END altura i0.5 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
echo START altura i1 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i1/" -s 100 -w 0 -t 0 -n 0 -v 2 -i 1 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i1/_log_rf3d.txt" 2>&1
echo END altura i1 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
echo START altura i2 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
"C:\Program Files\Nature_Analytics\Rockyfor3D\bin\RF3D_cmd_64.exe" -p "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i2/" -s 100 -w 0 -t 0 -n 0 -v 2 -i 2 -y 0 -1 0 -2 0 -3 0 -e 0 -m 0 -c 10 > "C:/Users/Arthur/Desktop/Mestrado/01_GIS/11_rockyfor3d/05_teste_altura_inicial/i2/_log_rf3d.txt" 2>&1
echo END altura i2 %date% %time% >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
echo FILA2 CONCLUIDA >> "C:\Users\Arthur\Desktop\Mestrado\01_GIS\11_rockyfor3d\_fila_testes_log.txt"
