@echo off
title Export the sideline prop sets (read-only)
set "PY=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-2K8-Mod-Studio\runtime\python.exe"
if not exist "%PY%" set "PY=py"
set "GAME=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-book-build 2"
echo Reads your game (no changes) and exports the 22 sideline prop sets (benches, carts, tarp rolls ...)
echo into the kit's scan folder, so Claude can find the tarp rolls and take them off Soldier Field.
echo.
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_00" --name-id 0x1743d0ef
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_01" --name-id 0x2a23f95f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_02" --name-id 0x6d83838f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_03" --name-id 0x50e3aa3f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_04" --name-id 0xe2c3762f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_05" --name-id 0xdfa35f9f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_06" --name-id 0x9803254f
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_07" --name-id 0xa5630cff
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_08" --name-id 0x27339b2e
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_09" --name-id 0x1a53b29e
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_warm_10" --name-id 0xdc1f034a
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_00" --name-id 0x6ce8d5dd
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_01" --name-id 0x5188fc6d
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_02" --name-id 0x162886bd
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_03" --name-id 0x2b48af0d
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_04" --name-id 0x9968731d
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_05" --name-id 0xa4085aad
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_06" --name-id 0xe3a8207d
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_07" --name-id 0xdec809cd
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_08" --name-id 0x5c989e1c
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_09" --name-id 0x61f8b7ac
"%PY%" "%~dp0apf_dump_package.py" --game "%GAME%" --out "%~dp0scan\sideline_cold_10" --name-id 0xa7b40678
echo.
echo Done - tell Claude.
pause
