@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Compilar LeitorPDF - Executavel Unico (.NET 8)

echo ==================================================
echo   Compilando LeitorPDF - Single File (win-x64)
echo ==================================================
echo.

set "DOTNET_EXE=dotnet"
if exist "%ProgramFiles%\dotnet\dotnet.exe" (
    set "DOTNET_EXE=%ProgramFiles%\dotnet\dotnet.exe"
) else (
    where dotnet >nul 2>&1
    if errorlevel 1 goto :SEM_SDK
)

"%DOTNET_EXE%" --list-sdks 2>nul | findstr /B "8." >nul 2>&1
if errorlevel 1 goto :SEM_SDK
goto :INICIAR_BUILD

:SEM_SDK
echo [ERRO] O .NET 8 SDK nao esta instalado neste computador.
echo.
where winget >nul 2>&1
if errorlevel 1 (
    echo Baixe e instale o ".NET 8.0 SDK (x64)" em:
    echo   https://dotnet.microsoft.com/pt-br/download/dotnet/8.0
    pause
    exit /b 1
)

set /p instalar="Deseja instalar o .NET 8 SDK automaticamente agora via winget? (S/N): "
if /i not "%instalar%"=="S" (
    pause
    exit /b 1
)

winget install --id Microsoft.DotNet.SDK.8 -e --accept-source-agreements --accept-package-agreements
if errorlevel 1 (
    echo [ERRO] Falha ao instalar via winget. Baixe em: https://dotnet.microsoft.com/pt-br/download/dotnet/8.0
    pause
    exit /b 1
)

if exist "%ProgramFiles%\dotnet\dotnet.exe" set "DOTNET_EXE=%ProgramFiles%\dotnet\dotnet.exe"
"%DOTNET_EXE%" --list-sdks 2>nul | findstr /B "8." >nul 2>&1
if errorlevel 1 (
    echo [AVISO] SDK instalado. Feche esta janela e execute o compilar.bat novamente.
    pause
    exit /b 0
)

:INICIAR_BUILD
set "OUT_DIR=%~dp0dist\LeitorPDF-CS"
set "ZIP_FILE=%~dp0dist\LeitorPDF-Empresa.zip"

echo [1/4] Limpando pacote anterior...
if exist "%OUT_DIR%" rmdir /s /q "%OUT_DIR%"
if exist "%ZIP_FILE%" del /f /q "%ZIP_FILE%"

echo [2/4] Restaurando pacotes NuGet...
"%DOTNET_EXE%" restore "LeitorPDF.csproj"
if errorlevel 1 (
    echo [ERRO] Falha ao restaurar pacotes NuGet.
    pause
    exit /b 1
)

echo.
echo [3/4] Compilando executavel unico (SingleFile + SelfContained + ReadyToRun)...
"%DOTNET_EXE%" publish "LeitorPDF.csproj" -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:PublishReadyToRun=true -p:DebugType=None -p:DebugSymbols=false -o "%OUT_DIR%"
if errorlevel 1 (
    echo [ERRO] Falha na compilacao. Verifique as mensagens acima.
    pause
    exit /b 1
)

echo.
echo [4/4] Copiando pasta tessdata (opcional) e gerando pacote ZIP...
if not exist "%OUT_DIR%\tessdata" (
    if exist "..\vendor\tesseract\tessdata" (
        xcopy "..\vendor\tesseract\tessdata" "%OUT_DIR%\tessdata\" /E /I /Y >nul
        echo [OK] tessdata copiada de ..\vendor\tesseract\tessdata
    ) else if exist "C:\Program Files\Tesseract-OCR\tessdata" (
        xcopy "C:\Program Files\Tesseract-OCR\tessdata" "%OUT_DIR%\tessdata\" /E /I /Y >nul
        echo [OK] tessdata copiada de C:\Program Files\Tesseract-OCR\tessdata
    ) else (
        echo [INFO] tessdata nao encontrada. O LeitorPDF.exe usara o Windows OCR nativo automaticamente.
    )
)

(
    echo LeitorPDF - Executavel Unico ^(Windows 10/11 x64^)
    echo ==================================================
    echo 1. Voce pode rodar apenas o arquivo LeitorPDF.exe ^(com Windows OCR nativo^).
    echo 2. Se quiser tambem o motor Tesseract em memoria, mantenha a pasta tessdata ao lado do .exe.
    echo 3. Nao precisa instalar .NET, Python ou Poppler.
) > "%OUT_DIR%\LEIAME.txt"

powershell -NoProfile -Command "Compress-Archive -Path '%OUT_DIR%\*' -DestinationPath '%ZIP_FILE%' -Force" >nul 2>&1
if errorlevel 1 (
    echo [AVISO] Executavel gerado, mas nao foi possivel criar o arquivo .zip automaticamente.
) else (
    echo [OK] Pacote ZIP criado: %ZIP_FILE%
)

echo.
echo ==================================================
echo   COMPILACAO CONCLUIDA COM SUCESSO!
echo ==================================================
echo.
echo Executavel unico gerado em:
echo   %OUT_DIR%\LeitorPDF.exe
echo.
if exist "%ZIP_FILE%" (
    echo Pacote ZIP ^(executavel + tessdata^):
    echo   %ZIP_FILE%
    echo.
)

set /p abrir="Deseja abrir a pasta dist agora? (S/N): "
if /i "%abrir%"=="S" explorer "%~dp0dist"

pause
