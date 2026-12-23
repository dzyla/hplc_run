@echo off
rem Copies every PI_RUN data folder that is not yet in Z:\data. The originals stay on the PC.
for /d %%d in ("C:\Chem32\1\DATA\PI_RUN*") do if not exist "Z:\data\%%~nxd" xcopy "%%d" "Z:\data\%%~nxd\" /e /i /h /k /y /q >> Z:\data\_copy.tmp 2>&1 || echo xcopy failed >> Z:\data\_copy.tmp
findstr /c:"xcopy failed" Z:\data\_copy.tmp >nul 2>&1 && (echo exit 1 >> Z:\data\_copy.tmp) || (echo exit 0 >> Z:\data\_copy.tmp)
move /y Z:\data\_copy.tmp Z:\data\copy_done.txt >nul
