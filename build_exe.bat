@echo off
title Build EXE - Leitor de PDF
cd /d "%~dp0"

echo.
echo  +==========================================+
echo  :    BUILD EXE - LEITOR DE PDF            :
echo  +==========================================+
echo.
echo  Gerando executavel com Tesseract e Poppler inclusos...
echo.

:: Instala PyInstaller se necessario
pip install pyinstaller --quiet
if errorlevel 1 goto :erro_pip

:: Verifica vendor/poppler
if exist "vendor\poppler\Library\bin\pdfinfo.exe" goto :poppler_ok
if exist "vendor\poppler\bin\pdfinfo.exe" goto :poppler_ok
echo  AVISO: Poppler nao encontrado em vendor\poppler\
echo  Execute instalar.bat primeiro para baixar o Poppler.
echo.
:poppler_ok

:: Verifica vendor/tesseract
if exist "vendor\tesseract\tesseract.exe" goto :tess_ok
echo  AVISO: vendor\tesseract\tesseract.exe nao encontrado.
echo  O Tesseract nao sera incluido no EXE.
echo  O programa usara o Tesseract instalado no sistema (se houver).
echo.
:tess_ok

:: Gera config.json padrao se nao existir
if not exist "config.json" python -c "import json; open('config.json','w').write('{}')"

:: Executa o build
echo  Iniciando PyInstaller...
echo.

pyinstaller --onedir --windowed --name "LeitorPDF" --icon "logo.ico" --add-data "logo.ico;." --add-data "vendor;vendor" --add-data "config.json;." --hidden-import "customtkinter" --hidden-import "PIL._tkinter_finder" --hidden-import "tkcalendar" --hidden-import "babel.numbers" --hidden-import "pymupdf" --hidden-import "fitz" --collect-all "customtkinter" --noconfirm main.py

if errorlevel 1 goto :erro_build

echo.
echo  +==========================================+
echo  :         BUILD CONCLUIDO!                :
echo  :  EXE: dist\LeitorPDF\LeitorPDF.exe      :
echo  +==========================================+
echo.
pause
exit /b 0

:erro_pip
echo.
echo  ERRO: Nao foi possivel instalar o PyInstaller.
echo  Verifique a conexao com a internet.
pause
exit /b 1

:erro_build
echo.
echo  ERRO durante o build. Verifique as mensagens acima.
pause
exit /b 1
