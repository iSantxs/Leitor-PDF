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

from config_manager import carregar_config, config_valida, resource_path, BASE_DIR
from ocr_extractor import extrair_dados_pdf, tesseract_disponivel
from file_organizer import organizar_arquivo
from setup_wizard import SetupWizard
from settings_window import SettingsWindow
from watcher import MonitorDePasta

logger = logging.getLogger(__name__)

# Fila para comunicação thread-safe entre OCR e GUI
_fila_log = queue.Queue()
_fila_dialogos = queue.Queue()
_lock_contadores = threading.Lock()  # Protege incrementos paralelos dos contadores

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

    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.FileHandler(log_dir / "processados.log", encoding="utf-8")
    file_handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)s  %(message)s"))
    logger.addHandler(file_handler)






class EtiquetagemWindow(ctk.CTkToplevel):
    def __init__(self, parent, caminho_arquivo: str, dados_extraidos: dict, cfg: dict, fila_retorno, ao_fechar=None):
        super().__init__(parent)
        self.title("Registrar Etiquetagem")
        self.geometry("900x550")
        
        # Centralizar
        self.update_idletasks()
        x = parent.winfo_rootx() + (parent.winfo_width() // 2) - 450
        y = parent.winfo_rooty() + (parent.winfo_height() // 2) - 275
        self.geometry(f"+{x}+{y}")
        
        self.transient(parent)
        self.grab_set()
        
        self.caminho_arquivo = caminho_arquivo
        self._dados = dados_extraidos or {}
        self._cfg = cfg
        self._retorno = fila_retorno
        self._ao_fechar = ao_fechar
        self.doc = None
        self.page = None

        self.configure(fg_color=C_BG)
        
        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Left Column: PDF Preview
        self.left_frame = ctk.CTkFrame(main_frame, fg_color="#e0e5e3", width=420)
        self.left_frame.pack(side="left", fill="y", expand=True, padx=(0, 10))
        self.left_frame.pack_propagate(False)
        
        self.lbl_pdf = ctk.CTkLabel(self.left_frame, text="Carregando PDF...")
        self.lbl_pdf.pack(expand=True, fill="both", padx=5, pady=5)
        
        self.after(100, self._render_pdf)

        # Right Column: Form
        right_frame = ctk.CTkFrame(main_frame, width=400, fg_color="transparent")
        right_frame.pack(side="right", fill="y", padx=10)
        
        nome_arq = Path(caminho_arquivo).name
        ctk.CTkLabel(right_frame, text="🏷️ Registro de Etiquetagem", font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color="#008a4f").pack(pady=(10,5))
        
        lbl_nome = ctk.CTkLabel(right_frame, text=f"Arquivo: {nome_arq}", font=ctk.CTkFont("Segoe UI", 12), text_color="#7f8c8d", wraplength=380)
        lbl_nome.pack(pady=(0,20))

        frame_form = ctk.CTkFrame(right_frame, fg_color="transparent")
        frame_form.pack(fill="x")

        ctk.CTkLabel(frame_form, text="Nome do Colaborador:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        
        opcoes_colaboradores = self._cfg.get("colaboradores_etiquetagem", ["Nathan Barbosa", "Ithalo Dias", "Alex Junior", "Luigi Ribeiro", "Dimitri Reis"])
        self.entry_nome = ctk.CTkOptionMenu(
            frame_form,
            values=opcoes_colaboradores,
            width=380, height=35,
            fg_color="#008a4f", button_color="#006237", button_hover_color="#004a29"
        )
        self.entry_nome.pack(pady=(0, 15))
        
        colab_atual = self._dados.get("colaborador", "")
        if colab_atual and colab_atual in opcoes_colaboradores:
            self.entry_nome.set(colab_atual)
        else:
            self.entry_nome.set(opcoes_colaboradores[0] if opcoes_colaboradores else "")

        ctk.CTkLabel(frame_form, text="Data da Etiquetagem:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        
        frame_data = ctk.CTkFrame(frame_form, fg_color="transparent")
        frame_data.pack(fill="x", pady=(0, 20))
        
        self.entry_data = ctk.CTkEntry(frame_data, width=330, height=35, placeholder_text="DD/MM/AAAA")
        self.entry_data.pack(side="left")
        if self._dados.get("data") and self._dados.get("data") != "SEM_DATA":
            # Formato vem como YYYY-MM-DD
            try:
                dt = self._dados["data"]
                # Caso a data já venha pronta
                parts = dt.split("-")
                if len(parts) == 3:
                    self.entry_data.insert(0, f"{parts[2]}/{parts[1]}/{parts[0]}")
                else:
                    self.entry_data.insert(0, dt)
            except Exception:
                self.entry_data.insert(0, self._dados["data"])
            
        btn_calendario = ctk.CTkButton(
            frame_data, text="📅", width=40, height=35,
            fg_color="#008a4f", hover_color="#006237",
            command=self._abrir_calendario
        )
        btn_calendario.pack(side="left", padx=(10, 0))

        frame_btn = ctk.CTkFrame(right_frame, fg_color="transparent")
        frame_btn.pack(fill="x", side="bottom", pady=20)
        
        btn_salvar = ctk.CTkButton(
            frame_btn, text="Confirmar", width=180, height=40,
            fg_color="#008a4f", hover_color="#006237", font=ctk.CTkFont("Segoe UI", 13, "bold"),
            command=self._salvar
        )
        btn_salvar.pack(side="left")

        btn_cancelar = ctk.CTkButton(
            frame_btn, text="Cancelar", width=180, height=40,
            fg_color="#e74c3c", hover_color="#c0392b", font=ctk.CTkFont("Segoe UI", 13, "bold"),
            command=self._cancelar
        )
        btn_cancelar.pack(side="right")
        
        self.protocol("WM_DELETE_WINDOW", self._cancelar)
        self.bind("<Return>", lambda e: self._salvar())

    def _render_pdf(self):
        import fitz
        try:
            if not self.doc:
                self.doc = fitz.open(self.caminho_arquivo)
                self.page = self.doc.load_page(0)
            
            from PIL import Image
            mat = fitz.Matrix(1.5, 1.5)
            pix = self.page.get_pixmap(matrix=mat)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(pix.width//1.5, pix.height//1.5))
            self.lbl_pdf.configure(image=ctk_img, text="")
        except Exception as e:
            self.lbl_pdf.configure(text=f"Erro ao carregar PDF:\n{e}")

    def _abrir_calendario(self):
        try:
            import tkinter as tk
            from tkcalendar import Calendar
            
            top = tk.Toplevel(self)
            top.title("Calendário")
            top.resizable(False, False)
            top.transient(self)
            top.grab_set()
            
            self.update_idletasks()
            x = self.winfo_rootx() + (self.winfo_width() // 2) - 125
            y = self.winfo_rooty() + (self.winfo_height() // 2) - 125
            top.geometry(f"+{x}+{y}")
            
            cal = Calendar(top, selectmode="day", date_pattern="dd/mm/yyyy",
                           background="#008a4f", foreground="white", borderwidth=2)
            cal.pack(pady=20, expand=True, fill="both")
            
            def _selecionar():
                data_sel = cal.get_date()
                self.entry_data.delete(0, "end")
                self.entry_data.insert(0, data_sel)
                top.grab_release()
                top.destroy()
                
            tk.Button(top, text="Confirmar", command=_selecionar, bg="#008a4f", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=10)
        except Exception as e:
            print("Erro ao abrir calendário:", e)

    def _salvar(self):
        self._dados["colaborador"] = self.entry_nome.get()
        self._dados["data"] = self.entry_data.get()
            
        self._retorno.put(self._dados)
        
        if self.doc:
            self.doc.close()
            
        self.grab_release()
        if hasattr(self, "_ao_fechar") and self._ao_fechar: self._ao_fechar()
        self.destroy()

    def _cancelar(self):
        self._retorno.put(None)
        
        if self.doc:
            self.doc.close()
            
        self.grab_release()
        if hasattr(self, "_ao_fechar") and self._ao_fechar: self._ao_fechar()
        self.destroy()


class CorrecaoManualWindow(ctk.CTkToplevel):
    def __init__(self, parent, caminho_arquivo: str, dados_extraidos: dict, cfg: dict, fila_retorno, ao_fechar=None):
        super().__init__(parent)
        self._ao_fechar = ao_fechar
        self.title("Correção Manual - LeitorPDF")
        # Janela maior para suportar proporção A4 e zoom
        self.geometry("1100x700")
        self.resizable(True, True)
        self.minsize(900, 600)
        
        self.transient(parent)
        self.grab_set()

        self._retorno = fila_retorno
        self._cfg = cfg
        self._dados = dados_extraidos.copy()
        
        self.caminho_arquivo = caminho_arquivo
        self.doc = None
        self.page = None
        
        self.update_idletasks()
        w, h = 1100, 700
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        # Main Layout: 2 Columns
        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Left Column: PDF Viewer (Scrollable)
        self.left_frame = ctk.CTkScrollableFrame(main_frame, width=600, fg_color="#e0e0e0", corner_radius=10)
        self.left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        
        self.lbl_pdf = ctk.CTkLabel(self.left_frame, text="Carregando PDF...")
        self.lbl_pdf.pack(expand=True, fill="both", padx=5, pady=5)
        
        # Carregar PDF pela primeira vez (after 100ms pra n travar UI)
        self.after(100, self._render_pdf)

        # Right Column: Form
        right_frame = ctk.CTkFrame(main_frame, width=400, fg_color="transparent")
        right_frame.pack(side="right", fill="y", padx=10)
        
        nome_arq = Path(caminho_arquivo).name
        ctk.CTkLabel(right_frame, text="⚠️ Dados Incompletos", font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color="#e67e22").pack(pady=(10,5))
        
        lbl_nome = ctk.CTkLabel(right_frame, text=f"Arquivo: {nome_arq}", font=ctk.CTkFont("Segoe UI", 12), text_color="#7f8c8d", wraplength=380)
        lbl_nome.pack(pady=(0,20))

        frame_form = ctk.CTkFrame(right_frame, fg_color="transparent")
        frame_form.pack(fill="x")

        ctk.CTkLabel(frame_form, text="Código do Pedido:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        self.entry_codigo = ctk.CTkEntry(frame_form, width=380, height=35)
        self.entry_codigo.pack(pady=(0, 15))
        if self._dados.get("codigo_pedido"):
            self.entry_codigo.insert(0, self._dados["codigo_pedido"])

        ctk.CTkLabel(frame_form, text="Setor:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        
        abrevs = self._cfg.get("abreviacoes_setor", {})
        opcoes_setor = sorted([k.upper() for k in abrevs.keys()])
        if not opcoes_setor:
            opcoes_setor = ["(Nenhum setor configurado)"]

        self.combo_setor = ctk.CTkOptionMenu(
            frame_form, 
            values=opcoes_setor, 
            width=380, 
            height=35,
            fg_color="#008a4f", 
            button_color="#006237", 
            button_hover_color="#004a29"
        )
        self.combo_setor.pack(pady=(0, 15))
        
        setor_atual = self._dados.get("setor", "")
        if setor_atual and setor_atual.upper() in opcoes_setor:
            self.combo_setor.set(setor_atual.upper())
        else:
            self.combo_setor.set(opcoes_setor[0] if opcoes_setor else "")

        ctk.CTkLabel(frame_form, text="Data do Pedido:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        
        frame_data = ctk.CTkFrame(frame_form, fg_color="transparent")
        frame_data.pack(fill="x", pady=(0, 20))
        
        self.entry_data = ctk.CTkEntry(frame_data, width=330, height=35, placeholder_text="DD/MM/AAAA")
        self.entry_data.pack(side="left")
        if self._dados.get("data"):
            self.entry_data.insert(0, str(self._dados["data"]))
            
        btn_calendario = ctk.CTkButton(
            frame_data, text="📅", width=40, height=35,
            fg_color="#008a4f", hover_color="#006237",
            command=self._abrir_calendario
        )
        btn_calendario.pack(side="left", padx=(10, 0))

        frame_btn = ctk.CTkFrame(right_frame, fg_color="transparent")
        frame_btn.pack(fill="x", side="bottom", pady=20)
        
        btn_salvar = ctk.CTkButton(
            frame_btn, text="Adicionar", width=180, height=40,
            fg_color="#008a4f", hover_color="#006237", font=ctk.CTkFont("Segoe UI", 13, "bold"),
            command=self._salvar
        )
        btn_salvar.pack(side="left")

        btn_cancelar = ctk.CTkButton(
            frame_btn, text="Cancelar (Erro)", width=180, height=40,
            fg_color="#e74c3c", hover_color="#c0392b", font=ctk.CTkFont("Segoe UI", 13, "bold"),
            command=self._cancelar
        )
        btn_cancelar.pack(side="right")
        
        self.protocol("WM_DELETE_WINDOW", self._cancelar)
        self.bind("<Return>", lambda e: self._salvar())

    def _render_pdf(self):
        import fitz
        try:
            if not self.doc:
                self.doc = fitz.open(self.caminho_arquivo)
                self.page = self.doc.load_page(0)
            
            from PIL import Image
            mat = fitz.Matrix(1.5, 1.5)
            pix = self.page.get_pixmap(matrix=mat)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(pix.width//1.5, pix.height//1.5))
            self.lbl_pdf.configure(image=ctk_img, text="")
        except Exception as e:
            self.lbl_pdf.configure(text=f"Erro ao carregar PDF:\n{e}")

    def _abrir_calendario(self):
        try:
            import tkinter as tk
            from tkcalendar import Calendar
            
            top = tk.Toplevel(self)
            top.title("Calendário")
            top.resizable(False, False)
            top.transient(self)
            top.grab_set()
            
            self.update_idletasks()
            x = self.winfo_rootx() + (self.winfo_width() // 2) - 125
            y = self.winfo_rooty() + (self.winfo_height() // 2) - 125
            top.geometry(f"+{x}+{y}")
            
            cal = Calendar(top, selectmode='day', date_pattern='dd/mm/yyyy',
                           background='#008a4f', foreground='white', borderwidth=2)
            cal.pack(pady=20, expand=True, fill="both")
            
            def _selecionar():
                data_sel = cal.get_date()
                self.entry_data.delete(0, "end")
                self.entry_data.insert(0, data_sel)
                top.grab_release()
                top.destroy()
                
            tk.Button(top, text="Confirmar", command=_selecionar, bg="#008a4f", fg="white", font=("Segoe UI", 10, "bold")).pack(pady=10)
        except Exception as e:
            print("Erro ao abrir calendário:", e)

    def _salvar(self):
        self._dados["codigo_pedido"] = self.entry_codigo.get()
        self._dados["setor"] = self.combo_setor.get()
        self._dados["data"] = self.entry_data.get()
            
        self._retorno.put(self._dados)
        
        # Fecha documento pra liberar arquivo
        if self.doc:
            self.doc.close()
            
        self.grab_release()
        if hasattr(self, '_ao_fechar') and self._ao_fechar: self._ao_fechar()
        self.destroy()

    def _cancelar(self):
        self._retorno.put(None)
        
        if self.doc:
            self.doc.close()
            
        self.grab_release()
        if hasattr(self, '_ao_fechar') and self._ao_fechar: self._ao_fechar()
        self.destroy()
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
        self._processar_fila_dialogos()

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
                cache_dir = BASE_DIR / "cache"
                cache_dir.mkdir(exist_ok=True)
                logo_path = cache_dir / "logo.png"
                
                if not logo_path.exists():
                    url_logo = "https://www.unimedvr.com.br/litoral/img/logo-nova.png" 
                    resposta = requests.get(url_logo, timeout=5)
                    with open(logo_path, "wb") as f:
                        f.write(resposta.content)
                        
                raw_img = Image.open(logo_path)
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
            base_dir = BASE_DIR
        else:
            base_dir = BASE_DIR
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
            base_dir = BASE_DIR
        else:
            base_dir = BASE_DIR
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

    def _verificar_trava(self, caminho: str) -> bool:
        """Testa se o arquivo esta sendo escrito pelo scanner."""
        if not Path(caminho).exists():
            return False
        max_tentativas = 5
        for _ in range(max_tentativas):
            try:
                # Tenta abrir para append (exclusivo)
                with open(caminho, 'a'):
                    pass
                return True
            except PermissionError:
                time.sleep(1)
            except Exception:
                # Outro erro (arquivo nao existe, etc), deixa o fluxo normal capturar
                return True
        return False

    def _processar_arquivo_sincrono(self, caminho: str, fila_dialog: queue.Queue):
        if not self._verificar_trava(caminho):
            _fila_log.put({"tipo": "log", "msg": f"⏳ Arquivo bloqueado pelo scanner (aguardando...): {Path(caminho).name}", "nivel": "WARNING"})
            return
            
        _fila_log.put({"tipo": "log", "msg": f"🔍 Extraindo: {Path(caminho).name}", "nivel": "INFO"})
        try:
            dados = extrair_dados_pdf(
                caminho,
                padroes=self._cfg.get("padroes", {}),
                idioma=self._cfg.get("idioma_ocr", "por+eng"),
                dpi=self._cfg.get("dpi_ocr", 400),
            )
            
            # Intervenção Manual
            if dados.get("setor") == "ETIQUETAGEM":
                _fila_log.put({"tipo": "pedir_colaborador", "arquivo": caminho, "dados": dados, "fila": fila_dialog})
                resp = fila_dialog.get() # Bloqueia até a UI responder
                if resp: 
                    dados.update(resp)
                else:
                    raise ValueError("Etiquetagem cancelada pelo usuário.")
            else:
                campos_req = {"setor": "Setor", "codigo_pedido": "Código do Pedido", "data": "Data"}
                faltando = [k for k in campos_req.keys() if not dados.get(k)]
                if faltando:
                    _fila_log.put({"tipo": "pedir_correcao_manual", "arquivo": caminho, "dados": dados, "fila": fila_dialog})
                    try:
                        resp = fila_dialog.get(timeout=300)  # timeout de 5 minutos
                    except queue.Empty:
                        # Janela fechou sem resposta (crash ou timeout) → trata como cancelado
                        resp = None
                    if resp:
                        dados.update(resp)
                    else:
                        raise ValueError("Correção manual cancelada pelo usuário.")
            
            resultado = organizar_arquivo(caminho, dados, self._cfg)

            if resultado["sucesso"]:
                with _lock_contadores:
                    self._contadores["sucesso"] += 1
                    self._contadores["total"] += 1
                _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "SUCESSO"})
                self._notificar(f"✓ {resultado.get('nome_final','')}", resultado.get("setor", ""))
            else:
                with _lock_contadores:
                    self._contadores["erro"] += 1
                    self._contadores["total"] += 1
                _fila_log.put({"tipo": "log", "msg": resultado["mensagem"], "nivel": "WARNING"})

            _fila_log.put({"tipo": "contadores", "dados": self._contadores.copy()})

        except Exception as exc:
            _fila_log.put({"tipo": "log", "msg": f"❌ Erro: {exc}", "nivel": "ERROR"})
            with _lock_contadores:
                self._contadores["erro"] += 1
                self._contadores["total"] += 1
            
            try:
                import shutil
                from file_organizer import _nome_unico
                p_erros_cfg = self._cfg.get("pasta_erros", "")
                if not p_erros_cfg:
                    p_erros = Path(self._cfg.get("pasta_comprovantes", "")) / "Erros"
                else:
                    p_erros = Path(p_erros_cfg)
                p_erros.mkdir(parents=True, exist_ok=True)
                destino = _nome_unico(p_erros / f"ERRO_{Path(caminho).name}")
                shutil.move(caminho, destino)
            except Exception:
                pass

    def _processar_pdf_em_background(self, caminho: str):
        q = queue.Queue()
        threading.Thread(target=self._processar_arquivo_sincrono, args=(caminho, q), daemon=True).start()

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
        
        def _worker():
            try:
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                    def task(arquivo):
                        if not arquivo.exists(): return
                        self._log_gui(f"Processando lote: {arquivo.name}", "info")
                        q = queue.Queue()
                        self._processar_arquivo_sincrono(str(arquivo), q)
                        
                    list(executor.map(task, arquivos))
                    
                self._log_gui("✅ Lote Concluído!", "sucesso")
            finally:
                self.after(0, lambda: self._btn_batch.configure(state="normal"))
            
        threading.Thread(target=_worker, daemon=True).start()

    def _log_gui(self, msg: str, nivel: str = "info"):
        _fila_log.put({"tipo": "log", "msg": msg, "nivel": nivel.upper()})


    def _processar_fila_dialogos(self):
        if not getattr(self, "_dialog_aberto", False):
            try:
                item = _fila_dialogos.get_nowait()
                self._dialog_aberto = True
                arquivo = item["arquivo"]
                dados = item.get("dados", {})
                fila_resp = item["fila"]
                def _fechou(): self._dialog_aberto = False
                
                if item.get("tipo") == "pedir_colaborador":
                    EtiquetagemWindow(self, arquivo, dados, self._cfg, fila_resp, ao_fechar=_fechou)
                else:
                    CorrecaoManualWindow(self, arquivo, dados, self._cfg, fila_resp, ao_fechar=_fechou)
            except queue.Empty:
                pass
        self.after(200, self._processar_fila_dialogos)

    def _atualizar_fila_periodicamente(self):
        CORES = {"SUCESSO": C_PRIMARY, "INFO": C_TEXT_MUTED, "WARNING": "#e67e22", "ERROR": "#e74c3c"}
        try:
            while True:
                item = _fila_log.get_nowait()
                if item.get("tipo") == "contadores":
                    c = item["dados"]
                    self._card_sucesso.configure(text=str(c["sucesso"]))
                    self._card_erro.configure(text=str(c["erro"]))
                elif item.get("tipo") in ("pedir_colaborador", "pedir_correcao_manual"):
                    _fila_dialogos.put(item)
                elif item.get("tipo") == "log":
                    msg = item.get("msg", "")
                    nivel = item.get("nivel", "INFO").upper()
                    cor = CORES.get(nivel, CORES["INFO"])
                    hora = datetime.now().strftime("%H:%M:%S")
                    linha = f"[{hora}] {msg}\n"

                    self._log_box.configure(state="normal")
                    # Limitar a 500 linhas para evitar lentidão em lotes grandes
                    num_linhas = int(self._log_box.index("end-1c").split(".")[0])
                    if num_linhas > 500:
                        self._log_box.delete("1.0", "51.0")  # Remove 50 linhas antigas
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
