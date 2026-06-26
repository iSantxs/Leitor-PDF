def main():
    with open('main_window.py', 'r', encoding='utf-8') as f:
        content = f.read()

    start_str = '        ctk.CTkLabel(frame_form, text="Data do Pedido:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")'
    end_str = '        frame_btn = ctk.CTkFrame(self, fg_color="transparent")'

    new_block = """        ctk.CTkLabel(frame_form, text="Data do Pedido:", font=ctk.CTkFont("Segoe UI", 12, "bold")).pack(anchor="w")
        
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

"""

    start_idx = content.find(start_str)
    end_idx = content.find(end_str)

    if start_idx != -1 and end_idx != -1:
        content = content[:start_idx] + new_block + content[end_idx:]
        
        # Now we need to add the `_abrir_calendario` method inside `CorrecaoManualWindow`.
        # We can append it just before `class MainWindow`
        
        method = """
    def _abrir_calendario(self):
        try:
            import tkinter as tk
            from tkcalendar import Calendar
            
            top = tk.Toplevel(self)
            top.title("Calendário")
            top.geometry("250x250")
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
"""
        # Find where `class MainWindow` starts, insert just before it
        class_main_idx = content.find("\nclass MainWindow(ctk.CTk):")
        if class_main_idx != -1 and "_abrir_calendario" not in content:
            content = content[:class_main_idx] + method + content[class_main_idx:]
            
        # Also need to fix `_salvar` because `get_date` is gone.
        # Let's replace the `_salvar` function
        old_salvar = """    def _salvar(self):
        self._dados["codigo_pedido"] = self.entry_codigo.get()
        self._dados["setor"] = self.combo_setor.get()
        
        if hasattr(self.entry_data, "get_date"):
            self._dados["data"] = self.entry_data.get()
        else:
            self._dados["data"] = self.entry_data.get()
            
        self._retorno.put(self._dados)
        self.grab_release()
        self.destroy()"""
        
        new_salvar = """    def _salvar(self):
        self._dados["codigo_pedido"] = self.entry_codigo.get()
        self._dados["setor"] = self.combo_setor.get()
        self._dados["data"] = self.entry_data.get()
            
        self._retorno.put(self._dados)
        self.grab_release()
        self.destroy()"""
        
        content = content.replace(old_salvar, new_salvar)

        with open('main_window.py', 'w', encoding='utf-8') as f:
            f.write(content)
        print('Updated successfully')
    else:
        print('Could not find start or end block')

if __name__ == "__main__":
    main()
