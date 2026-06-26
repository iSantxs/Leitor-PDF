def main():
    with open("main_window.py", "r", encoding="utf-8") as f:
        content = f.read()

    old_block = """                elif item.get("tipo") == "pedir_campo_manual":
                    arquivo = item["arquivo"]
                    campo = item["campo"]
                    nome = Path(arquivo).name
                    dialog = ctk.CTkInputDialog(text=f"Não identificamos: {campo}\\nPor favor, digite manualmente (ou Cancele para acusar erro).\\nArquivo: {nome}", title=f"Falta: {campo}")
                    res = dialog.get_input()
                    _fila_dialog.put(res)"""

    new_block = """                elif item.get("tipo") == "pedir_correcao_manual":
                    arquivo = item["arquivo"]
                    dados = item["dados"]
                    CorrecaoManualWindow(self, arquivo, dados, self._cfg, _fila_dialog)"""

    if old_block in content:
        content = content.replace(old_block, new_block)
        with open("main_window.py", "w", encoding="utf-8") as f:
            f.write(content)
        print("Queue processor updated")
    else:
        print("Block not found. Looking for similar block...")
        # fallback
        idx = content.find('item.get("tipo") == "pedir_campo_manual"')
        if idx != -1:
            print("Found partially, needs manual fix.")

if __name__ == "__main__":
    main()
