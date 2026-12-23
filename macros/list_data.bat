@echo off
rem Lists the newest ChemStation data folders. Changes nothing on the PC.
dir C:\Chem32\1\DATA /ad /o-d > Z:\data\_list.tmp 2>&1
echo ---- >> Z:\data\_list.tmp
for /f "delims=" %%d in ('dir C:\Chem32\1\DATA /ad /b /o-d') do (dir "C:\Chem32\1\DATA\%%d" /s >> Z:\data\_list.tmp & goto e)
:e
move /y Z:\data\_list.tmp Z:\data\pc_data_list.txt >nul
