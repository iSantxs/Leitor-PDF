import re

def main():
    with open('main_window.py', 'r', encoding='utf-8') as f:
        content = f.read()

    start_idx = content.find('class CorrecaoManualWindow(ctk.CTkToplevel):')
    end_idx = content.find('\nclass MainWindow(ctk.CTk):')

    if start_idx == -1 or end_idx == -1:
        print("Could not find boundaries")
        return

    new_class = """class CorrecaoManualWindow(ctk.CTkToplevel):
    def __init__(self, parent, caminho_arquivo: str, dados_extraidos: dict, cfg: dict, fila_retorno):
        super().__init__(parent)
        self.title("Correção Manual - LeitorPDF")
        self.geometry("900x550")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()

        self._retorno = fila_retorno
        self._cfg = cfg
        self._dados = dados_extraidos.copy()
        
        self.update_idletasks()
        w, h = 900, 550
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        # Main Layout: 2 Columns
        main_frame = ctk.CTkFrame(self, fg_color="transparent")
        main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Left Column: PDF Viewer
        left_frame = ctk.CTkFrame(main_frame, width=400, fg_color="#e0e0e0", corner_radius=10)
        left_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        left_frame.pack_propagate(False)

        lbl_pdf = ctk.CTkLabel(left_frame, text="Carregando PDF...")
        lbl_pdf.pack(expand=True, fill="both", padx=5, pady=5)

        try:
            import fitz
            from PIL import Image
            doc = fitz.open(caminho_arquivo)
            page = doc.load_page(0)
            pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5))
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            
            # Create CTkImage
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(pix.width//1.5, pix.height//1.5))
            lbl_pdf.configure(image=ctk_img, text="")
        except Exception as e:
            lbl_pdf.configure(text=f"Erro ao carregar PDF:\\n{e}")

        # Right Column: Form
        right_frame = ctk.CTkFrame(main_frame, width=450, fg_color="transparent")
        right_frame.pack(side="right", fill="y", padx=10)
        
        nome_arq = Path(caminho_arquivo).name
        ctk.CTkLabel(right_frame, text="⚠️ Dados Incompletos", font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color="#e67e22").pack(pady=(10,5))
        ctk.CTkLabel(right_frame, text=f"Arquivo: {nome_arq}", font=ctk.CTkFont("Segoe UI", 12), text_color="#7f8c8d").pack(pady=(0,20))

        frame_form = ctk.CTkFrame(right_frame, fg_color="transparent")
        frame_form.pack(fill="x")

        ctk.CTkLabel(frame_form, text="Código do Pedido:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        self.entry_codigo = ctk.CTkEntry(frame_form, width=390, height=35)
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
            width=390, 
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
        
        self.entry_data = ctk.CTkEntry(frame_data, width=340, height=35, placeholder_text="DD/MM/AAAA")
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
        self.grab_release()
        self.destroy()

    def _cancelar(self):
        self._retorno.put(None)
        self.grab_release()
        self.destroy()"""
        
    content = content[:start_idx] + new_class + content[end_idx:]
    with open('main_window.py', 'w', encoding='utf-8') as f:
        f.write(content)
        
    print("CorrecaoManualWindow updated with internal PDF viewer")

if __name__ == "__main__":
    main()
