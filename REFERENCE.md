# Reference

## Reading (tested)
| Command | Gives |
|---|---|
| `hplc_health.py` | health of all modules |
| `hplc_health.py --method` | main settings of the loaded method |
| `hplc_health.py --json` | either report as JSON, for logging |
| `hplc_health.py --fields PMP` | field names of a module: PMP, ALS, THM, DAD, FLD |
| `hplc_gate.py status` | overall status |
| `hplc_gate.py text '<expression>'` | a text value |
| `hplc_gate.py num '<expression>'` | a number |

Run `hplc_gate.py` with `venv/bin/python`. Use single quotes around the expression.

Expressions that work here: `AcqStatus$`, `_MethFile$`, `_MethPath$`, `_SeqFile$`, `_DataPath$`, `_DataFile1$` (last data
file), `_AutoPath$` (macro folder), `_ErrMsg$` (last error).

Module values (no quotes around the register):
```
ObjHdrVal(RCPMP1Status[1], "Pressure")              number
ObjHdrText$(RCDAD1Status[1], "NotReadyState_Description")   text
ObjHdrName$(RCPMP1Status[1], 3)                     name of field 3
TabHdrVal(RCPMP1Method[1], "Timetable", "NumberOfRows")     gradient rows
```
`RC<module>1Status` is the live state, `RC<module>1Method` the loaded method.

## Status words
| Word | Meaning |
|---|---|
| PRERUN | ready to run |
| STANDBY | modules switched off |
| NOTREADY | at least one module is not ready; `hplc_health.py` says which and why |
| PREPARING, INJECTING, RUN | run in progress |
| POSTRUN, RAWDATA | finishing |
| OFFLINE, NOMODULE, INITIALIZING | no usable connection to the modules yet |
| ERROR, BREAK | look at the ChemStation screen |

Meanings are from the names and the library, except NOTREADY, which was seen here.

## Control commands (from pychemstation 0.10.13; not tested here unless noted)
Send with `hplc_gate.py raw '<command>' --yes`.

| Command | Does |
|---|---|
| `LampAll ON` / `LampAll OFF` | `ON` accepted; it did not light the DAD lamp while the detector had its lamp fault, and was not needed since (lamp already on). `OFF` not tested |
| `PumpAll ON` / `PumpAll OFF` | tested: pump, at the method's flow |
| `ColumnAll ON` / `ColumnAll OFF` | column oven |
| `PrepRun` | tested: starts the pump at the method flow; did not switch the DAD lamp on |
| `Standby` | lamps and pumps off |
| `LIDoOperation "TURN_ON"` | does not exist in this ChemStation version |
| `macro "SHUTDOWN.MAC" ,go` | whole instrument off |
| `LoadMethod "C:\Chem32\1\METHODS\", "NAME.M"` | load a method |
| `SaveMethod _MethPath$, _MethFile$, "comment"` | **overwrites** the method file |
| `RunMethod "C:\Chem32\1\DATA\",, "name"` | run the loaded method |
| `StopMethod` | stop the run, may open a dialog |
| `LoadSequence _SeqPath$, _SeqFile$` | load a sequence |
| `RunSequence` | run the loaded sequence |
| `SetObjHdrVal RCPMP1Method[1], "Flow", 0.5` | change a setting in memory; the library quotes the register, which failed for reads here |
| `DownloadRCMethod PMP1` | send changed settings to a module (the library does this for DAD1 and THM1) |
| `Exit` | end the talk macro's loop |

## Macros in `hplc_talk.mac`
| Macro | Does |
|---|---|
| `HPLCTalk_Run` | starts a background command processor and the loop in it |
| `HPLCTalk_Loop` | calls `MonitorFile` with `Z:\comm\cmd` and `Z:\comm\reply` |
| `MonitorFile` | the loop: read command, run it, write the answer |
| `HandleError` | writes the error number to `reply` |
| `HPLCTalk_Stop` | ends the command processor, once the loop has ended |

The answer always holds a text and a number. The one you did not ask for is left over from an earlier query: ignore it.

## Python
`from hplc_health import Link` (run from `~/hplc-gate`): `Link().ask('response_num = ObjHdrVal(RCPMP1Status[1], "Pressure")')`
returns `(text, number)`, or `None` on a ChemStation error.

