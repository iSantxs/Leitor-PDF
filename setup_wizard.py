"""
Wizard de primeiro uso — coleta as configurações iniciais em etapas simples.
Exibido automaticamente quando config.json não existe ou está incompleto.
"""

import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk
from pathlib import Path
from config_manager import carregar_config, salvar_config, resource_path




class SetupWizard(ctk.CTkToplevel):
    """Janela de configuração inicial em 3 etapas."""

    ETAPAS = 3

    def __init__(self, parent, ao_concluir=None):
        super().__init__(parent)
        self.ao_concluir = ao_concluir
        self.config_dados = carregar_config()
        self._etapa_atual = 0

        # Janela
        self.title("Configuração Inicial — Leitor de PDF")
        self.geometry("620x600")
        self.resizable(False, False)
        self.grab_set()
        self._centralizar()
        self.configure(fg_color="#f4f7f6")
        try:
            self.after(200, lambda: self.iconbitmap(resource_path("logo.ico")))
        except Exception:
            pass

        # Variáveis de formulário
        self._pasta_entrada = tk.StringVar(value=self.config_dados.get("pasta_entrada", ""))
        self._pasta_comprovantes = tk.StringVar(value=self.config_dados.get("pasta_comprovantes", ""))
        self._pasta_erros = tk.StringVar(value=self.config_dados.get("pasta_erros", ""))

        self._construir_ui()
        self._mostrar_etapa(0)

    # ------------------------------------------------------------------
    # UI principal
    # ------------------------------------------------------------------

    def _construir_ui(self):
        # Header com título e indicador de progresso
        self._frame_header = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, height=80)
        self._frame_header.pack(fill="x")
        self._frame_header.pack_propagate(False)

        ctk.CTkLabel(
            self._frame_header,
            text="⚙  Configuração Inicial",
            font=ctk.CTkFont("Segoe UI", 20, "bold"),
            text_color="#008a4f",
        ).pack(side="left", padx=24, pady=20)

        # Indicador de etapa (direita do header)
        self._lbl_etapa = ctk.CTkLabel(
            self._frame_header,
            text="",
            font=ctk.CTkFont("Segoe UI", 13),
            text_color="#777777",
        )
        self._lbl_etapa.pack(side="right", padx=24)

        # Barra de progresso
        self._progresso = ctk.CTkProgressBar(self, height=4, fg_color="#e0e0e0", progress_color="#008a4f")
        self._progresso.pack(fill="x")
        self._progresso.set(0)

        # Botões de navegação (Empacotar PRIMEIRO para garantir espaço no fundo)
        self._frame_nav = ctk.CTkFrame(self, fg_color="#ffffff", corner_radius=0, height=64)
        self._frame_nav.pack(fill="x", side="bottom")
        self._frame_nav.pack_propagate(False)

        # Área de conteúdo da etapa atual (Empacotar POR ÚLTIMO com expand=True)
        self._frame_conteudo = ctk.CTkFrame(self, fg_color="transparent")
        self._frame_conteudo.pack(fill="both", expand=True, padx=30, pady=20)

        self._btn_voltar = ctk.CTkButton(
            self._frame_nav, text="← Voltar", width=120,
            fg_color="#e0e0e0", hover_color="#c8c8c8", text_color="#333333",
            command=self._voltar,
        )
        self._btn_voltar.pack(side="left", padx=20, pady=14)

        self._btn_avancar = ctk.CTkButton(
            self._frame_nav, text="Avançar →", width=140,
            fg_color="#008a4f", hover_color="#006237", text_color="#ffffff",
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            command=self._avancar,
        )
        self._btn_avancar.pack(side="right", padx=20, pady=14)

    # ------------------------------------------------------------------
    # Navegação entre etapas
    # ------------------------------------------------------------------

    def _mostrar_etapa(self, etapa: int):
        for w in self._frame_conteudo.winfo_children():
            w.destroy()

        self._etapa_atual = etapa
        self._lbl_etapa.configure(text=f"Etapa {etapa + 1} de {self.ETAPAS}")
        self._progresso.set((etapa + 1) / self.ETAPAS)
        self._btn_voltar.configure(state="normal" if etapa > 0 else "disabled")

        if etapa == 0:
            self._etapa_boas_vindas()
            self._btn_avancar.configure(text="Começar →", width=140)
        elif etapa == 1:
            self._etapa_pasta_entrada()
            self._btn_avancar.configure(text="Avançar →", width=140)
        elif etapa == 2:
            self._etapa_pasta_saida()
            self._btn_avancar.configure(text="✓  Salvar e Começar", width=180)

    def _avancar(self):
        if self._etapa_atual == 1 and not self._validar_etapa1():
            return
        if self._etapa_atual == 2 and not self._validar_etapa2():
            return

        if self._etapa_atual >= self.ETAPAS - 1:
            self._salvar_e_fechar()
        else:
            self._mostrar_etapa(self._etapa_atual + 1)

    def _voltar(self):
        if self._etapa_atual > 0:
            self._mostrar_etapa(self._etapa_atual - 1)

    # ------------------------------------------------------------------
    # Etapas de conteúdo
    # ------------------------------------------------------------------

    def _etapa_boas_vindas(self):
        ctk.CTkLabel(
            self._frame_conteudo,
            text="Bem-vindo ao Leitor de PDF! 👋",
            font=ctk.CTkFont("Segoe UI", 18, "bold"),
            text_color="#008a4f",
        ).pack(anchor="w", pady=(10, 6))

        ctk.CTkLabel(
            self._frame_conteudo,
            text=(
                "Este assistente irá configurar o programa em 2 passos simples.\n\n"
                "O que o programa faz:\n\n"
                "  📥  Monitora a pasta onde o scanner salva os PDFs\n\n"
                "  🔍  Lê o comprovante automaticamente via OCR\n\n"
                "  📂  Renomeia e move para a pasta correta do setor\n\n"
                "  🔔  Te avisa quando um arquivo é processado"
            ),
            font=ctk.CTkFont("Segoe UI", 13),
            text_color="#333333",
            justify="left",
        ).pack(anchor="w", pady=(0, 10))

        ctk.CTkLabel(
            self._frame_conteudo,
            text="💡  Você poderá alterar qualquer configuração depois pelo menu Configurações.",
            font=ctk.CTkFont("Segoe UI", 12),
            text_color="#008a4f",
            justify="left",
        ).pack(anchor="w")

    def _etapa_pasta_entrada(self):
        ctk.CTkLabel(
            self._frame_conteudo,
            text="📥  Pasta de Entrada do Scanner",
            font=ctk.CTkFont("Segoe UI", 17, "bold"),
            text_color="#008a4f",
        ).pack(anchor="w", pady=(10, 4))

        ctk.CTkLabel(
            self._frame_conteudo,
            text="Selecione a pasta onde a impressora/scanner salva os PDFs automaticamente.",
            font=ctk.CTkFont("Segoe UI", 13),
            text_color="#777777",
            wraplength=540,
            justify="left",
        ).pack(anchor="w", pady=(0, 20))

        self._campo_pasta(self._frame_conteudo, "Pasta de Entrada:", self._pasta_entrada, "entrada")

    def _etapa_pasta_saida(self):
        ctk.CTkLabel(
            self._frame_conteudo,
            text="📂  Pasta de Comprovantes",
            font=ctk.CTkFont("Segoe UI", 17, "bold"),
            text_color="#008a4f",
        ).pack(anchor="w", pady=(10, 4))

        ctk.CTkLabel(
            self._frame_conteudo,
            text=(
                "Selecione a pasta raiz onde ficam as subpastas de cada setor.\n"
                "Exemplo: C:\\Comprovantes  (onde existem subpastas como TI, RH, etc.)"
            ),
            font=ctk.CTkFont("Segoe UI", 13),
            text_color="#777777",
            wraplength=540,
            justify="left",
        ).pack(anchor="w", pady=(0, 20))

        self._campo_pasta(self._frame_conteudo, "Pasta de Comprovantes:", self._pasta_comprovantes, "comprovantes")

        ctk.CTkLabel(
            self._frame_conteudo,
            text="\n📁  Pasta para arquivos não identificados (opcional)",
            font=ctk.CTkFont("Segoe UI", 14, "bold"),
            text_color="#008a4f",
        ).pack(anchor="w", pady=(10, 2))

        ctk.CTkLabel(
            self._frame_conteudo,
            text="Se vazio, será criada uma subpasta '__nao_identificados' automaticamente.",
            font=ctk.CTkFont("Segoe UI", 12),
            text_color="#777777",
        ).pack(anchor="w", pady=(0, 8))

        self._campo_pasta(self._frame_conteudo, "Pasta de Erros:", self._pasta_erros, "erros", obrigatorio=False)

    # ------------------------------------------------------------------
    # Widget reutilizável: campo de pasta
    # ------------------------------------------------------------------

    def _campo_pasta(self, parent, label: str, variavel: tk.StringVar, tipo: str, obrigatorio=True):
        ctk.CTkLabel(
            parent,
            text=label + (" *" if obrigatorio else ""),
            font=ctk.CTkFont("Segoe UI", 13, "bold"),
            text_color="#333333",
        ).pack(anchor="w")

        frame_linha = ctk.CTkFrame(parent, fg_color="transparent")
        frame_linha.pack(fill="x", pady=(4, 12))

        entry = ctk.CTkEntry(
            frame_linha,
            textvariable=variavel,
            height=38,
            font=ctk.CTkFont("Segoe UI", 12),
            fg_color="#f4f7f6",
            border_color="#e0e0e0",
            text_color="#333333",
            placeholder_text="Clique em Procurar...",
        )
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            frame_linha,
            text="Procurar",
            width=90,
            height=38,
            fg_color="#008a4f",
            hover_color="#006237",
            text_color="#ffffff",
            command=lambda v=variavel: self._escolher_pasta(v),
        ).pack(side="right")

    def _escolher_pasta(self, variavel: tk.StringVar):
        self.grab_release()
        pasta = filedialog.askdirectory(title="Selecionar pasta", parent=self)
        self.grab_set()
        if pasta:
            variavel.set(pasta)

    # ------------------------------------------------------------------
    # Validação e salvamento
    # ------------------------------------------------------------------

    def _validar_etapa1(self) -> bool:
        p = self._pasta_entrada.get().strip()
        if not p:
            messagebox.showwarning("Campo obrigatório", "Selecione a pasta de entrada do scanner.", parent=self)
            return False
        if not Path(p).is_dir():
            messagebox.showerror("Pasta inválida", f"A pasta não existe:\n{p}", parent=self)
            return False
        return True

    def _validar_etapa2(self) -> bool:
        p = self._pasta_comprovantes.get().strip()
        if not p:
            messagebox.showwarning("Campo obrigatório", "Selecione a pasta de comprovantes.", parent=self)
            return False
        if not Path(p).is_dir():
            messagebox.showerror("Pasta inválida", f"A pasta não existe:\n{p}", parent=self)
            return False
        return True

    def _salvar_e_fechar(self):
        self.config_dados["pasta_entrada"] = self._pasta_entrada.get().strip()
        self.config_dados["pasta_comprovantes"] = self._pasta_comprovantes.get().strip()
        self.config_dados["pasta_erros"] = self._pasta_erros.get().strip()
        self.config_dados["configurado"] = True
        if "apagar_apos_escanear" not in self.config_dados:
            self.config_dados["apagar_apos_escanear"] = True
        if "organizar_por_data" not in self.config_dados:
            self.config_dados["organizar_por_data"] = True
        salvar_config(self.config_dados)

        self.destroy()
        if self.ao_concluir:
            self.ao_concluir(self.config_dados)

    # ------------------------------------------------------------------

    def _centralizar(self):
        self.update_idletasks()
        w, h = 620, 600
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
