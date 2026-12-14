@echo off
setlocal
title APF 2K8 - Install Soldier Field in Metro Stadium (@@TAGU@@)
set "PY=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-2K8-Mod-Studio\runtime\python.exe"
if not exist "%PY%" set "PY=py"
set "GAME=C:\Users\aszem\Desktop\X360 Emulator and Games\APF-book-build 2"
set "OUT=C:\Users\aszem\Desktop\X360 Emulator and Games\APF Stadiums\Stadium Test Build"
echo This first undoes all earlier installs in "Stadium Test Build" (no re-copy needed),
echo puts Cleveland @@CLEU@@ back in Landmark Coliseum, installs Soldier Field
echo (@@TAGU@@: @@DESC@@)
echo in Metro Stadium, then gives Metro the 1993 Chicago surroundings for EVERY home team:
echo  - Chicago surroundings (skyline, lake, Grant Park, lots; ground right up to the stadium) built
echo    into the shared suburb set (no stadium or team uses it once the surroundings patch is in)
echo  - new archive names exterior_generic05_* = that suburb set; exterior_generic01/02/04_*
echo    (Memorial, Landmark, The Dome) = the shared city set (Cleveland's skyline, as today)
echo  - stadium table: Metro Stadium's city set to Chicago and its sideline props to set 6
echo  - the rolled tarps taken off EVERY field: all 20 sideline prop sets (warm + cold, sets 00-09)
echo    from the notarps folder next to this file
echo  - default.xex in the test build: surroundings patch (every stadium uses its own surroundings set,
echo    whoever is at home). Your source game folder is never changed.
echo Takes several minutes.
echo.
echo ===== stock default.xex back first (the reset step needs it) =====
"%PY%" "%~dp0apf_xex_apply.py" --game "%GAME%" --out "%OUT%" --restore --report "%~dp0soldier_xex_restore_@@TAG@@.report.json"
if errorlevel 1 goto fail
echo ===== reset + Cleveland @@CLEU@@ day scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_@@CLE@@_day.json" --out "%OUT%" --update --reset
if errorlevel 1 goto fail
echo ===== Cleveland @@CLEU@@ afternoon scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_@@CLE@@_afternoon.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Cleveland @@CLEU@@ night scene =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_@@CLE@@_night.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Cleveland surroundings (3 versions) =====
for %%P in (0166 0322 0448) do (
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_surroundings_ext4_%%P.json" --out "%OUT%" --update
if errorlevel 1 goto fail
)
set "T=@@TAG@@"
echo ===== Soldier Field %T% day scene (Metro 248) =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0soldier_%T%_day.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Soldier Field %T% afternoon scene (Metro 1104) =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0soldier_%T%_afternoon.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Soldier Field %T% night scene (Metro 543) =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0soldier_%T%_night.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== Chicago surroundings (3 versions, in the suburb set) =====
for %%P in (0776 1335 1502) do (
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0chicago_surroundings_%T%_%%P.json" --out "%OUT%" --update
if errorlevel 1 goto fail
)
echo ===== sideline props: tarp rolls removed from all 20 sets (every field) =====
for %%P in (warm cold) do (
for %%N in (00 01 02 03 04 05 06 07 08 09) do (
echo   sideline_%%P_%%N
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0notarps\sideline_notarps_%%P_%%N.json" --out "%OUT%" --update
if errorlevel 1 goto fail
)
)
echo ===== Metro surroundings: new names for the Chicago set =====
"%PY%" "%~dp0apf_add_alias.py" --game "%GAME%" --out "%OUT%" --report "%~dp0soldier_alias_@@TAG@@.report.json" --alias exterior_generic05_dry.iff=exterior_suburb_dry.iff --alias exterior_generic05_snow.iff=exterior_suburb_snow.iff --alias exterior_generic05_night.iff=exterior_suburb_night.iff --alias exterior_generic01_dry.iff=exterior_city_dry.iff --alias exterior_generic01_snow.iff=exterior_city_snow.iff --alias exterior_generic01_night.iff=exterior_city_night.iff --alias exterior_generic02_dry.iff=exterior_city_dry.iff --alias exterior_generic02_snow.iff=exterior_city_snow.iff --alias exterior_generic02_night.iff=exterior_city_night.iff --alias exterior_generic04_dry.iff=exterior_city_dry.iff --alias exterior_generic04_snow.iff=exterior_city_snow.iff --alias exterior_generic04_night.iff=exterior_city_night.iff
if errorlevel 1 goto noalias
echo ===== stadium table: Metro in Chicago, sideline set 6 (+ WM80 snow test) =====
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0soldier_roster_%T%.json" --out "%OUT%" --update
if errorlevel 1 goto fail
echo ===== default.xex: surroundings patch (test build only) =====
"%PY%" "%~dp0apf_xex_apply.py" --game "%GAME%" --out "%OUT%" --xex "%~dp0default_soldier_surroundings.xex" --report "%~dp0soldier_xex_@@TAG@@.report.json"
if errorlevel 1 goto fail
echo.
echo @@TAGU@@ installed. Launch Stadium Test Build in Xenia: Metro Stadium should show the 1993 Chicago
echo surroundings whoever is the home team; Landmark keeps Cleveland's. If the build does not start, run
echo "Restore stock default.xex.bat" and tell Claude.
goto end
:noalias
echo.
echo The new archive names could not be added (see soldier_alias_@@TAG@@.report.json) - nothing was written
echo for that step. Installing the WM80 stadium table instead so Metro keeps the shared city surroundings.
"%PY%" "%~dp0apf_stadium_build.py" --game "%GAME%" --recipe "%~dp0cleveland_roster_wm80.json" --out "%OUT%" --update
echo Tell Claude what the alias step printed. (default.xex stays stock in this case, so teams whose
echo city type is suburb would see the Chicago surroundings until this is sorted out.)
goto end
:fail
echo.
echo A step failed - tell Claude, it can read the build report.
:end
pause
