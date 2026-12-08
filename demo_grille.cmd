@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
where uv >nul 2>nul || (echo uv est introuvable : installez-le d'abord ^(voir docs\MISE_EN_ROUTE.md^). & pause & exit /b 1)
title TCF SO - DEMONSTRATION : 30 tests par mode
rem Remplit la demonstration jusqu'a 30 tests publies en rapide et en moyen (grille, SPEC 8.1 bis).
rem Demonstration seulement : variables valables pour cette seule fenetre, comme demo.cmd.
set "DATABASE_URL=sqlite:///data/demo.sqlite3"
set "MEDIA_ROOT=data/demo-media"
set "TTS_PROVIDER=fake"
set "LLM_PROVIDER=fake"
echo Site de demonstration (data\demo.sqlite3) : 30 tests factices en rapide et en moyen.
echo Comptez environ deux minutes.
if not exist "data\demo.sqlite3" uv run python manage.py reset_demo || goto :erreur
uv run python manage.py migrate || goto :erreur
uv run python manage.py make_dev_test --mode rapide --total 30 || goto :erreur
uv run python manage.py make_dev_test --mode moyen --total 30 || goto :erreur
echo.
echo Termine. Double-cliquez sur demo.cmd (repondez N) et ouvrez http://localhost:8001/modes/rapide/
goto :fin

:erreur
echo.
echo Une erreur est survenue : lisez le message ci-dessus.

:fin
pause