pychemstation's `CommunicationController("/srv/hplc/comm")` works. Its full `HPLCController` (run_method, edit_method,
get_last_run_method_data, ...) is **not ready to use from the Pi**:
- it checks that `C:\...` folders exist, which they do not on the Pi;
- it puts register names in quotes, which this ChemStation rejects for reads (error 40989);
- `run_method` sends `RunMethod` up to 10 times if it does not see the run start, which risks repeated injections.

## Fields: live state

**RCPMP1Status[1]**

```
ObjClass Title ConnectionState_State ConnectionState_Description NotReadyState_State NotReadyState_Description 
ErrorState_State ErrorState_Description RunState Runtime Posttime MethodRuntime MethodPosttime 
IsAcquisitionJobExecuting EMFState_State EMFState_Description NotifyOnAccessRightsChanged FirmwareVersion 
BottleFilling_CurrentAbsolute BottleFilling_CurrentPercent BottleFilling_MaximumAbsolute 
BottleFilling_LimitState_IsNotReady BottleFilling_LimitState_IsError BottleFilling_SolventChannelName 
BottleFilling2_CurrentAbsolute BottleFilling2_CurrentPercent BottleFilling2_MaximumAbsolute 
BottleFilling2_LimitState_IsNotReady BottleFilling2_LimitState_IsError BottleFilling2_SolventChannelName 
BottleFilling3_CurrentAbsolute BottleFilling3_CurrentPercent BottleFilling3_MaximumAbsolute 
BottleFilling3_LimitState_IsNotReady BottleFilling3_LimitState_IsError BottleFilling3_SolventChannelName 
BottleFilling4_CurrentAbsolute BottleFilling4_CurrentPercent BottleFilling4_MaximumAbsolute 
BottleFilling4_LimitState_IsNotReady BottleFilling4_LimitState_IsError BottleFilling4_SolventChannelName Flow 
Flow_DisplayValue Pressure Pressure_DisplayValue MaxPressureMethodLimit MaxPressureMethodLimit_DisplayValue 
MaxPressureSystemLimit MaxPressureSystemLimit_DisplayValue PumpPower Ripple PumpChannel_IsUsed 
PumpChannel_CompositionPercentage PumpChannel_Position1_UserName PumpChannel2_IsUsed 
PumpChannel2_CompositionPercentage PumpChannel2_Position1_UserName PumpChannel3_IsUsed 
PumpChannel3_CompositionPercentage PumpChannel3_Position1_UserName PumpChannel4_IsUsed 
PumpChannel4_CompositionPercentage PumpChannel4_Position1_UserName 
```

**RCALS1Status[1]**

```
ObjClass Title ConnectionState_State ConnectionState_Description NotReadyState_State NotReadyState_Description 
ErrorState_State ErrorState_Description RunState Runtime Posttime MethodRuntime MethodPosttime 
IsAcquisitionJobExecuting EMFState_State EMFState_Description NotifyOnAccessRightsChanged FirmwareVersion 
Sample_Location Sample_Volume Injection_Mode Injection_State InjectorProgram_State InjectorProgram_Command 
OverlapState IsTrayIlluminationOn ValvePosition Tray_Type Tray2_Type Tray3_Type  
```

**RCTHM1Status[1]**

```
ObjClass Title ConnectionState_State ConnectionState_Description NotReadyState_State NotReadyState_Description 
ErrorState_State ErrorState_Description RunState Runtime Posttime MethodRuntime MethodPosttime 
IsAcquisitionJobExecuting EMFState_State EMFState_Description NotifyOnAccessRightsChanged FirmwareVersion 
IsThermostatOn TemperatureControl_Actual TemperatureControl_Mode TemperatureControl_Setpoint 
TemperatureControl2_Actual TemperatureControl2_Mode TemperatureControl2_Setpoint  
```

**RCDAD1Status[1]**

