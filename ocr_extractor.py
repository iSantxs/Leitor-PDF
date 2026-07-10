"""
Extração de dados via OCR de PDFs escaneados.
Suporta Tesseract bundled (na pasta vendor/) ou instalado no sistema.
"""

import re
import os
import sys
import logging
import subprocess
from pathlib import Path
from typing import Optional, Dict

logger = logging.getLogger(__name__)

# --- PATCH PARA OCULTAR JANELA DO CMD NO WINDOWS (Tesseract e Poppler) ---
if os.name == 'nt':
    _original_popen = subprocess.Popen
    def _custom_popen(*args, **kwargs):
        if 'creationflags' not in kwargs:
            kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW
        return _original_popen(*args, **kwargs)
    subprocess.Popen = _custom_popen
# -------------------------------------------------------------------------

from config_manager import carregar_config

# ---------------------------------------------------------------------------
# Detecção automática de Tesseract e Poppler
# ---------------------------------------------------------------------------

def _base_dir() -> Path:
    """Retorna o diretório base: pasta do EXE (frozen) ou do script."""
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent

def _get_tesseract_cmd() -> Optional[str]:
    """
    Detecta o executável do Tesseract.
    """
    cfg = carregar_config()
    cmd_cfg = cfg.get("tesseract_cmd", "")
    if cmd_cfg and os.path.isfile(cmd_cfg):
        return cmd_cfg

    vendor = _base_dir() / "vendor" / "tesseract" / "tesseract.exe"
    if vendor.exists():
        return str(vendor)

    caminhos_padrao = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.expanduser(r"~\AppData\Local\Tesseract-OCR\tesseract.exe"),
    ]
    for caminho in caminhos_padrao:
        if os.path.isfile(caminho):
            return caminho

    return None

def _get_poppler_path() -> Optional[str]:
    for subpath in ["vendor/poppler/Library/bin", "vendor/poppler/bin"]:
        pasta = _base_dir() / subpath
        if pasta.exists():
            return str(pasta)
    return None

def tesseract_disponivel() -> bool:
    try:
        import pytesseract
        cmd = _get_tesseract_cmd()
        if cmd:
            pytesseract.pytesseract.tesseract_cmd = cmd
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False

# ---------------------------------------------------------------------------
# Funções auxiliares de extração de campos (Baseado no script.py)
# ---------------------------------------------------------------------------

def _limpar_nome_arquivo(nome):
    return re.sub(r'[\\/*?:"<>|\n\r]', "", nome).strip()

def _formatar_data(data_bruta):
    partes = data_bruta.split("/")
    if len(partes) == 3:
        # Preserva ano em 4 digitos se disponivel; senao mantém 2
        ano = partes[2] if len(partes[2]) == 4 else "20" + partes[2][-2:]
        return f"{partes[0]}-{partes[1]}-{ano}"
    return data_bruta.replace("/", "-")

