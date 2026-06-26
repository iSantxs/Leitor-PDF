import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
import os
import re
import shutil
import unicodedata

# --- CONFIGURAÇÃO DO MOTOR OCR ---
pytesseract.pytesseract.tesseract_cmd = r'C:\Users\nathan.barbosa\AppData\Local\Programs\Tesseract-OCR\tesseract.exe'

# --- CONFIGURAÇÕES DE PASTAS ---
PASTA_ORIGEM = r"C:\Users\nathan.barbosa\Documents\Escaneados" 
PASTA_DESTINO = r"C:\Users\nathan.barbosa\Documents\Escaneados\renomeados"

# --- DICIONÁRIO DE ABREVIAÇÕES (DE-PARA) ---
DEPARA_SETORES = {
    "FARMACIA- ANGRA": "CAF",
    "FARMACIA LITORAL": "CAF SET",
    "FARMACIA SATELITE PA- ANGRA": "PA CAF",
    "UNIDADES DE INTERNACAO LITORAL": "UI",
    "HOSPITALIDADE LITORAL": "HOSP",
    "KANBAN CTI": "CTI",
    "KANBAN CENTRO CIRURGICO": "CCG",
    "ATENDIMENTO LITORAL": "ATEND",
    "CME LITORAL": "CME",
    "NUTRICAO LITORAL": "NUTRI",
    "HIGIENIZACAO LITORAL": "HIGI",
    "IMAGEM- ANGRA": "IMG",
    "MAMOGRAFIA LITORAL": "MAMO",
    "TOMOGRAFIA LITORAL": "TOMO",
    "RADIOLOGIA LITORAL": "RADIO",
    "ULTRASSONOGRAFIA LITORAL": "ULTRA",
    "ORTOPEDIA- ANGRA": "ORTO",
    "PA LITORAL": "PA SET",
    "KANBAN LABORATORIO": "LAB",
    "LABORATORIO LITORAL": "LAB SET",
    "MANUTENCAO LITORAL": "MANU",
    "FINANCEIRO LITORAL": "FINANC",
    "SERVICOS ADMINISTRATIVOS LITORAL": "ADM",
    "ALMOXARIFADO LITORAL": "ALMOX SET",
    "CENTRAL DE OPME LITORAL": "OPME",
    "SUPERVISAO ASSISTENCIAL LITORAL": "SUP. ASSIS.",
    "AMBULATORIO LITORAL": "AMBU",
    "ENDOSCOPIA LITORAL": "ENDO"
}

def normalizar_texto(texto):
    """Remove acentos, transforma em maiúsculo e tira espaços extras."""
    texto = unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('utf-8')
    texto = re.sub(r'\s+', ' ', texto).strip().upper()
    return texto

def limpar_nome_arquivo(nome):
    """Remove caracteres que o Windows não aceita em nomes de arquivos."""
    return re.sub(r'[\\/*?:"<>|\n\r]', "", nome).strip()

def formatar_data(data_bruta):
    """Padroniza a data para o formato DD-MM-YY (Ex: 24/06/2026 -> 24-06-26)"""
    partes = data_bruta.split("/")
    if len(partes) == 3:
        ano = partes[2][-2:] 
        return f"{partes[0]}-{partes[1]}-{ano}"
    return data_bruta.replace("/", "-")

def abreviar_destino(nome_lido):
    """Verifica se o nome lido pelo OCR está na nossa lista e retorna a abreviação."""
    nome_limpo = normalizar_texto(nome_lido)
    for chave_original, abreviacao in DEPARA_SETORES.items():
        chave_limpa = normalizar_texto(chave_original)
        if chave_limpa in nome_limpo:
            return abreviacao
    return limpar_nome_arquivo(nome_lido)[:15].strip()

