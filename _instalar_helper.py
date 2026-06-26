"""
Script auxiliar de instalacao chamado pelo instalar.bat.
Usa urllib (biblioteca padrao Python) para baixar e extrair arquivos,
sem depender de PowerShell ou outras ferramentas externas.
"""

import sys
import os
import urllib.request
import zipfile
import shutil
from pathlib import Path

BASE = Path(__file__).parent
VENDOR = BASE / "vendor"

URLS = {
    "poppler": "https://github.com/oschwartz10612/poppler-windows/releases/download/v24.07.0-0/Release-24.07.0-0.zip",
    "tesseract": "https://github.com/UB-Mannheim/tesseract/releases/download/v5.4.0.20240606/tesseract-ocr-w64-setup-5.4.0.20240606.exe",
}


def progresso(bloco_num, tamanho_bloco, tamanho_total):
    """Mostra progresso simples no terminal."""
    if tamanho_total > 0:
        baixado = bloco_num * tamanho_bloco
        pct = min(100, int(baixado * 100 / tamanho_total))
        mb = baixado / 1024 / 1024
        print(f"\r  Baixando... {pct}% ({mb:.1f} MB)", end="", flush=True)


def baixar(url: str, destino: Path) -> bool:
    """Baixa um arquivo com barra de progresso. Retorna True se OK."""
    try:
        print(f"  URL: {url}")
        urllib.request.urlretrieve(url, destino, reporthook=progresso)
        print()  # nova linha apos progresso
        print(f"  Salvo em: {destino}")
        return True
    except Exception as e:
        print(f"\n  ERRO ao baixar: {e}")
        return False


def instalar_poppler():
    """Baixa e extrai o Poppler portable para vendor/poppler."""
    VENDOR.mkdir(exist_ok=True)
    zip_path = VENDOR / "poppler.zip"
    tmp_path = VENDOR / "poppler_tmp"
    destino = VENDOR / "poppler"

    if destino.exists():
        print("  Poppler: ja instalado.")
        return True

    print("  Baixando Poppler...")
    if not baixar(URLS["poppler"], zip_path):
        return False

    print("  Extraindo...")
    if tmp_path.exists():
        shutil.rmtree(tmp_path, ignore_errors=True)

    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(tmp_path)

    # O zip contem uma subpasta (ex: poppler-24.07.0/)
    subpastas = list(tmp_path.iterdir())
    if subpastas:
        shutil.move(str(subpastas[0]), str(destino))
    else:
        shutil.move(str(tmp_path), str(destino))

    # Limpeza
    if zip_path.exists():
        zip_path.unlink()
    if tmp_path.exists():
        shutil.rmtree(tmp_path, ignore_errors=True)

    # Verifica resultado
    bins = [destino / "Library" / "bin" / "pdfinfo.exe",
            destino / "bin" / "pdfinfo.exe"]
    if any(b.exists() for b in bins):
        print("  Poppler: OK")
        return True
    else:
        print("  AVISO: Poppler extraido mas pdfinfo.exe nao encontrado.")
        print(f"  Conteudo de vendor/poppler: {list(destino.iterdir())[:5]}")
        return False


def baixar_tesseract():
    """Baixa o instalador do Tesseract para vendor/tesseract_setup.exe."""
    VENDOR.mkdir(exist_ok=True)
    destino = VENDOR / "tesseract_setup.exe"

    if destino.exists():
        print("  Instalador ja baixado.")
        return True

    print("  Baixando instalador do Tesseract (~50MB, aguarde)...")
    return baixar(URLS["tesseract"], destino)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Uso: python _instalar_helper.py [poppler|tesseract]")
        sys.exit(1)

    acao = sys.argv[1].lower()

    if acao == "poppler":
        ok = instalar_poppler()
        sys.exit(0 if ok else 1)

    elif acao == "tesseract":
        ok = baixar_tesseract()
        sys.exit(0 if ok else 1)

    else:
        print(f"Acao desconhecida: {acao}")
        sys.exit(1)
