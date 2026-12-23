@echo off
rem Copies the newest PI_RUN data folder to Z:\data. The original stays on the PC.
for /f "delims=" %%d in ('dir "C:\Chem32\1\DATA\PI_RUN*" /ad /b /o-d') do (set "N=%%d" & goto e)
:e
xcopy "C:\Chem32\1\DATA\%N%" "Z:\data\%N%\" /e /i /h /k /y /q > Z:\data\_copy.tmp 2>&1
echo exit %ERRORLEVEL% >> Z:\data\_copy.tmp
move /y Z:\data\_copy.tmp Z:\data\copy_done.txt >nul
