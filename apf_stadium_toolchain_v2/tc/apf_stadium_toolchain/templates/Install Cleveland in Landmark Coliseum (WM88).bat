@echo off
setlocal
title APF 2K8 - Install Cleveland in Landmark Coliseum (WM88)
set "PY=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-2K8-Mod-Studio\runtime\python.exe"
if not exist "%PY%" set "PY=py"
set "GAME=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-book-build 2"
set "OUT=C:\Users\aszem\Desktop\X360 Emulator and Games\APF Stadiums\Stadium Test Build"
echo This first undoes all earlier installs in "Stadium Test Build" (no re-copy needed),
echo then installs Cleveland (WM88: half concrete wall / half rail on the upper-deck front, end aisle on the field-level extension, solid blue front walls on the lower deck and bleachers, thinner concrete beam and parapet, box level with black seat row, continuous sign band + night floodlight lighting + big glows on the full 10x4 grid + baked day/afternoon shadows + snow build-up test: Landmark uses the Amity Stadium setting) inside Landmark Coliseum plus the 1993 surroundings (now reaching right up to the stadium wall).
echo.
set "T=wm88"
:run
echo ===== %T% day scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_%T%_day.json" --out "%OUT%" --update --reset
if errorlevel 1 goto fail
echo ===== %T% afternoon scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_%T%_afternoon.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== %T% night scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_%T%_night.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Cleveland surroundings (3 versions) =====
for %%P in (0166 0322 0448) do (
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_surroundings_ext4_%%P.json" --out "%OUT%" --update
if errorlevel 1 goto fail
)
echo ===== stadium table (snow build-up test) =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_roster_wm80.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo.
echo WM88 installed. Launch Stadium Test Build in Xenia.
goto end
:fail
echo.
echo A step failed - tell Claude, it can read the build report.
:end
pause
