"""
Janela principal do Leitor de PDF.
Interface com sidebar de navegação, painel de status e log em tempo real.
Tema Light baseado no App ConsultaNF.
"""

import threading
import logging
import queue
import time
import requests
import io
from PIL import Image
from datetime import datetime
from pathlib import Path
import tkinter as tk
import customtkinter as ctk

from config_manager import carregar_config, config_valida
from ocr_extractor import extrair_dados_pdf, tesseract_disponivel
from file_organizer import organizar_arquivo
from setup_wizard import SetupWizard
from settings_window import SettingsWindow
from watcher import MonitorDePasta

logger = logging.getLogger(__name__)

# Fila para comunicação thread-safe entre OCR e GUI
_fila_log = queue.Queue()
_fila_dialog = queue.Queue()  # Para sincronizar o popup do Colaborador

# Cores Light Theme
C_BG = "#f4f7f6"
C_SURFACE = "#ffffff"
C_PRIMARY = "#008a4f"
C_PRIMARY_HOVER = "#006237"
C_TEXT = "#333333"
C_TEXT_MUTED = "#777777"
C_BORDER = "#e0e0e0"

class _QueueLogHandler(logging.Handler):
    def emit(self, record):
        msg = self.format(record)
        nivel = record.levelname
        _fila_log.put({"tipo": "log", "msg": msg, "nivel": nivel})

def _configurar_logging():
    # Remove handlers antigos se houver
    logger = logging.getLogger()
    for h in logger.handlers[:]:
        logger.removeHandler(h)
    
    handler = _QueueLogHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    import sys
    if getattr(sys, 'frozen', False):
        base_dir = Path(sys.executable).parent / "Configuracoes"
    else:
        base_dir = Path(__file__).parent / "Configuracoes"
    log_dir = base_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / "processados.log", encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(message)s"))
    logger.addHandler(file_handler)



def resource_path(relative_path):
    import sys
    import os
    try:
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_path, relative_path)

