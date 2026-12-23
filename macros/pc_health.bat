@echo off
rem Read-only health check of the HPLC PC. Changes nothing. Copy it to the Desktop first, then right-click, Run as administrator.
set OUT=%~dp0pc_health.txt
echo PC health %DATE% %TIME% > "%OUT%"
net session >nul 2>&1 && (echo administrator: yes >> "%OUT%") || (echo administrator: NO, disk SMART and some logs will be missing >> "%OUT%")
echo === model and age === >> "%OUT%"
wmic computersystem get Manufacturer,Model,TotalPhysicalMemory /value | findstr "=" >> "%OUT%"
wmic bios get ReleaseDate,SMBIOSBIOSVersion /value | findstr "=" >> "%OUT%"
wmic os get InstallDate,LastBootUpTime,FreePhysicalMemory /value | findstr "=" >> "%OUT%"
wmic cpu get Name,LoadPercentage /value | findstr "=" >> "%OUT%"
echo === memory modules and use === >> "%OUT%"
wmic memorychip get DeviceLocator,Capacity,Speed,Manufacturer /value | findstr "=" >> "%OUT%"
wmic path Win32_PhysicalMemoryArray get MemoryDevices,MaxCapacity,MemoryErrorCorrection /value | findstr "=" >> "%OUT%"
wmic pagefile get Name,AllocatedBaseSize,CurrentUsage,PeakUsage /value | findstr "=" >> "%OUT%"
echo === result of earlier Windows memory tests === >> "%OUT%"
powershell -NoProfile -Command "try { Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Microsoft-Windows-MemoryDiagnostics-Results'} -ErrorAction Stop | Select-Object -First 3 | ForEach-Object { '{0} {1}' -f $_.TimeCreated,($_.Message -replace '\s+',' ') } } catch { 'never run' }" < nul >> "%OUT%" 2>&1
echo === temperatures (deg C; many Dell PCs report none or a fixed value) === >> "%OUT%"
powershell -NoProfile -Command "try { Get-WmiObject -Namespace root\wmi -Class MSAcpi_ThermalZoneTemperature -ErrorAction Stop | ForEach-Object { '{0}  now {1:N1}  critical {2:N1}' -f $_.InstanceName,($_.CurrentTemperature/10-273.15),($_.CriticalTripPoint/10-273.15) } } catch { 'not reported: ' + $_.Exception.Message }" < nul >> "%OUT%" 2>&1
wmic path Win32_TemperatureProbe get Name,CurrentReading,Status /value >> "%OUT%" 2>&1
echo === fans and voltages (as far as the PC reports them) === >> "%OUT%"
wmic path Win32_Fan get Name,DesiredSpeed,Status /value >> "%OUT%" 2>&1
wmic path Win32_VoltageProbe get Name,CurrentReading,Status /value >> "%OUT%" 2>&1
echo === chassis, power supply and thermal state (3 = safe, 4 = warning, 5 = critical) === >> "%OUT%"
wmic computersystem get BootupState,PowerSupplyState,ThermalState,ChassisBootupState /value | findstr "=" >> "%OUT%"
echo === processes using most memory (MB) === >> "%OUT%"
powershell -NoProfile -Command "Get-Process | Sort-Object WorkingSet -Descending | Select-Object -First 8 | ForEach-Object { '{0}  {1:N0}' -f $_.ProcessName,($_.WorkingSet/1MB) }" < nul >> "%OUT%" 2>&1
echo === physical disks === >> "%OUT%"
wmic diskdrive get Index,Model,Size,Status,InterfaceType,Partitions /value | findstr "=" >> "%OUT%"
echo === which partition is on which disk === >> "%OUT%"
wmic path Win32_LogicalDiskToPartition get Antecedent,Dependent /value | findstr "=" >> "%OUT%"
wmic logicaldisk where "DriveType=2 or DriveType=3" get Caption,VolumeName,FileSystem,Size,FreeSpace /value | findstr "=" >> "%OUT%"
echo === disk predicts its own failure (SMART) === >> "%OUT%"
wmic /namespace:\\root\wmi path MSStorageDriver_FailurePredictStatus get Active,PredictFailure,Reason /value >> "%OUT%" 2>&1
echo === SMART raw values === >> "%OUT%"
powershell -NoProfile -Command "try { Get-WmiObject -Namespace root\wmi -Class MSStorageDriver_FailurePredictData -ErrorAction Stop | ForEach-Object { $_.InstanceName; $d=$_.VendorSpecific; for($i=2;$i -lt 362;$i+=12){ if($d[$i] -ne 0){ $raw=[long]0; for($k=5;$k -ge 0;$k--){$raw=$raw*256+$d[$i+5+$k]}; 'id {0} value {1} worst {2} raw {3}' -f $d[$i],$d[$i+3],$d[$i+4],$raw } } } } catch { 'SMART not readable: ' + $_.Exception.Message }" < nul >> "%OUT%" 2>&1
echo === file system marked damaged === >> "%OUT%"
fsutil dirty query C: >> "%OUT%" 2>&1
fsutil dirty query D: >> "%OUT%" 2>&1
echo === disk errors, crashes, power losses in the last 365 days (count, source, id, latest) === >> "%OUT%"
powershell -NoProfile -Command "$s=(Get-Date).AddDays(-365); try { Get-WinEvent -FilterHashtable @{LogName='System';Level=1,2,3;StartTime=$s} -ErrorAction Stop | Where-Object { $_.ProviderName -match 'disk|ntfs|atapi|iaStor|volmgr|WHEA|Kernel-Power|EventLog|BugCheck|WER-System|volsnap' } | Group-Object ProviderName,Id | Sort-Object Count -Descending | ForEach-Object { '{0,5}  {1}  latest {2}' -f $_.Count,$_.Name,$_.Group[0].TimeCreated } } catch { 'none or not readable: ' + $_.Exception.Message }" < nul >> "%OUT%" 2>&1
echo === latest disk or file system messages === >> "%OUT%"
powershell -NoProfile -Command "try { Get-WinEvent -FilterHashtable @{LogName='System';Level=1,2,3} -ErrorAction Stop | Where-Object { $_.ProviderName -match 'disk|ntfs|atapi|iaStor|volsnap|WHEA' } | Select-Object -First 8 | ForEach-Object { '{0} {1} {2} {3}' -f $_.TimeCreated,$_.ProviderName,$_.Id,($_.Message -replace '\s+',' ') } } catch { 'none' }" < nul >> "%OUT%" 2>&1
echo === ChemStation pieces a backup must contain (folder, files, MB) === >> "%OUT%"
powershell -NoProfile -Command "foreach($p in 'C:\Chem32','C:\Program Files (x86)\Agilent Technologies','C:\Program Files (x86)\Agilent','C:\ProgramData\Agilent','C:\ProgramData\Agilent Technologies','C:\Program Files (x86)\Common Files\Agilent Shared'){ if(Test-Path $p){ $m=Get-ChildItem $p -Recurse -Force -ErrorAction SilentlyContinue | Where-Object {-not $_.PSIsContainer} | Measure-Object Length -Sum; '{0}  files {1}  MB {2:N0}' -f $p,$m.Count,($m.Sum/1MB) } else { $p + '  not there' } }" < nul >> "%OUT%" 2>&1
echo === license files (names only) === >> "%OUT%"
dir /s /b "C:\Program Files (x86)\Agilent Technologies\*.lic" "C:\ProgramData\Agilent*\*.lic" "C:\Chem32\*.lic" >> "%OUT%" 2>nul
echo done >> "%OUT%"
copy /y "%OUT%" Z:\data\pc_health.txt >nul 2>&1 && echo Saved as Z:\data\pc_health.txt || echo Finished. Now copy pc_health.txt from this folder to Z:\data
pause
