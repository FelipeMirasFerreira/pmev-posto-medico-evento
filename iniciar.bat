@echo off
REM =====================================================================
REM PMEV - inicializacao no Windows (duplo clique)
REM 1. localiza o Python  2. cria ambiente virtual  3. instala Flask
REM 4. cria banco de demonstracao (se nao existir)  5. abre a interface web
REM =====================================================================
setlocal
cd /d "%~dp0"

REM --- localizar Python (launcher "py" ou "python" no PATH) ---
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado. Instale em https://www.python.org/downloads/
    echo e marque a opcao "Add python.exe to PATH" na instalacao.
    pause
    exit /b 1
)

REM --- ambiente virtual isolado do projeto ---
if not exist ".venv\Scripts\python.exe" (
    echo Criando ambiente virtual...
    %PY% -m venv .venv || goto erro
)
set "VPY=.venv\Scripts\python.exe"

echo Instalando dependencias...
"%VPY%" -m pip install -q -r requirements.txt || goto erro

REM --- banco de demonstracao ---
if not exist "data\posto_medico.db" (
    echo Criando banco de demonstracao...
    "%VPY%" seed.py || goto erro
)

REM --- testes rapidos ---
"%VPY%" -m unittest -q || goto erro

echo.
echo Interface web: http://127.0.0.1:5000   (feche esta janela para encerrar)
echo Para a demonstracao no terminal, rode: .venv\Scripts\python.exe cli.py
REM abre o navegador 3 s depois, quando o servidor ja esta no ar
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:5000"
"%VPY%" web.py
goto fim

:erro
echo.
echo Falha na inicializacao. Veja a mensagem acima.
pause
exit /b 1

:fim
endlocal
