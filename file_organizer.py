"""
Organização de arquivos PDF: renomeia e move para a pasta correta do setor.
"""

import re
import shutil
import logging
import unicodedata
from pathlib import Path
from typing import Optional, Dict

logger = logging.getLogger(__name__)

MESES = [
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
]

def remover_acentos(texto: str) -> str:
    if not isinstance(texto, str): return texto
    return unicodedata.normalize('NFKD', texto).encode('ASCII', 'ignore').decode('ASCII')

def sanitizar(texto: str) -> str:
    """Remove caracteres inválidos para nomes de arquivo/pasta no Windows e remove acentos."""
    texto = remover_acentos(texto)
    return re.sub(r'[\\/:*?"<>|]', "_", texto).strip()

def _obter_ano_mes(data_str: str):
    """Extrai ano e mês da string de data (qualquer separador: - / _)."""
    try:
        partes = re.split(r'[-/_]', data_str)
        if len(partes) == 3:
            if len(partes[0]) == 4:
                ano = partes[0]
                mes = int(partes[1])
            else:
                ano_str = partes[2]
                ano = "20" + ano_str if len(ano_str) == 2 else ano_str
                mes = int(partes[1])
            if 1 <= mes <= 12:
                return ano, MESES[mes - 1]
    except Exception:
        pass
    return "Desconhecido", "Desconhecido"

def limpar_str(s: str) -> str:
    s = remover_acentos(s)
    return re.sub(r'\s+', ' ', s).strip().lower()

def _obter_nome_extenso(setor_abrev: str, abreviacoes: dict) -> str:
    """Retorna o nome completo associado a uma abreviação, se existir."""
    setor_limpo = limpar_str(setor_abrev)
    for original, abrev in abreviacoes.items():
        if limpar_str(abrev) == setor_limpo:
            return original.upper()
        # Fallback: se o que chegou foi o original com possíveis espaços a mais
        if limpar_str(original) in setor_limpo:
            return original.upper()
    return setor_abrev.upper()

def _obter_abreviacao(setor_extenso: str, abreviacoes: dict) -> str:
    setor_limpo = limpar_str(setor_extenso)
    for original, abrev in abreviacoes.items():
        if limpar_str(original) in setor_limpo:
            return abrev
    return setor_extenso

def organizar_arquivo(
    caminho_arquivo: str,
    dados: Dict[str, Optional[str]],
    config: dict,
) -> Dict[str, object]:
    
    pasta_comprovantes = Path(config["pasta_comprovantes"])
    pasta_erros_cfg = config.get("pasta_erros", "")
    pasta_erros = (
        Path(pasta_erros_cfg) if pasta_erros_cfg
        else pasta_comprovantes / "Erros"
    )
    
    codigo_pedido = dados.get("codigo_pedido")
    setor_lido = dados.get("setor")
    data = dados.get("data")

    # -----------------------------------------------------------------------
    # Verifica campos obrigatórios
    # -----------------------------------------------------------------------
    campos_faltando = []
    if not codigo_pedido: campos_faltando.append("Código do Pedido")
    if not setor_lido: campos_faltando.append("Setor")
    if not data: campos_faltando.append("Data")

    if campos_faltando:
        pasta_erros.mkdir(parents=True, exist_ok=True)
        destino = _nome_unico(pasta_erros / f"ERRO_{Path(caminho_arquivo).name}")
        
        # Em caso de erro, SEMPRE move para a pasta Erros (remove da entrada).
        shutil.move(caminho_arquivo, destino)
            
        msg = f"⚠ Campos não identificados: {', '.join(campos_faltando)} → movido para erros"
        logger.warning(f"{Path(caminho_arquivo).name}: {msg}")
        return {
            "sucesso": False,
            "destino": str(destino),
            "mensagem": msg,
            "campos_faltando": campos_faltando,
        }

    abreviacoes = config.get("abreviacoes_setor", {})
    
    # Lógica para Etiquetagem Especial
    if setor_lido == "ETIQUETAGEM":
        # Formato: ETQ (NOME COLABORADOR) (DATA YYYY-MM-DD).pdf
        nome_colab = dados.get("colaborador", "DESCONHECIDO")
        
        # Converte data de dd/mm/yyyy para yyyy-mm-dd se necessário para o nome
        data_s = sanitizar(data.replace('/', '-'))
        novo_nome = f"ETQ {sanitizar(nome_colab)} {data_s}.pdf"
        
        # Pega a raiz de etiquetagem (se não configurada, usa a de comprovantes)
        raiz_etiq = config.get("pasta_etiquetagem", "")
        if not raiz_etiq:
            raiz_etiq = pasta_comprovantes
        else:
            raiz_etiq = Path(raiz_etiq)
            
        ano, mes = _obter_ano_mes(data)
        
        # {Pasta selecionada pelo usuario}\{Nome do colaborador}\{Ano}\{Mes}\ETQ NOME DATA.pdf
        pasta_setor = raiz_etiq / sanitizar(nome_colab) / ano / mes

    else:
        # Abreviar o setor lido (Para o arquivo PDF)
        setor_arquivo = _obter_abreviacao(setor_lido, abreviacoes)
        # O nome da pasta será sempre o Extenso
        nome_pasta = _obter_nome_extenso(setor_lido, abreviacoes)

        pedido_s = sanitizar(codigo_pedido)
        setor_s  = sanitizar(setor_arquivo)
        data_s   = sanitizar(data.replace('/', '-'))

        # Formato do nome de saída: (numero_pedido) (setor_abreviado) (data)
        formato = config.get("formato_nome_arquivo", "{pedido} {setor} {data}")
        novo_nome = formato.format(pedido=pedido_s, setor=setor_s, data=data_s) + ".pdf"

        # Construção da árvore de pastas
        if config.get("organizar_por_data", True):
            ano, mes = _obter_ano_mes(data)
            pasta_setor = pasta_comprovantes / ano / mes / sanitizar(nome_pasta)
        else:
            pasta_setor = pasta_comprovantes / sanitizar(nome_pasta)

    pasta_setor.mkdir(parents=True, exist_ok=True)

    destino = _nome_unico(pasta_setor / novo_nome)
    
    if config.get("apagar_apos_escanear", True):
        shutil.move(caminho_arquivo, destino)
    else:
        shutil.copy2(caminho_arquivo, destino)
        pasta_proc = Path(caminho_arquivo).parent / "__processados"
        pasta_proc.mkdir(exist_ok=True)
        shutil.move(caminho_arquivo, _nome_unico(pasta_proc / Path(caminho_arquivo).name))

    msg = f"✓ {Path(caminho_arquivo).name} → {destino.name}"
    logger.info(msg)

    return {
        "sucesso": True,
        "destino": str(destino),
        "mensagem": msg,
        "nome_final": destino.name,
    }


def _nome_unico(caminho: Path) -> Path:
    if not caminho.exists():
        return caminho
    stem, suffix, parent = caminho.stem, caminho.suffix, caminho.parent
    i = 1
    while True:
        candidato = parent / f"{stem} ({i}){suffix}"
        if not candidato.exists():
            return candidato
        i += 1