class MainWindow(ctk.CTk):
    def __init__(self):
        super().__init__()
        _configurar_logging()

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("green")

        self.title("Leitor de PDF — Comprovantes")
        self.geometry("1000x650")
        self.minsize(900, 600)
        self._centralizar()
        self.configure(fg_color=C_BG)
        try:
            self.iconbitmap(resource_path("logo.ico"))
        except Exception:
            pass

        self._cfg = carregar_config()
        self._monitor = None
        self._contadores = {"sucesso": 0, "erro": 0, "total": 0}

        self._construir_ui()
        self._atualizar_fila_periodicamente()

        self.after(200, self._verificar_inicio)

    def _verificar_inicio(self):
        if not config_valida(self._cfg):
            self._abrir_wizard()
        else:
            self._aplicar_config(self._cfg)
            if self._cfg.get("iniciar_monitorando"):
                self._toggle_monitoramento()

    def _abrir_wizard(self):
        wizard = SetupWizard(self, ao_concluir=self._apos_wizard)
        self.wait_window(wizard)

    def _apos_wizard(self, cfg):
        self._cfg = cfg
        self._aplicar_config(cfg)
        self._log_gui("✅ Configuração concluída! Pronto para monitorar.", "sucesso")

    def _aplicar_config(self, cfg):
        pasta = cfg.get("pasta_entrada", "")
        self._lbl_pasta_status.configure(text=pasta or "—")
        if self._monitor and self._monitor.ativo:
            self._monitor.parar()
            self._monitor = None
            self._atualizar_status_botao(False)

    def _construir_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # SIDEBAR
        self._sidebar = ctk.CTkFrame(self, width=240, fg_color=C_SURFACE, corner_radius=0, border_width=1, border_color=C_BORDER)
        self._sidebar.grid(row=0, column=0, sticky="nsew")
        self._sidebar.grid_propagate(False)
        self._construir_sidebar()

        # CONTEÚDO
        self._frame_conteudo = ctk.CTkFrame(self, fg_color=C_BG, corner_radius=0)
        self._frame_conteudo.grid(row=0, column=1, sticky="nsew")
        self._frame_conteudo.grid_rowconfigure(1, weight=1)
        self._frame_conteudo.grid_columnconfigure(0, weight=1)
        self._construir_conteudo()

    def _construir_sidebar(self):
        # Logo
        logo_frame = ctk.CTkFrame(self._sidebar, fg_color=C_SURFACE, height=80, corner_radius=0)
        logo_frame.pack(fill="x")
        logo_frame.pack_propagate(False)
        ctk.CTkLabel(logo_frame, text="📄 LeitorPDF 2.0",
                     font=ctk.CTkFont("Segoe UI", 18, "bold"),
                     text_color=C_PRIMARY).pack(expand=True)

        ctk.CTkLabel(self._sidebar, text="NAVEGAÇÃO",
                     font=ctk.CTkFont("Segoe UI", 10, "bold"),
                     text_color=C_TEXT_MUTED).pack(anchor="w", padx=16, pady=(20, 4))

        self._btn_nav_monitor = self._btn_sidebar("▶ Monitor", ativo=True,
                                                   comando=lambda: self._mostrar_pagina("monitor"))
        self._btn_nav_historico = self._btn_sidebar("📋 Histórico",
                                                     comando=lambda: self._mostrar_pagina("historico"))

        ctk.CTkFrame(self._sidebar, height=1, fg_color=C_BORDER).pack(fill="x", padx=16, pady=16)

        ctk.CTkLabel(self._sidebar, text="SISTEMA",
                     font=ctk.CTkFont("Segoe UI", 10, "bold"),
                     text_color=C_TEXT_MUTED).pack(anchor="w", padx=16, pady=(0, 4))

        self._btn_sidebar("⚙ Configurações", comando=self._abrir_configuracoes)

        self._lbl_tess_status = ctk.CTkLabel(
            self._sidebar, text="", font=ctk.CTkFont("Segoe UI", 10), text_color=C_TEXT_MUTED, wraplength=190
        )
        self._lbl_tess_status.pack(side="bottom", padx=12, pady=12, anchor="w")
        self._verificar_tesseract()

        ctk.CTkLabel(self._sidebar, text="v2.0.0",
                     font=ctk.CTkFont("Segoe UI", 10), text_color=C_TEXT_MUTED).pack(side="bottom", pady=(0, 4))
        
        # Logo Unimed
        self.logo_label = ctk.CTkLabel(self._sidebar, text="")
        self.logo_label.pack(side="bottom", pady=(0, 20), padx=20)
        
        def _carregar_logo():
            try:
                url_logo = "https://www.unimedvr.com.br/litoral/img/logo-nova.png" 
                resposta = requests.get(url_logo, timeout=5)
                raw_img = Image.open(io.BytesIO(resposta.content))
                
                nova_largura = 140
                proporcao = (nova_largura / float(raw_img.size[0]))
                nova_altura = int((float(raw_img.size[1]) * float(proporcao)))
                
                img_logo = ctk.CTkImage(light_image=raw_img, size=(nova_largura, nova_altura))
                self.after(0, lambda: self.logo_label.configure(image=img_logo, text=""))
            except Exception:
                pass
                
        threading.Thread(target=_carregar_logo, daemon=True).start()

    def _btn_sidebar(self, texto: str, ativo=False, comando=None) -> ctk.CTkButton:
        btn = ctk.CTkButton(
            self._sidebar, text=texto, anchor="w", height=40,
            fg_color="#c8e6c9" if ativo else "transparent",
            hover_color="#a5d6a7",
            text_color=C_PRIMARY if ativo else C_TEXT,
            font=ctk.CTkFont("Segoe UI", 13, "bold" if ativo else "normal"),
            corner_radius=8,
            command=comando,
        )
        btn.pack(fill="x", padx=12, pady=2)
        return btn

    def _construir_conteudo(self):
        hdr = ctk.CTkFrame(self._frame_conteudo, fg_color=C_SURFACE, height=64, corner_radius=0, border_width=1, border_color=C_BORDER)
        hdr.grid(row=0, column=0, sticky="ew")
        hdr.grid_propagate(False)

        self._lbl_titulo_pagina = ctk.CTkLabel(
            hdr, text="Monitor de Pasta",
            font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color=C_TEXT
        )
        self._lbl_titulo_pagina.pack(side="left", padx=24, pady=18)

        self._paginas = {}
        container = ctk.CTkFrame(self._frame_conteudo, fg_color="transparent")
        container.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)

        self._pagina_monitor = self._criar_pagina_monitor(container)
        self._pagina_historico = self._criar_pagina_historico(container)

        self._paginas["monitor"] = self._pagina_monitor
        self._paginas["historico"] = self._pagina_historico

        self._mostrar_pagina("monitor")

    def _criar_pagina_monitor(self, parent) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_rowconfigure(2, weight=1)
        frame.grid_columnconfigure(0, weight=1)

        # Cards
        cards = ctk.CTkFrame(frame, fg_color="transparent")
        cards.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        cards.grid_columnconfigure((0, 1, 2), weight=1)

        self._card_status = self._card_info(cards, "Status", "⏹ Parado", "#e74c3c", 0)
        self._card_sucesso = self._card_info(cards, "Processados", "0", C_PRIMARY, 1)
        self._card_erro = self._card_info(cards, "Com Erro", "0", "#f39c12", 2)

        # Controles
        ctrl = ctk.CTkFrame(frame, fg_color=C_SURFACE, corner_radius=10, border_width=1, border_color=C_BORDER)
        ctrl.grid(row=1, column=0, sticky="ew", padx=20, pady=8)
        
        info_pasta = ctk.CTkFrame(ctrl, fg_color="transparent")
        info_pasta.pack(fill="x", padx=16, pady=12)
        ctk.CTkLabel(info_pasta, text="📥 Pasta Monitorada:", font=ctk.CTkFont("Segoe UI", 12, "bold"), text_color=C_TEXT_MUTED).pack(side="left")
        self._lbl_pasta_status = ctk.CTkLabel(info_pasta, text="—", font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT)
        self._lbl_pasta_status.pack(side="left", padx=(8, 0))

        botoes = ctk.CTkFrame(ctrl, fg_color="transparent")
        botoes.pack(fill="x", padx=16, pady=(0, 16))

        self._btn_monitor = ctk.CTkButton(
            botoes, text="▶ Iniciar Monitoramento", height=40, font=ctk.CTkFont("Segoe UI", 13, "bold"),
            fg_color=C_PRIMARY, hover_color=C_PRIMARY_HOVER, text_color=C_SURFACE, corner_radius=8,
            command=self._toggle_monitoramento,
        )
        self._btn_monitor.pack(side="left", expand=True, fill="x", padx=(0, 8))

        self._btn_batch = ctk.CTkButton(
            botoes, text="Processar Lote Agora", height=40, font=ctk.CTkFont("Segoe UI", 13, "bold"),
            fg_color="#3498db", hover_color="#2980b9", text_color=C_SURFACE, corner_radius=8,
            command=self._processar_lote_agora,
        )
        self._btn_batch.pack(side="left", expand=True, fill="x", padx=(8, 0))

        # Log
        ctk.CTkLabel(frame, text="📋 Log em Tempo Real", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT_MUTED).grid(row=2, column=0, sticky="nw", padx=24, pady=(8, 2))
        self._log_box = ctk.CTkTextbox(
            frame, fg_color=C_SURFACE, border_color=C_BORDER, border_width=1,
            font=ctk.CTkFont("Cascadia Code", 11), text_color=C_TEXT, corner_radius=8, state="disabled",
        )
        self._log_box.grid(row=2, column=0, sticky="nsew", padx=20, pady=(32, 16))

        return frame

    def _card_info(self, parent, titulo: str, valor: str, cor: str, coluna: int) -> ctk.CTkLabel:
        card = ctk.CTkFrame(parent, fg_color=C_SURFACE, corner_radius=10, border_width=1, border_color=C_BORDER)
        card.grid(row=0, column=coluna, padx=6, pady=0, sticky="ew")
        ctk.CTkLabel(card, text=titulo, font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_MUTED).pack(anchor="w", padx=14, pady=(12, 0))
        lbl = ctk.CTkLabel(card, text=valor, font=ctk.CTkFont("Segoe UI", 22, "bold"), text_color=cor)
        lbl.pack(anchor="w", padx=14, pady=(0, 12))
        return lbl

    def _criar_pagina_historico(self, parent) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        self._historico_box = ctk.CTkTextbox(
            frame, fg_color=C_SURFACE, border_color=C_BORDER, border_width=1,
            font=ctk.CTkFont("Cascadia Code", 11), text_color=C_TEXT, state="disabled",
        )
        self._historico_box.grid(row=0, column=0, sticky="nsew", padx=20, pady=16)
        ctk.CTkButton(frame, text="🗑 Limpar Histórico", width=160, fg_color="#e74c3c", hover_color="#c0392b",
                      command=self._limpar_historico).grid(row=1, column=0, padx=20, pady=(0, 16), sticky="e")
        self._carregar_historico()
        return frame

    def _carregar_historico(self):
        import sys
        if getattr(sys, 'frozen', False):
            base_dir = Path(sys.executable).parent / "Configuracoes"
        else:
            base_dir = Path(__file__).parent / "Configuracoes"
        log_path = base_dir / "logs" / "processados.log"
        if log_path.exists():
            try:
                with open(log_path, encoding="utf-8") as f: conteudo = f.read()
                self._historico_box.configure(state="normal")
                self._historico_box.delete("1.0", "end")
                self._historico_box.insert("1.0", conteudo or "(nenhum registro ainda)")
                self._historico_box.configure(state="disabled")
            except Exception: pass

    def _limpar_historico(self):
        self._historico_box.configure(state="normal")
        self._historico_box.delete("1.0", "end")
        self._historico_box.insert("1.0", "(histórico limpo)")
        self._historico_box.configure(state="disabled")
        
        import sys
        if getattr(sys, 'frozen', False):
            base_dir = Path(sys.executable).parent / "Configuracoes"
        else:
            base_dir = Path(__file__).parent / "Configuracoes"
        log_path = base_dir / "logs" / "processados.log"
        try: log_path.write_text("", encoding="utf-8")
        except Exception: pass

    def _mostrar_pagina(self, nome: str):
        titulos = {"monitor": "Monitor de Pasta", "historico": "Histórico de Processamentos"}
        for n, pag in self._paginas.items():
            if n == nome: pag.grid(row=0, column=0, sticky="nsew")
            else: pag.grid_remove()
        self._lbl_titulo_pagina.configure(text=titulos.get(nome, nome))
        
        # Atualiza o visual dos botões da sidebar
        if hasattr(self, "_btn_nav_monitor") and hasattr(self, "_btn_nav_historico"):
            self._btn_nav_monitor.configure(
                fg_color="#c8e6c9" if nome == "monitor" else "transparent",
                text_color=C_PRIMARY if nome == "monitor" else C_TEXT,
                font=ctk.CTkFont("Segoe UI", 13, "bold" if nome == "monitor" else "normal")
            )
            self._btn_nav_historico.configure(
                fg_color="#c8e6c9" if nome == "historico" else "transparent",
                text_color=C_PRIMARY if nome == "historico" else C_TEXT,
                font=ctk.CTkFont("Segoe UI", 13, "bold" if nome == "historico" else "normal")
            )

        if nome == "historico": self._carregar_historico()

    def _toggle_monitoramento(self):
        if self._monitor and self._monitor.ativo:
            self._monitor.parar()
            self._monitor = None
            self._atualizar_status_botao(False)
            self._log_gui("🛑 Monitoramento parado.", "info")
        else:
            pasta = self._cfg.get("pasta_entrada", "")
            if not pasta or not Path(pasta).is_dir():
                self._log_gui("⚠ Pasta de entrada inválida. Abra as Configurações.", "erro")
                return
            self._monitor = MonitorDePasta(pasta, self._processar_pdf_em_background)
            self._monitor.iniciar()
            self._atualizar_status_botao(True)
            self._log_gui(f"▶ Monitorando: {pasta}", "sucesso")

    def _atualizar_status_botao(self, ativo: bool):
        if ativo:
            self._btn_monitor.configure(text="⏹ Parar Monitoramento", fg_color="#e74c3c", hover_color="#c0392b")
            self._card_status.configure(text="● Ativo", text_color=C_PRIMARY)
        else:
            self._btn_monitor.configure(text="▶ Iniciar Monitoramento", fg_color=C_PRIMARY, hover_color=C_PRIMARY_HOVER)
            self._card_status.configure(text="⏹ Parado", text_color="#e74c3c")

    def _processar_pdf_em_background(self, caminho: str):
        def _processar():
            _fila_log.put({"tipo": "log", "msg": f"🔍 Extraindo: {Path(caminho).name}", "nivel": "INFO"})
            try:
                dados = extrair_dados_pdf(
                    caminho,
                    padroes=self._cfg["padroes"],
                    idioma=self._cfg.get("idioma_ocr", "por+eng"),
                    dpi=self._cfg.get("dpi_ocr", 300),
                )
                
                # Intervenção Manual: Se for etiquetagem e não tiver colaborador
                if dados.get("setor") == "ETIQUETAGEM":
                    _fila_log.put({"tipo": "pedir_colaborador", "arquivo": caminho})
                    colab = _fila_dialog.get() # Bloqueia até a UI responder
                    if not colab: colab = "DESCONHECIDO"
                    dados["colaborador"] = colab

                resultado = organizar_arquivo(caminho, dados, self._cfg)

                if resultado["sucesso"]:
                    self._contadores["sucesso"] += 1
                    self._contadores["total"] += 1
                    _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "SUCESSO"})
                    self._notificar(f"✓ {resultado.get('nome_final','')}", resultado.get("setor", ""))
                else:
                    self._contadores["erro"] += 1
                    self._contadores["total"] += 1
                    _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "WARNING"})

                _fila_log.put({"tipo": "contadores", "dados": self._contadores})

            except Exception as exc:
                _fila_log.put({"tipo": "log", "msg": f"❌ Erro: {exc}", "nivel": "ERROR"})
                self._contadores["erro"] += 1

        threading.Thread(target=_processar, daemon=True).start()

    def _processar_lote_agora(self):
        pasta = self._cfg.get("pasta_entrada", "")
        if not pasta or not Path(pasta).is_dir():
            self._log_gui("⚠ Pasta de entrada inválida.", "erro")
            return
            
        arquivos = list(Path(pasta).glob("*.pdf"))
        if not arquivos:
            self._log_gui("Nenhum PDF encontrado na pasta.", "info")
            return
            
        self._log_gui(f"🚀 Iniciando Lote: {len(arquivos)} arquivos...", "info")
        self._btn_batch.configure(state="disabled")
        
        # Cria uma fila de processamento sequencial para não sobrecarregar
        def _worker():
            for arquivo in arquivos:
                if not arquivo.exists(): continue
                self._log_gui(f"Processando lote: {arquivo.name}", "info")
                
                dados = extrair_dados_pdf(
                    str(arquivo),
                    padroes=self._cfg["padroes"],
                    idioma=self._cfg.get("idioma_ocr", "por+eng"),
                    dpi=self._cfg.get("dpi_ocr", 300),
                )
                
                if dados.get("setor") == "ETIQUETAGEM":
                    _fila_log.put({"tipo": "pedir_colaborador", "arquivo": str(arquivo)})
                    colab = _fila_dialog.get()
                    dados["colaborador"] = colab or "DESCONHECIDO"

                resultado = organizar_arquivo(str(arquivo), dados, self._cfg)
                if resultado["sucesso"]:
                    self._contadores["sucesso"] += 1
                    _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "SUCESSO"})
                else:
                    self._contadores["erro"] += 1
                    _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "WARNING"})
                
                self._contadores["total"] += 1
                _fila_log.put({"tipo": "contadores", "dados": self._contadores})
                time.sleep(0.5)
                
            self._log_gui("✅ Lote Concluído!", "sucesso")
            self.after(0, lambda: self._btn_batch.configure(state="normal"))
            
        threading.Thread(target=_worker, daemon=True).start()

    def _log_gui(self, msg: str, nivel: str = "info"):
        _fila_log.put({"tipo": "log", "msg": msg, "nivel": nivel.upper()})

    def _atualizar_fila_periodicamente(self):
        CORES = {"SUCESSO": C_PRIMARY, "INFO": C_TEXT_MUTED, "WARNING": "#e67e22", "ERROR": "#e74c3c"}
        try:
            while True:
                item = _fila_log.get_nowait()
                if item.get("tipo") == "contadores":
                    c = item["dados"]
                    self._card_sucesso.configure(text=str(c["sucesso"]))
                    self._card_erro.configure(text=str(c["erro"]))
                elif item.get("tipo") == "pedir_colaborador":
                    arquivo = item["arquivo"]
                    nome = Path(arquivo).name
                    dialog = ctk.CTkInputDialog(text=f"Etiquetagem detectada.\nQual o nome do Colaborador?\nArquivo: {nome}", title="Inserir Colaborador")
                    res = dialog.get_input()
                    _fila_dialog.put(res)
                elif item.get("tipo") == "log":
                    msg = item.get("msg", "")
                    nivel = item.get("nivel", "INFO").upper()
                    cor = CORES.get(nivel, CORES["INFO"])
                    hora = datetime.now().strftime("%H:%M:%S")
                    linha = f"[{hora}] {msg}\n"

                    self._log_box.configure(state="normal")
                    self._log_box.insert("end", linha)
                    start = self._log_box.index("end - 2 lines")
                    end   = self._log_box.index("end - 1 char")
                    tag = f"cor_{nivel}"
                    self._log_box.tag_config(tag, foreground=cor)
                    self._log_box.tag_add(tag, start, end)
                    self._log_box.see("end")
                    self._log_box.configure(state="disabled")
        except queue.Empty:
            pass

        self.after(100, self._atualizar_fila_periodicamente)

    def _abrir_configuracoes(self):
        SettingsWindow(self, ao_salvar=self._apos_salvar_config)

    def _apos_salvar_config(self, cfg):
        self._cfg = cfg
        self._aplicar_config(cfg)
        self._log_gui("⚙ Configurações atualizadas.", "sucesso")

    def _verificar_tesseract(self):
        def _checar():
            ok = tesseract_disponivel()
            self.after(0, lambda: self._lbl_tess_status.configure(
                text="✅ Tesseract: OK" if ok else "⚠ Tesseract não encontrado!\nVerifique a instalação.",
                text_color=C_PRIMARY if ok else "#e74c3c",
            ))
        threading.Thread(target=_checar, daemon=True).start()

    def _notificar(self, titulo: str, corpo: str):
        if not self._cfg.get("notificacoes", True): return
        try:
            from plyer import notification
            notification.notify(title=f"LeitorPDF — {titulo}", message=corpo, app_name="Leitor de PDF", timeout=5)
        except Exception: pass

    def _centralizar(self):
        self.update_idletasks()
        w, h = 1000, 650
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