```
ObjClass Title ConnectionState_State ConnectionState_Description NotReadyState_State NotReadyState_Description 
ErrorState_State ErrorState_Description RunState Runtime Posttime MethodRuntime MethodPosttime 
IsAcquisitionJobExecuting EMFState_State EMFState_Description NotifyOnAccessRightsChanged FirmwareVersion UVLampState 
IsBalancing Spectra_IsAcquisitionOngoing Spectra_From Spectra_To Spectra_Step LampTag_ProductNumber 
LampTag_SerialNumber LampTag_ProductionDate LampTag_MinimumLifeTime LampTag_NumberOfIgnitions LampTag_BurnTime 
LampTag_LastPassedTestDate LampTag_LastPassedTestIntensity CellTag_CellRevision CellTag_CellName 
CellTag_ProductNumber CellTag_SerialNumber CellTag_ProductionDate CellTag_PathLength CellTag_CellVolume 
CellTag_MaximumPressure CellTag_LastPassedTestDate Signal_IsUsed Signal_Wavelength Signal_ReferenceWavelength 
Signal_Bandwidth Signal_ReferenceBandwidth Signal_Current Signal2_IsUsed Signal2_Wavelength 
Signal2_ReferenceWavelength Signal2_Bandwidth Signal2_ReferenceBandwidth Signal2_Current Signal3_IsUsed 
Signal3_Wavelength Signal3_ReferenceWavelength Signal3_Bandwidth Signal3_ReferenceBandwidth Signal3_Current 
Signal4_IsUsed Signal4_Wavelength Signal4_ReferenceWavelength Signal4_Bandwidth Signal4_ReferenceBandwidth 
Signal4_Current Signal5_IsUsed Signal5_Wavelength Signal5_ReferenceWavelength Signal5_Bandwidth 
Signal5_ReferenceBandwidth Signal5_Current Signal6_IsUsed Signal6_Wavelength Signal6_ReferenceWavelength 
Signal6_Bandwidth Signal6_ReferenceBandwidth Signal6_Current Signal7_IsUsed Signal7_Wavelength 
Signal7_ReferenceWavelength Signal7_Bandwidth Signal7_ReferenceBandwidth Signal7_Current Signal8_IsUsed 
Signal8_Wavelength Signal8_ReferenceWavelength Signal8_Bandwidth Signal8_ReferenceBandwidth Signal8_Current 
```

**RCFLD1Status[1]**

```
ObjClass Title ConnectionState_State ConnectionState_Description NotReadyState_State NotReadyState_Description 
ErrorState_State ErrorState_Description RunState Runtime Posttime MethodRuntime MethodPosttime 
IsAcquisitionJobExecuting EMFState_State EMFState_Description NotifyOnAccessRightsChanged FirmwareVersion 
MultiWavelength_Mode MultiWavelength_State SpectraAcquisitionMode IsBalancing Calibration_State Calibration_Step 
Lamp_State Lamp_IsEconomyModeOn Lamp_IsEnergyReferenceModeOn PMT_Gain Signal_IsUsed Signal_Emission_Wavelength 
Signal_Emission_IsZeroOrder Signal_Excitation_Wavelength Signal_Excitation_IsZeroOrder Signal_Current Signal2_IsUsed 
Signal2_Emission_Wavelength Signal2_Emission_IsZeroOrder Signal2_Excitation_Wavelength Signal2_Excitation_IsZeroOrder 
Signal2_Current Signal3_IsUsed Signal3_Emission_Wavelength Signal3_Emission_IsZeroOrder Signal3_Excitation_Wavelength 
Signal3_Excitation_IsZeroOrder Signal3_Current Signal4_IsUsed Signal4_Emission_Wavelength 
Signal4_Emission_IsZeroOrder Signal4_Excitation_Wavelength Signal4_Excitation_IsZeroOrder Signal4_Current 
```

## Fields: loaded method

**RCPMP1Method[1]**

```
ObjClass Title StopTime_Mode StopTime_Time PostTime_Mode PostTime_Time LowPressureLimit HighPressureLimit Flow
MaximumFlowRamp PrimaryPumpChannel Compressibility_Mode Compressibility_Value Stroke_AutomaticCalculation Stroke_Value
PumpChannel_IsUsed PumpChannel_CompositionPercentage PumpChannel_SolventSelectionValvePosition
PumpChannel_Position1_UserName PumpChannel2_IsUsed PumpChannel2_CompositionPercentage
PumpChannel2_SolventSelectionValvePosition PumpChannel2_Position1_UserName PumpChannel3_IsUsed
PumpChannel3_CompositionPercentage PumpChannel3_SolventSelectionValvePosition PumpChannel3_Position1_UserName
PumpChannel4_IsUsed PumpChannel4_CompositionPercentage PumpChannel4_SolventSelectionValvePosition
PumpChannel4_Position1_UserName TimeTable
```

**RCTHM1Method[1]**

```
ObjClass Title StopTime_Mode StopTime_Time PostTime_Mode PostTime_Time TemperatureCorrection_Slope
TemperatureCorrection_Offset TemperatureControl_Mode TemperatureControl_Temperature
TemperatureControl_NotReadyLimit_Active TemperatureControl_NotReadyLimit_MaxDeviation TemperatureControl2_Mode
TemperatureControl2_Temperature TemperatureControl2_NotReadyLimit_Active
TemperatureControl2_NotReadyLimit_MaxDeviation TimeTable
```

