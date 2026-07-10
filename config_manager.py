"""
Gerenciamento de configurações do Leitor de PDF.
Salva as configurações em config.json na pasta do programa.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict


def resource_path(relative_path: str) -> str:
    """Retorna o caminho absoluto de um recurso, compatível com PyInstaller."""
    try:
        base_path = sys._MEIPASS
    except AttributeError:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

# Caminho do arquivo de configuração (fica ao lado do executável / script)
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent / "Configuracoes"
else:
    BASE_DIR = Path(__file__).parent / "Configuracoes"

BASE_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_FILE = BASE_DIR / "config.json"

# Configuração padrão — usada na primeira execução
DEFAULT_CONFIG: Dict[str, Any] = {
    "configurado": False,                          # False = mostra o wizard de primeiro uso
    "pasta_entrada": "",                           # Onde o scanner salva os PDFs
    "pasta_comprovantes": "",                      # Raiz das pastas de setores
    "pasta_erros": "",                             # PDFs não identificados (vazio = auto)
    "pasta_etiquetagem": "",                       # Raiz para salvar Etiquetagens
    "colaboradores_etiquetagem": [
        "Nathan Barbosa",
        "Ithalo Dias",
        "Alex Junior",
        "Luigi Ribeiro",
        "Dimitri Reis"
    ],
    "padroes": {
        # ⚠️  AJUSTE ESSES RÓTULOS CONFORME O SEU COMPROVANTE
        # Eles devem ser o texto que aparece ANTES do dado no documento.
        # Exemplo: se o comprovante tem "Pedido: 12345", deixe "Pedido:" na lista.
        "codigo_pedido": [
            "Pedido:",
            "Nº Pedido:",
            "No. Pedido:",
            "Cod. Pedido:",
            "Código do Pedido:",
            "Numero do Pedido:"
        ],
        "setor": [
            "Setor:",
            "Departamento:",
            "Dep.:",
            "Area:",
            "Área:"
        ],
        "data": [
            "Data:",
            "Data do Pedido:",
            "Dt.:",
            "Data de Emissão:",
            "Emitido em:"
        ]
    },
    # Formato do nome do arquivo de saída
    # Variáveis disponíveis: {pedido}, {setor}, {data}
    "formato_nome_arquivo": "{pedido} {setor} {data}",
    "idioma_ocr": "por+eng",   # Idioma do Tesseract (por = português, eng = inglês)
    "dpi_ocr": 400,             # DPI para conversão de PDF para imagem (400 = boa qualidade para textos finos)
    "notificacoes": True,       # Notificações toast do Windows
    "iniciar_monitorando": False, # Iniciar monitoramento automaticamente ao abrir
    "tesseract_cmd": "",              # Vazio = deteccao automatica pelo sistema
    "organizar_por_data": True,
    "abreviacoes_setor": {
        "farmacia- angra": "CAF",
        "farmacia litoral": "CAF SET",
        "farmacia satelite pa- angra": "PA CAF",
        "unidades de internacao litoral": "UI",
        "hospitalidade litoral": "HOSP",
        "kanban cti": "CTI",
        "kanban centro cirurgico": "CCG",
        "atendimento litoral": "ATEND",
        "cme litoral": "CME",
        "nutricao litoral": "NUTRI",
        "higienizacao litoral": "HIGI",
        "imagem- angra": "IMG",
        "mamografia litoral": "MAMO",
        "tomografia litoral": "TOMO",
        "radiologia litoral": "RADIO",
        "ultrassonografia litoral": "ULTRA",
        "ortopedia- angra": "ORTO",
        "pa litoral": "PA SET",
        "kanban laboratorio": "LAB",
        "laboratorio litoral": "LAB SET",
        "manutencao litoral": "MANU",
        "financeiro litoral": "FINANC",
        "servicos administrativos litoral": "ADM",
        "almoxarifado litoral": "ALMOX SET",
        "central de opme litoral": "OPME",
        "supervisao assistencial litoral": "SUP. ASSIS.",
        "ambulatorio litoral": "AMBU",
        "endoscopia litoral": "ENDO"
    }
}


def carregar_config() -> Dict[str, Any]:
    """Carrega a configuração do arquivo JSON, mesclando com os defaults."""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config_salva = json.load(f)
            config = DEFAULT_CONFIG.copy()
            _merge_profundo(config, config_salva)
            return config
        except (json.JSONDecodeError, IOError, OSError):
            pass
    return DEFAULT_CONFIG.copy()


def salvar_config(config: Dict[str, Any]) -> None:
    """Salva a configuração no arquivo JSON."""
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def config_valida(config: Dict[str, Any]) -> bool:
    """Verifica se a configuração tem os campos obrigatórios preenchidos."""
    return bool(
        config.get("configurado") and
        config.get("pasta_entrada") and
        config.get("pasta_comprovantes")
    )


def _merge_profundo(base: dict, override: dict) -> None:
    """Merge recursivo: valores do override sobrescrevem o base."""
    for key, value in override.items():
        if key in base and isinstance(base[key], dict) and isinstance(value, dict):
            _merge_profundo(base[key], value)
        else:
            base[key] = value
