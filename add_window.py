import re
from pathlib import Path

def main():
    with open("main_window.py", "r", encoding="utf-8") as f:
        content = f.read()

    window_class = """class CorrecaoManualWindow(ctk.CTkToplevel):
    def __init__(self, parent, caminho_arquivo: str, dados_extraidos: dict, cfg: dict, fila_retorno):
        super().__init__(parent)
        self.title("Correção Manual - LeitorPDF")
        self.geometry("450x480")
        self.resizable(False, False)
        
        self.transient(parent)
        self.grab_set()

        self._retorno = fila_retorno
        self._cfg = cfg
        self._dados = dados_extraidos.copy()
        
        self.update_idletasks()
        w, h = 450, 480
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        nome_arq = Path(caminho_arquivo).name
        ctk.CTkLabel(self, text="⚠️ Dados Incompletos", font=ctk.CTkFont("Segoe UI", 18, "bold"), text_color="#e67e22").pack(pady=(20,5))
        ctk.CTkLabel(self, text=f"Arquivo: {nome_arq}", font=ctk.CTkFont("Segoe UI", 12), text_color="#7f8c8d").pack(pady=(0,20))

        frame_form = ctk.CTkFrame(self, fg_color="transparent")
        frame_form.pack(fill="x", padx=30)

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
        
        try:
            from tkcalendar import DateEntry
            import tkinter as tk
            # Frame pra segurar o calendário que usa grid interno do tk
            frame_data = ctk.CTkFrame(frame_form, fg_color="transparent")
            frame_data.pack(fill="x", pady=(0, 20))
            self.entry_data = DateEntry(
                frame_data, width=25, background='#008a4f',
                foreground='white', borderwidth=2,
                date_pattern='dd/mm/yyyy', font="Segoe UI 11"
            )
            self.entry_data.pack(anchor="w", ipady=6, fill="x")
            
            # Tentar preencher com a data se existir
            data_atual = self._dados.get("data")
            if data_atual:
                try:
                    # Precisa converter string pra datetime.date ou deixar o DateEntry processar
                    from datetime import datetime
                    # tentar parsear DD/MM/AAAA ou DD/MM/AA
                    for fmt in ("%d/%m/%Y", "%d/%m/%y"):
                        try:
                            d = datetime.strptime(data_atual.strip(), fmt).date()
                            self.entry_data.set_date(d)
                            break
                        except ValueError:
                            pass
                except Exception:
                    pass
        except Exception as e:
            self.entry_data = ctk.CTkEntry(frame_form, width=390, height=35, placeholder_text="DD/MM/AAAA")
            self.entry_data.pack(pady=(0, 20))
            if self._dados.get("data"):
                self.entry_data.insert(0, self._dados["data"])

        frame_btn = ctk.CTkFrame(self, fg_color="transparent")
        frame_btn.pack(fill="x", side="bottom", pady=20, padx=30)
        
        btn_salvar = ctk.CTkButton(
            frame_btn, text="Salvar e Continuar", width=180, height=40,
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

    def _salvar(self):
        self._dados["codigo_pedido"] = self.entry_codigo.get()
        self._dados["setor"] = self.combo_setor.get()
        
        if hasattr(self.entry_data, "get_date"):
            self._dados["data"] = self.entry_data.get()
        else:
            self._dados["data"] = self.entry_data.get()
            
        self._retorno.put(self._dados)
        self.grab_release()
        self.destroy()

    def _cancelar(self):
        self._retorno.put(None)
        self.grab_release()
        self.destroy()
"""

    import_idx = content.find("class MainWindow")
    if import_idx != -1 and "class CorrecaoManualWindow" not in content:
        content = content[:import_idx] + window_class + "\n\n" + content[import_idx:]
        with open("main_window.py", "w", encoding="utf-8") as f:
            f.write(content)
        print("Success window added")
    else:
        print("Window already exists or class not found")

if __name__ == "__main__":
    main()