def extrair_info_do_texto(texto_completo):
    """Cérebro do robô: Analisa o texto puro e tenta classificar e extrair os dados."""
    texto_upper = texto_completo.upper()

    # =================================================================
    # 1. MÓDULO: COMPROVANTE DE ETIQUETAGEM
    # =================================================================
    if "ETIQUETAGEM" in texto_upper or "TERMO DE COMPROMETIMENTO" in texto_upper:
        match_data = re.search(r"Volta Redonda[^\d]{1,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
        if match_data:
            return "COMPROVANTE", "ETIQUETAGEM", formatar_data(match_data.group(1))
        return "COMPROVANTE", "ETIQUETAGEM", "SEM_DATA"

    # =================================================================
    # 2. MÓDULO: EMPRÉSTIMO (Entrada ou Saída)
    # =================================================================
    if "EMPRÉSTIMO" in texto_upper or "EMPRESTIMO" in texto_upper:
        match_cod = re.search(r"(\d{5,8})[\W_]{0,5}Data\s*Entrada", texto_completo, re.IGNORECASE)
        if not match_cod:
            match_cod = re.search(r"(?:Entrada|Sa[ií]da)[\W_]{0,5}(\d{5,8})", texto_completo, re.IGNORECASE)
        
        match_forn = re.search(r"(?:Fornecedor|Fomacador|Fomecedor|Fome)[\W_]{0,8}\d*\s*([A-Za-zÀ-ÿ]+)", texto_completo, re.IGNORECASE)
        match_data = re.search(r"Em[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)

        if match_cod and match_forn and match_data:
            codigo = match_cod.group(1).strip()
            fornecedor = limpar_nome_arquivo(match_forn.group(1).upper())
            data = formatar_data(match_data.group(1))
            return codigo, f"EMP {fornecedor}", data

    # =================================================================
    # 3. MÓDULO: ENTRADA (Oncológicos / Controlados)
    # =================================================================
    if "DOCUMENTO DE ENTRADA" in texto_upper or "ENTRADAS DE PRODUTOS" in texto_upper or "ONCOPROD" in texto_upper or "CRISTALIA" in texto_upper:
        match_cod = re.search(r"[Cçc]?[oóeé0]digo[\W_]{0,10}(\d{5,10})", texto_completo, re.IGNORECASE)
        if not match_cod:
            match_cod = re.search(r"\b(00\d{4,8})\b", texto_completo)

        match_estoque = re.search(r"(MAT[\W_]*MED|FARMACIA)", texto_completo, re.IGNORECASE)
        
        match_data = re.search(r"(?:Em|Data|Dt\.)[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
        if not match_data:
            match_data = re.search(r"\b(\d{2}/\d{2}/\d{2,4})\b", texto_completo)

        if match_cod and match_estoque and match_data:
            codigo = match_cod.group(1).strip()
            est = match_estoque.group(1).upper()
            destino = "MAT-MED" if "MAT" in est else "CONTROL" if "FARMACIA" in est else "ENTRADA"
            return codigo, destino, formatar_data(match_data.group(1))

    # =================================================================
    # 4. MÓDULO: SAÍDA / TRANSFERÊNCIA POR SETOR (Padrão Antigo)
    # =================================================================
    match_cod = re.search(r"[Cçc]?[oó0]d\.?[\W_]{0,5}Solic[\s\S]{1,60}?(\d{6,9})", texto_completo, re.IGNORECASE)
    if not match_cod:
        match_cod = re.search(r"\b(11\d{6,7})\b", texto_completo)

    match_data = re.search(r"(?:Em|Dt\.?\s*Sa[ií]da|Data\s*Sa[ií]da)[\W_]{0,5}(\d{2}/\d{2}(?:/\d{2,4})?)", texto_completo, re.IGNORECASE)
    if not match_data:
        match_data = re.search(r"\b(\d{2}/\d{2}/\d{2,4})\b", texto_completo)
    
    freio_coluna = r"(?=\s{2,}|\n|\r|Nr\.|Usu[aá]rio|C[oó]d|Data|Hora)"
    match_setor = re.search(r"Desc\. Setor\s*:\s*(.*?)" + freio_coluna, texto_completo, re.IGNORECASE)
    match_estoque = re.search(r"Estoque Destino\s*\d*\s*(.*?)" + freio_coluna, texto_completo, re.IGNORECASE)

    destino_bruto = None
    if match_setor and match_setor.group(1).strip():
        destino_bruto = match_setor.group(1)
    elif match_estoque and match_estoque.group(1).strip():
        destino_bruto = match_estoque.group(1)

    if match_cod and destino_bruto and match_data:
        codigo = match_cod.group(1).strip()
        data = formatar_data(match_data.group(1))
        destino_abreviado = abreviar_destino(destino_bruto)
        return codigo, destino_abreviado, data

    return None 

def extrair_dados_ocr(caminho_pdf):
    """Gerencia a extração, tentando primeiro o texto nativo e usando OCR só se necessário."""
    try:
        doc = fitz.open(caminho_pdf)
        
        texto_nativo = doc[0].get_text("text")
        
        if len(texto_nativo.strip()) > 100:
            print(f"⚡ Leitura Nativa instantânea para: {os.path.basename(caminho_pdf)}")
            resultado_nativo = extrair_info_do_texto(texto_nativo)
            if resultado_nativo:
                doc.close()
                return resultado_nativo

        print(f"👁️ Iniciando OCR Alta Definição para: {os.path.basename(caminho_pdf)}")
        
        # --- O SEGREDO ESTÁ AQUI: Zoom 3x (300 DPI) ---
        mat = fitz.Matrix(3, 3) 
        pix = doc[0].get_pixmap(matrix=mat) 
        
        # --- APLICANDO FILTRO DE ESCALA DE CINZA ('L') ---
        img_original = Image.open(io.BytesIO(pix.tobytes("png"))).convert('L')
        doc.close()
        
        angulos = [0, 90, 270] 
        texto_final_para_log = f"--- TEXTO NATIVO (FALHOU) ---\n{texto_nativo}\n"
        
        for angulo in angulos:
            if angulo != 0:
                print(f"   🔄 Girando a folha {angulo} graus...")
            
            img = img_original.rotate(angulo, expand=True)
            texto_ocr = pytesseract.image_to_string(img, lang='por', config='--psm 6')
            texto_final_para_log += f"\n\n--- OCR ÂNGULO {angulo} ---\n{texto_ocr}"

            resultado_ocr = extrair_info_do_texto(texto_ocr)
            if resultado_ocr:
                if angulo != 0: print("   ✅ Consegui ler depois de girar a página!")
                return resultado_ocr

        print(f"⚠️ Aviso: O robô não conseguiu achar os dados de '{os.path.basename(caminho_pdf)}'")
        with open(caminho_pdf + "_leitura_ocr.txt", "w", encoding="utf-8") as f:
            f.write(texto_final_para_log)
        print("   -> Criei o arquivo de log para investigação.")
        return None

    except Exception as e:
        print(f"❌ Erro crítico no arquivo {os.path.basename(caminho_pdf)}: {e}")
        return None

def processar_pasta_pdfs():
    if not os.path.exists(PASTA_ORIGEM):
        print(f"❌ Erro: A pasta de origem não foi encontrada no caminho:\n{PASTA_ORIGEM}")
        return

    if not os.path.exists(PASTA_DESTINO):
        os.makedirs(PASTA_DESTINO)

    arquivos = os.listdir(PASTA_ORIGEM)
    pdfs = [arq for arq in arquivos if arq.lower().endswith('.pdf')]
    
    if len(pdfs) == 0:
        print("Nenhum arquivo PDF encontrado na pasta de origem.")
        return

    print(f"📁 Encontrados {len(pdfs)} PDFs para processar.\n")

    for nome_arquivo in pdfs:
        caminho_completo_origem = os.path.join(PASTA_ORIGEM, nome_arquivo)
        dados = extrair_dados_ocr(caminho_completo_origem)
        
        if dados:
            codigo, destino_nome, data = dados
            novo_nome = f"{codigo} {destino_nome} {data}.pdf"
            caminho_completo_destino = os.path.join(PASTA_DESTINO, novo_nome)
            
            try:
                shutil.copy2(caminho_completo_origem, caminho_completo_destino)
                print(f"✅ Renomeado: {nome_arquivo} -> {novo_nome}\n")
            except Exception as e:
                print(f"❌ Erro ao salvar {novo_nome}: {e}\n")

if __name__ == "__main__":
    processar_pasta_pdfs()
    print("="*60)
    input("Processamento OCR finalizado. Pressione ENTER para sair...")
