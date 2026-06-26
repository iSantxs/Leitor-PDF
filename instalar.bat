@echo off
title Instalador - Leitor de PDF
cd /d "%~dp0"

echo.
echo  +==========================================+
echo  :      INSTALADOR - LEITOR DE PDF         :
echo  +==========================================+
echo.

:: ---------------------------------------------------------------
:: 1. Verificar Python
:: ---------------------------------------------------------------
echo [1/4] Verificando Python...
python --version >nul 2>&1
if errorlevel 1 goto :sem_python
python --version
echo  Python: OK
echo.
goto :passo2

:sem_python
echo.
echo  ERRO: Python nao foi encontrado!
echo  Baixe e instale em: https://www.python.org/downloads/
echo  IMPORTANTE: Marque "Add Python to PATH" durante a instalacao!
echo.
pause
exit /b 1

:: ---------------------------------------------------------------
:: 2. Instalar dependencias Python
:: ---------------------------------------------------------------
:passo2
echo [2/4] Instalando dependencias Python...
echo  (Pode demorar alguns minutos na primeira vez)
echo.
pip install -r requirements.txt
if errorlevel 1 goto :erro_deps
echo  Dependencias: OK
echo.

:: ---------------------------------------------------------------
:: 3. Verificar / baixar Poppler
:: ---------------------------------------------------------------
echo [3/4] Verificando Poppler...
if exist "vendor\poppler\Library\bin\pdfinfo.exe" goto :poppler_ok
if exist "vendor\poppler\bin\pdfinfo.exe" goto :poppler_ok

echo  Baixando Poppler portable (aguarde)...
python _instalar_helper.py poppler
if errorlevel 1 goto :poppler_aviso
goto :poppler_ok

:poppler_aviso
echo.
echo  AVISO: Poppler nao foi instalado automaticamente.
echo  Baixe em: https://github.com/oschwartz10612/poppler-windows/releases
echo  Extraia o conteudo na pasta: vendor\poppler\
echo.

:poppler_ok
echo.

:: ---------------------------------------------------------------
:: 4. Verificar / baixar Tesseract
:: ---------------------------------------------------------------
echo [4/4] Verificando Tesseract OCR...
if exist "vendor\tesseract\tesseract.exe" goto :tess_instalado
if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" goto :tess_sistema
if exist "C:\Program Files (x86)\Tesseract-OCR\tesseract.exe" goto :tess_sistema

echo.
echo  Tesseract NAO encontrado. Baixando instalador...
python _instalar_helper.py tesseract
if not exist "vendor\tesseract_setup.exe" goto :tess_aviso

echo.
echo  *** IMPORTANTE ***
echo  Na proxima tela, em "Additional Language Data",
echo  marque a opcao "Portuguese" para reconhecer portugues!
echo.
pause
start /wait "" "vendor\tesseract_setup.exe"
if exist "vendor\tesseract_setup.exe" del /f /q "vendor\tesseract_setup.exe"
echo  Tesseract instalado.
goto :tess_ok

:tess_instalado
echo  Tesseract: ja instalado em vendor\tesseract\
goto :tess_ok

:tess_sistema
echo  Tesseract: encontrado na instalacao do sistema.
goto :tess_ok

:tess_aviso
echo.
echo  AVISO: Nao foi possivel baixar o Tesseract automaticamente.
echo  Baixe em: https://github.com/UB-Mannheim/tesseract/wiki
echo  Na instalacao, marque "Portuguese" em Additional Language Data.
echo.

:tess_ok
echo.
echo  +==========================================+
echo  :         INSTALACAO CONCLUIDA!           :
echo  :  Execute "iniciar.bat" para abrir.      :
echo  +==========================================+
echo.
pause
exit /b 0

:erro_deps
echo.
echo  ERRO ao instalar dependencias. Verifique a conexao com a internet.
pause
exit /b 1
