"""
Janela de Configurações — acessível a qualquer momento pelo menu principal.
Permite alterar pastas, padrões de OCR e preferências.
"""

import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from config_manager import carregar_config, salvar_config, resource_path

# Cores do Light Theme
C_BG = "#f4f7f6"
C_SURFACE = "#ffffff"
C_PRIMARY = "#008a4f"
C_PRIMARY_HOVER = "#006237"
C_TEXT = "#333333"
C_TEXT_MUTED = "#777777"




class SettingsWindow(ctk.CTkToplevel):
    """Diálogo de configurações com abas."""

    def __init__(self, parent, ao_salvar=None):
        super().__init__(parent)
        self.ao_salvar = ao_salvar
        self._cfg = carregar_config()

        self.title("Configurações — Leitor de PDF")
        self.geometry("700x600")
        self.resizable(False, False)
        self.grab_set()
        self._centralizar()
        try:
            self.after(200, lambda: self.iconbitmap(resource_path("logo.ico")))
        except Exception:
            pass
        self.configure(fg_color=C_BG)

        # Variáveis
        self._v_entrada    = tk.StringVar(value=self._cfg.get("pasta_entrada", ""))
        self._v_saida      = tk.StringVar(value=self._cfg.get("pasta_comprovantes", ""))
        self._v_erros      = tk.StringVar(value=self._cfg.get("pasta_erros", ""))
        self._v_etiq       = tk.StringVar(value=self._cfg.get("pasta_etiquetagem", ""))
        self._v_formato    = tk.StringVar(value=self._cfg.get("formato_nome_arquivo", "{pedido} {setor} {data}"))
        self._v_dpi        = tk.StringVar(value=str(self._cfg.get("dpi_ocr", 400)))
        self._v_idioma     = tk.StringVar(value=self._cfg.get("idioma_ocr", "por+eng"))
        self._v_notif      = tk.BooleanVar(value=self._cfg.get("notificacoes", True))
        self._v_autostart  = tk.BooleanVar(value=self._cfg.get("iniciar_monitorando", False))
        self._v_tess_cmd   = tk.StringVar(value=self._cfg.get("tesseract_cmd", ""))
        self._v_apagar_apos_escanear = tk.BooleanVar(value=self._cfg.get("apagar_apos_escanear", True))
        self._v_org_data   = tk.BooleanVar(value=self._cfg.get("organizar_por_data", True))

        # Padrões OCR como texto editável
        def _lista_para_texto(lista): return "\n".join(lista)
        self._v_padroes_pedido = tk.StringVar(value=_lista_para_texto(
            self._cfg["padroes"].get("codigo_pedido", [])))
        self._v_padroes_setor  = tk.StringVar(value=_lista_para_texto(
            self._cfg["padroes"].get("setor", [])))
        self._v_padroes_data   = tk.StringVar(value=_lista_para_texto(
            self._cfg.get("padroes", {}).get("data", [])))
        self._v_colaboradores  = tk.StringVar(value=_lista_para_texto(
            self._cfg.get("colaboradores_etiquetagem", ["Nathan Barbosa", "Ithalo Dias", "Alex Junior", "Luigi Ribeiro", "Dimitri Reis"])))

        # Abreviações de setor como texto editável
        def _abrev_para_texto(dic): return "\n".join(f"{k}={v}" for k, v in dic.items())
        self._v_abreviacoes = tk.StringVar(value=_abrev_para_texto(
            self._cfg.get("abreviacoes_setor", {})))

        self._construir_ui()

    def _construir_ui(self):
        hdr = ctk.CTkFrame(self, fg_color=C_PRIMARY, corner_radius=0, height=64)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        ctk.CTkLabel(hdr, text="⚙  Configurações",
                     font=ctk.CTkFont("Segoe UI", 18, "bold"),
                     text_color=C_SURFACE).pack(side="left", padx=24, pady=16)

        self._abas = ctk.CTkTabview(self, fg_color=C_SURFACE,
                                     segmented_button_fg_color=C_BG,
                                     segmented_button_selected_color=C_PRIMARY,
                                     segmented_button_selected_hover_color=C_PRIMARY_HOVER,
                                     segmented_button_unselected_color=C_BG,
                                     text_color=C_TEXT)
        self._abas.pack(fill="both", expand=True, padx=20, pady=10)

        self._abas.add("📁 Pastas")
        self._abas.add("🔍 Padrões OCR")
        self._abas.add("🏷️ Etiquetagem")
        self._abas.add("🔧 Avançado")

        self._aba_pastas(self._abas.tab("📁 Pastas"))
        self._aba_padroes(self._abas.tab("🔍 Padrões OCR"))
        self._aba_etiquetagem(self._abas.tab("🏷️ Etiquetagem"))
        self._aba_avancado(self._abas.tab("🔧 Avançado"))

        rodape = ctk.CTkFrame(self, fg_color="transparent", height=60)
        rodape.pack(fill="x", side="bottom", padx=20, pady=(0, 10))
        rodape.pack_propagate(False)

        ctk.CTkButton(rodape, text="Cancelar", width=120,
                      fg_color="#e0e0e0", hover_color="#c8c8c8", text_color=C_TEXT,
                      command=self.destroy).pack(side="left", pady=12)

        ctk.CTkButton(rodape, text="✓ Salvar Configurações", width=200,
                      fg_color=C_PRIMARY, hover_color=C_PRIMARY_HOVER, text_color=C_SURFACE,
                      font=ctk.CTkFont("Segoe UI", 13, "bold"),
                      command=self._salvar).pack(side="right", pady=12)

    def _aba_pastas(self, parent):
        p = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        p.pack(fill="both", expand=True, padx=16, pady=12)

        self._campo_pasta_cfg(p, "📥 Pasta de Entrada (Scanner):", self._v_entrada,
            "Pasta onde a impressora/scanner salva os PDFs.")
        self._campo_pasta_cfg(p, "📂 Pasta de Comprovantes (Raiz):", self._v_saida,
            "Raiz onde ficam as subpastas de cada setor.")
        self._campo_pasta_cfg(p, "🏷️ Pasta de Etiquetagens:", self._v_etiq,
            "Raiz onde os PDFs de Etiquetagem serão salvos.")
        self._campo_pasta_cfg(p, "⚠ Pasta de Arquivos com Erro:", self._v_erros,
            "Onde irão PDFs que não puderam ser identificados.\nVazio = subpasta 'Erros' automática.")

        ctk.CTkSwitch(p, text="🗑 Apagar PDF original após organizar com sucesso",
                      variable=self._v_apagar_apos_escanear,
                      progress_color=C_PRIMARY,
                      text_color=C_TEXT,
                      font=ctk.CTkFont("Segoe UI", 13)).pack(anchor="w", pady=(20, 4))
                      
        ctk.CTkSwitch(p, text="📅 Organizar pastas por Ano e Mês (Ex: 2026/Julho/Setor/)",
                      variable=self._v_org_data,
                      progress_color=C_PRIMARY,
                      text_color=C_TEXT,
                      font=ctk.CTkFont("Segoe UI", 13)).pack(anchor="w", pady=(20, 4))

    def _aba_padroes(self, parent):
        p = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        p.pack(fill="both", expand=True, padx=16, pady=12)

        ctk.CTkLabel(p,
            text=(
                "ℹ Liste os rótulos que aparecem ANTES de cada dado no comprovante.\n"
                "Um rótulo por linha. O programa testará cada um até encontrar o valor."
            ),
            font=ctk.CTkFont("Segoe UI", 12),
            text_color=C_TEXT_MUTED,
            justify="left",
            wraplength=580,
        ).pack(anchor="w", pady=(0, 12))

        self._campo_textbox(p, "🔢 Rótulos do Código do Pedido:", self._v_padroes_pedido,
            'Exemplo:\nPedido:\nNº Pedido:\nCod. Pedido:')
        self._campo_textbox(p, "🏢 Rótulos do Setor:", self._v_padroes_setor,
            'Exemplo:\nSetor:\nDepartamento:')
        self._campo_textbox(p, "📅 Rótulos da Data:", self._v_padroes_data,
            'Exemplo:\nData:\nData do Pedido:')
            
        self._campo_textbox(p, "🔄 Abreviações de Setores (Original=Abreviado):", self._v_abreviacoes,
            'Exemplo:\nunidade de internacao=UI\ntomografia litoral=TOMO')

    def _aba_etiquetagem(self, parent):
        p = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        p.pack(fill="both", expand=True, padx=16, pady=12)

        self._campo_textbox(p, "👥 Colaboradores (um por linha):", self._v_colaboradores,
            'Exemplo:\nNathan Barbosa\nIthalo Dias\nAlex Junior')

    def _aba_avancado(self, parent):
        p = ctk.CTkScrollableFrame(parent, fg_color="transparent")
        p.pack(fill="both", expand=True, padx=16, pady=12)

        self._campo_arquivo_cfg(p, "⚙ Caminho do Tesseract (tesseract.exe):", self._v_tess_cmd,
            "Caminho absoluto se o tesseract estiver em uma pasta restrita.")

        # Formato do nome
        ctk.CTkLabel(p, text="📝 Formato do nome do arquivo:",
                     font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w", pady=(10, 0))
        ctk.CTkEntry(p, textvariable=self._v_formato, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(fill="x", pady=(4, 16))

        # DPI e Idioma
        linha2 = ctk.CTkFrame(p, fg_color="transparent")
        linha2.pack(fill="x", pady=4)
        
        col1 = ctk.CTkFrame(linha2, fg_color="transparent")
        col1.pack(side="left", expand=True, fill="x")
        ctk.CTkLabel(col1, text="🎯 DPI para OCR:", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkEntry(col1, textvariable=self._v_dpi, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(fill="x", padx=(0, 10))

        col2 = ctk.CTkFrame(linha2, fg_color="transparent")
        col2.pack(side="left", expand=True, fill="x")
        ctk.CTkLabel(col2, text="🌐 Idiomas para OCR:", font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w")
        ctk.CTkEntry(col2, textvariable=self._v_idioma, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(fill="x")

        # Toggles
        ctk.CTkSwitch(p, text="🔔 Notificações do Windows ao processar arquivo",
                      variable=self._v_notif, progress_color=C_PRIMARY, text_color=C_TEXT,
                      font=ctk.CTkFont("Segoe UI", 13)).pack(anchor="w", pady=(20, 4))

        ctk.CTkSwitch(p, text="▶ Iniciar monitoramento automaticamente ao abrir o programa",
                      variable=self._v_autostart, progress_color=C_PRIMARY, text_color=C_TEXT,
                      font=ctk.CTkFont("Segoe UI", 13)).pack(anchor="w", pady=4)

    def _campo_pasta_cfg(self, parent, label: str, variavel: tk.StringVar, descricao: str):
        ctk.CTkLabel(parent, text=label, font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w", pady=(10, 0))
        if descricao:
            ctk.CTkLabel(parent, text=descricao, font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_MUTED).pack(anchor="w")

        linha = ctk.CTkFrame(parent, fg_color="transparent")
        linha.pack(fill="x", pady=(4, 4))
        ctk.CTkEntry(linha, textvariable=variavel, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(linha, text="Procurar", width=90, height=36,
                      fg_color="#e0e0e0", hover_color="#c8c8c8", text_color=C_TEXT,
                      command=lambda v=variavel: self._escolher_pasta(v)).pack(side="right")

    def _campo_arquivo_cfg(self, parent, label: str, variavel: tk.StringVar, descricao: str):
        ctk.CTkLabel(parent, text=label, font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w", pady=(10, 0))
        if descricao:
            ctk.CTkLabel(parent, text=descricao, font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_MUTED).pack(anchor="w")

        linha = ctk.CTkFrame(parent, fg_color="transparent")
        linha.pack(fill="x", pady=(4, 4))
        ctk.CTkEntry(linha, textvariable=variavel, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(linha, text="Procurar", width=90, height=36,
                      fg_color="#e0e0e0", hover_color="#c8c8c8", text_color=C_TEXT,
                      command=lambda v=variavel: self._escolher_arquivo(v)).pack(side="right")

    def _campo_texto_cfg(self, parent, label: str, variavel: tk.StringVar, descricao: str):
        ctk.CTkLabel(parent, text=label, font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w", pady=(10, 0))
        if descricao:
            ctk.CTkLabel(parent, text=descricao, font=ctk.CTkFont("Segoe UI", 11), text_color=C_TEXT_MUTED).pack(anchor="w")
        ctk.CTkEntry(parent, textvariable=variavel, height=36,
                     fg_color=C_BG, border_color="#cccccc", text_color=C_TEXT,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(fill="x", pady=(4, 4))

    def _campo_textbox(self, parent, label: str, variavel: tk.StringVar, placeholder: str):
        ctk.CTkLabel(parent, text=label, font=ctk.CTkFont("Segoe UI", 13, "bold"), text_color=C_TEXT).pack(anchor="w", pady=(10, 2))
        tb = ctk.CTkTextbox(parent, height=80, fg_color=C_BG, border_color="#cccccc", border_width=1,
                            font=ctk.CTkFont("Segoe UI", 12), text_color=C_TEXT)
        tb.pack(fill="x", pady=(0, 4))
        tb.insert("1.0", variavel.get())
        if not hasattr(self, "_textboxes"): self._textboxes = []
        self._textboxes.append(tb)

    def _escolher_pasta(self, variavel: tk.StringVar):
        pasta = filedialog.askdirectory(title="Selecionar pasta", parent=self)
        if pasta: variavel.set(pasta)

    def _escolher_arquivo(self, variavel: tk.StringVar):
        arquivo = filedialog.askopenfilename(
            title="Selecionar executável", 
            parent=self,
            filetypes=[("Executáveis", "*.exe"), ("Todos os arquivos", "*.*")]
        )
        if arquivo: variavel.set(arquivo)

    def _salvar(self):
        textboxes = getattr(self, "_textboxes", [])
        padroes_lidos = []
        for tb in textboxes:
            conteudo = tb.get("1.0", "end").strip()
            linhas = [l.strip() for l in conteudo.splitlines() if l.strip()]
            padroes_lidos.append(linhas)

        try:
            dpi = int(self._v_dpi.get())
        except ValueError:
            messagebox.showerror("Erro", "DPI deve ser um número inteiro (ex: 300).", parent=self)
            return

        if len(padroes_lidos) >= 5:
            linhas_colab = padroes_lidos[4]
        else:
            linhas_colab = [l.strip() for l in self._v_colaboradores.get().split('\n') if l.strip()]

        self._cfg.update({
            "configurado":            True,
            "pasta_entrada":          self._v_entrada.get().strip(),
            "pasta_comprovantes":     self._v_saida.get().strip(),
            "pasta_erros":            self._v_erros.get().strip(),
            "pasta_etiquetagem":      self._v_etiq.get().strip(),
            "colaboradores_etiquetagem": linhas_colab,
            "formato_nome_arquivo":   self._v_formato.get().strip(),
            "dpi_ocr":                dpi,
            "idioma_ocr":             self._v_idioma.get().strip(),
            "notificacoes":           self._v_notif.get(),
            "iniciar_monitorando":    self._v_autostart.get(),
            "apagar_apos_escanear":   self._v_apagar_apos_escanear.get(),
            "tesseract_cmd":          self._v_tess_cmd.get().strip(),
            "organizar_por_data":     self._v_org_data.get(),
        })

        if len(padroes_lidos) >= 3:
            self._cfg["padroes"]["codigo_pedido"] = padroes_lidos[0]
            self._cfg["padroes"]["setor"]         = padroes_lidos[1]
            self._cfg["padroes"]["data"]          = padroes_lidos[2]

        if len(padroes_lidos) >= 4:
            abrev_dict = {}
            for linha in padroes_lidos[3]:
                if "=" in linha:
                    k, v = linha.split("=", 1)
                    abrev_dict[k.strip()] = v.strip()
            self._cfg["abreviacoes_setor"] = abrev_dict

        salvar_config(self._cfg)

        if self.ao_salvar:
            self.ao_salvar(self._cfg)

        messagebox.showinfo("Configurações salvas", "As configurações foram salvas com sucesso!", parent=self)
        self.destroy()

    def _centralizar(self):
        self.update_idletasks()
        w, h = 700, 600
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
