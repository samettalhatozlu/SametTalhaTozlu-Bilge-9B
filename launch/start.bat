@echo off
REM Windows launcher. Needs Python 3.11+ and Ollama; no extra Python packages.
setlocal
chcp 65001 >nul
set "ROOT=%~dp0.."
if "%ASSISTANT_OLLAMA_MODEL%"=="" (set "MODEL=samettalhatozlu-bilge-9b") else (set "MODEL=%ASSISTANT_OLLAMA_MODEL%")
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (echo Python bulunamadi. https://www.python.org adresinden kurun. & pause & exit /b 1)
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul || (echo Python 3.11 veya ustu gerekli. https://www.python.org & pause & exit /b 1)
where ollama >nul 2>nul || (echo Ollama bulunamadi. https://ollama.com adresinden kurun. & pause & exit /b 1)
ollama list >nul 2>nul || (echo Ollama calismiyor. Ollama uygulamasini acip yeniden deneyin. & pause & exit /b 1)
ollama show "%MODEL%" >nul 2>nul
if errorlevel 1 call :install || (pause & exit /b 1)
if not exist "%ROOT%\sandbox_workspace" mkdir "%ROOT%\sandbox_workspace"
set "PYTHONPATH=%ROOT%\src"
set "PYTHONUTF8=1"
cd /d "%ROOT%"
%PY% -m assistant.web --backend ollama --ollama-model "%MODEL%" --workspace "%ROOT%\sandbox_workspace" --open %*
pause
exit /b 0

:install
if not exist "%ROOT%\model\Modelfile" (echo Model bulunamadi. GGUF dosyasini ve Modelfile'i "%ROOT%\model" klasorune koyun. & exit /b 1)
echo Model Ollama'ya ekleniyor, bu bir kez yapilir...
pushd "%ROOT%\model"
ollama create "%MODEL%" -f Modelfile
set "RESULT=%errorlevel%"
popd
exit /b %RESULT%
