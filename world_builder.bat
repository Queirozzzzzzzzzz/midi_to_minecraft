@echo off
setlocal

pushd "%~dp0" || goto missing_folder

set "VENV=venv"
set "VENV_PY=%VENV%\Scripts\python.exe"
set "VENV_PYW=%VENV%\Scripts\pythonw.exe"
set "DEPS_STAMP=%VENV%\requirements.installed.txt"

if not exist "%VENV_PY%" goto create_venv
goto check_deps

:create_venv
echo Criando ambiente virtual...
call :find_python || goto fail
%PYTHON% -m venv "%VENV%" || goto fail

:check_deps
fc /b requirements.txt "%DEPS_STAMP%" >nul 2>&1
if errorlevel 1 goto install_deps
goto launch

:install_deps
echo Instalando dependencias...
"%VENV_PY%" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
copy /y requirements.txt "%DEPS_STAMP%" >nul

:launch
if /i "%~1"=="debug" goto debug
start "" "%VENV_PYW%" -m world_builder.gui
goto end

:debug
"%VENV_PY%" -m world_builder.gui
if errorlevel 1 pause
goto end

:find_python
set "PYTHON="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PYTHON=py -3"
if defined PYTHON exit /b 0
python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>&1 && set "PYTHON=python"
if defined PYTHON exit /b 0
echo Python 3.10 ou mais novo nao encontrado. Instale em https://www.python.org/downloads/
exit /b 1

:missing_folder
echo Pasta do projeto nao encontrada.
pause
exit /b 1

:fail
echo.
echo Falha ao preparar o ambiente. Veja as mensagens acima.
pause
popd
exit /b 1

:end
popd
endlocal