def _extrair_modulos(texto_completo):
    """Analisa o texto puro e tenta classificar e extrair os dados baseado nos módulos."""
    texto_upper = texto_completo.upper()

    # 1. MÓDULO: COMPROVANTE DE ETIQUETAGEM
    if "ETIQUETAGEM" in texto_upper or "TERMO DE COMPROMETIMENTO" in texto_upper:
        match_data = re.search(r"Volta Redonda[^\d]{1,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
        if match_data:
            return "COMPROVANTE", "ETIQUETAGEM", _formatar_data(match_data.group(1))
        return "COMPROVANTE", "ETIQUETAGEM", "SEM_DATA"

    # 2. MÓDULO: EMPRÉSTIMO (Entrada ou Saída)
    if "EMPRÉSTIMO" in texto_upper or "EMPRESTIMO" in texto_upper:
        match_cod = re.search(r"(\d{5,8})[\W_]{0,5}Data\s*Entrada", texto_completo, re.IGNORECASE)
        if not match_cod:
            match_cod = re.search(r"(?:Entrada|Sa[ií]da)[\W_]{0,5}(\d{5,8})", texto_completo, re.IGNORECASE)
        
        match_forn = re.search(r"(?:Fornecedor|Fomacador|Fomecedor|Fome)[\W_]{0,8}\d*\s*([A-Za-zÀ-ÿ]+)", texto_completo, re.IGNORECASE)
        match_data = re.search(r"Em[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)

        codigo = match_cod.group(1).strip() if match_cod else None
        fornecedor = f"EMP {_limpar_nome_arquivo(match_forn.group(1).upper())}" if match_forn else None
        data = _formatar_data(match_data.group(1)) if match_data else None
        return codigo, fornecedor, data

    # 3. MÓDULO: ENTRADA (Oncológicos / Controlados)
    if "DOCUMENTO DE ENTRADA" in texto_upper or "ENTRADAS DE PRODUTOS" in texto_upper or "ONCOPROD" in texto_upper or "CRISTALIA" in texto_upper:
        match_cod = re.search(r"[Cçc]?[oóeé0]digo[\W_]{0,10}(\d{5,10})", texto_completo, re.IGNORECASE)
        if not match_cod:
            match_cod = re.search(r"\b(00\d{4,8})\b", texto_completo)

        match_estoque = re.search(r"(MAT[\W_]*MED|FARMACIA)", texto_completo, re.IGNORECASE)
        match_data = re.search(r"(?:Em|Data|Dt\.)[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
        if not match_data:
            match_data = re.search(r"\b(\d{2}/\d{2}/\d{2,4})\b", texto_completo)

        codigo = match_cod.group(1).strip() if match_cod else None
        if match_estoque:
            est = match_estoque.group(1).upper()
            destino = "MAT-MED" if "MAT" in est else "CONTROL" if "FARMACIA" in est else "ENTRADA"
        else:
            destino = None
        data = _formatar_data(match_data.group(1)) if match_data else None
        return codigo, destino, data

    # 4. MÓDULO: SAÍDA / TRANSFERÊNCIA POR SETOR
    match_cod = re.search(r"[Cçc]?[oó0]d\.?[\W_]{0,5}Solic[\s\S]{1,60}?(\d{6,9})", texto_completo, re.IGNORECASE)
    if not match_cod:
        match_cod = re.search(r"\b(11\d{6,7})\b", texto_completo)

    match_data = re.search(r"(?:Em|Dt\.?\s*Sa[ií]da|Data\s*Sa[ií]da)[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
    if not match_data:
        match_data = re.search(r"\b(\d{2}/\d{2}/\d{2,4})\b", texto_completo)
    
    freio_coluna = r"(?=\s{2,}|\n|\r|Nr\.|Usu[aá]rio|C[oó]d|Data|Hora|Observa[çc][ãa]o)"
    match_setor = re.search(r"Desc\. Setor\s*:\s*(.*?)" + freio_coluna, texto_completo, re.IGNORECASE)
    match_estoque = re.search(r"Estoque Destino\s*\d*\s*(.*?)" + freio_coluna, texto_completo, re.IGNORECASE)

    destino_bruto = None
    if match_setor and match_setor.group(1).strip():
        destino_bruto = match_setor.group(1)
    elif match_estoque and match_estoque.group(1).strip():
        destino_bruto = match_estoque.group(1)

    codigo = match_cod.group(1).strip() if match_cod else None
    data = _formatar_data(match_data.group(1)) if match_data else None
    return codigo, destino_bruto, data

# ---------------------------------------------------------------------------
# Extração principal
# ---------------------------------------------------------------------------

def extrair_dados_pdf(
    caminho_pdf: str,
    padroes: Dict[str, list],
    idioma: str = "por+eng",
    dpi: int = 400, # DPI aumentado para 400 para melhorar leitura de textos finos
) -> Dict[str, Optional[str]]:
    
    try:
        import pytesseract
        from pdf2image import convert_from_path
        import fitz
    except ImportError as exc:
        raise RuntimeError(f"Biblioteca não instalada: {exc}") from exc

    cmd = _get_tesseract_cmd()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd

    poppler_path = _get_poppler_path()
    
    texto_completo = ""
    
    # 1. TENTA LEITURA NATIVA PRIMEIRO
    try:
        doc = fitz.open(caminho_pdf)
        texto_nativo = doc[0].get_text("text")
        if len(texto_nativo.strip()) > 100:
            texto_completo = texto_nativo
            logger.info("Leitura nativa bem sucedida.")
        doc.close()
    except Exception:
        pass

    cod, seto, dt = _extrair_modulos(texto_completo)
    
    # 2. SE NATIVA FALHOU, FAZ OCR
    if not cod or not seto or not dt:
        logger.info(f"Tentando OCR na imagem para: {Path(caminho_pdf).name}")
        convert_kwargs: dict = {"dpi": dpi, "fmt": "jpeg"}
        if poppler_path:
            convert_kwargs["poppler_path"] = poppler_path
            
        try:
            imagens = convert_from_path(caminho_pdf, **convert_kwargs)
            texto_ocr = ""
            
            from PIL import ImageEnhance
            for img in imagens:
                # Pré-processamento: converter para tons de cinza e dobrar o contraste
                img_gray = img.convert("L")
                img_contrast = ImageEnhance.Contrast(img_gray).enhance(2.5) # Contraste alto para papéis finos/claros
                
                texto = pytesseract.image_to_string(img_contrast, lang=idioma, config="--psm 3 --oem 3")
                
                # Se encontrou muito pouco texto, tenta o modo 11 (Sparse text)
                if len(texto.strip()) < 50:
                    texto = pytesseract.image_to_string(img_contrast, lang=idioma, config="--psm 11 --oem 3")
                    
                texto_ocr += texto + "\n"
                
            texto_completo = texto_ocr
            cod, seto, dt = _extrair_modulos(texto_completo)
        except Exception as exc:
            raise RuntimeError(f"Erro no OCR: {exc}") from exc

    resultado = {
        "codigo_pedido": cod,
        "setor": seto,
        "data": dt,
        "texto_bruto": texto_completo
    }
    
    logger.info(f"Resultado — Pedido: {cod} | Setor: {seto} | Data: {dt}")
    return resultado
