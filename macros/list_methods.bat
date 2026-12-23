@echo off
rem Lists the PI_ methods on this PC into Z:\data\methods_list.txt. Changes nothing.
dir "C:\Chem32\1\METHODS\PI_*.M" /ad /b > Z:\data\methods_list.tmp 2>nul
move /y Z:\data\methods_list.tmp Z:\data\methods_list.txt >nul