**RCALS1Method[1]**

```
ObjClass Title StopTime_Mode StopTime_Time PostTime_Mode PostTime_Time Auxiliary_DrawSpeed Auxiliary_EjectSpeed
Auxiliary_DrawPositionOffset Injection_Mode Injection_Volume NeedleWash_Location
HighThroughput_OverlappedInjection_Enabled HighThroughput_OverlappedInjection_StartMode
HighThroughput_OverlappedInjection_WaitTime TimeTable
```

**RCDAD1Method[1]**

```
ObjClass Title StopTime_Mode StopTime_Time PostTime_Mode PostTime_Time AnalogOutput_Attenuation AnalogOutput_Zero
Peakwidth UVLampRequired Signal_IsUsed Signal_Wavelength Signal_Bandwidth Signal_UseReference
Signal_ReferenceWavelength Signal_ReferenceBandwidth Signal2_IsUsed Signal2_Wavelength Signal2_Bandwidth
Signal2_UseReference Signal2_ReferenceWavelength Signal2_ReferenceBandwidth Signal3_IsUsed Signal3_Wavelength
Signal3_Bandwidth Signal3_UseReference Signal3_ReferenceWavelength Signal3_ReferenceBandwidth Signal4_IsUsed
Signal4_Wavelength Signal4_Bandwidth Signal4_UseReference Signal4_ReferenceWavelength Signal4_ReferenceBandwidth
Signal5_IsUsed Signal5_Wavelength Signal5_Bandwidth Signal5_UseReference Signal5_ReferenceWavelength
Signal5_ReferenceBandwidth Signal6_IsUsed Signal6_Wavelength Signal6_Bandwidth Signal6_UseReference
Signal6_ReferenceWavelength Signal6_ReferenceBandwidth Signal7_IsUsed Signal7_Wavelength Signal7_Bandwidth
Signal7_UseReference Signal7_ReferenceWavelength Signal7_ReferenceBandwidth Signal8_IsUsed Signal8_Wavelength
Signal8_Bandwidth Signal8_UseReference Signal8_ReferenceWavelength Signal8_ReferenceBandwidth Prepare_Headroom
Prepare_DoPostRunBalance Prepare_DoPrepRunBalance SpectraAcquisition_Mode SpectraAcquisition_From
SpectraAcquisition_To SpectraAcquisition_Step SpectraAcquisition_Threshold TimeTable
```

**RCFLD1Method[1]**

```
ObjClass Title StopTime_Mode StopTime_Time PostTime_Mode PostTime_Time AcquisitionMode MultiWavelengthMode
AnalogOutput_Attenuation AnalogOutput_Zero AnalogOutput2_Attenuation AnalogOutput2_Zero Peakwidth Polarity
PhosphorescenceMode_Delay PhosphorescenceMode_Gate Lamp_IsOnlyOnDuringAnalysis Lamp_IsRequired Lamp_IsEconomyModeOn
Lamp_IsEnergyReferenceModeOn Scan_Excitation_From Scan_Excitation_To Scan_Excitation_Step Scan_Emission_From
Scan_Emission_To Scan_Emission_Step PMTGain BaselineMode IsFitSpectraRangeOn Signal_Excitation_WavelengthMode
Signal_Excitation_Wavelength Signal_Emission_WavelengthMode Signal_Emission_Wavelength Signal2_Excitation_IsUsed
Signal2_Excitation_WavelengthMode Signal2_Excitation_Wavelength Signal2_Emission_IsUsed
Signal2_Emission_WavelengthMode Signal2_Emission_Wavelength Signal3_Excitation_IsUsed
Signal3_Excitation_WavelengthMode Signal3_Excitation_Wavelength Signal3_Emission_IsUsed
Signal3_Emission_WavelengthMode Signal3_Emission_Wavelength Signal4_Excitation_IsUsed
Signal4_Excitation_WavelengthMode Signal4_Excitation_Wavelength Signal4_Emission_IsUsed
Signal4_Emission_WavelengthMode Signal4_Emission_Wavelength Spectra_Emission_Mode Spectra_Emission_From
Spectra_Emission_To Spectra_Emission_Step Spectra_Emission_Threshold Spectra_Excitation_Mode Spectra_Excitation_From
Spectra_Excitation_To Spectra_Excitation_Step Spectra_Excitation_Threshold TimeTable
```
