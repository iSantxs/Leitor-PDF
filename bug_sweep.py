import os
import time

def main():
    with open('main_window.py', 'r', encoding='utf-8') as f:
        content = f.read()

    # The new function to check lock
    lock_checker = """    def _verificar_trava(self, caminho: str) -> bool:
        \"\"\"Testa se o arquivo esta sendo escrito pelo scanner.\"\"\"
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

    def _processar_arquivo_sincrono"""

    # We will replace `def _processar_arquivo_sincrono` with the above so it adds `_verificar_trava` right before it.
    if 'def _processar_arquivo_sincrono' in content and 'def _verificar_trava' not in content:
        content = content.replace('    def _processar_arquivo_sincrono', lock_checker)
        
        # Now insert the lock check at the beginning of _processar_arquivo_sincrono
        old_start = """    def _processar_arquivo_sincrono(self, caminho: str):
        _fila_log.put({"tipo": "log", "msg": f"🔍 Extraindo: {Path(caminho).name}", "nivel": "INFO"})"""

        new_start = """    def _processar_arquivo_sincrono(self, caminho: str):
        if not self._verificar_trava(caminho):
            _fila_log.put({"tipo": "log", "msg": f"⏳ Arquivo bloqueado pelo scanner (aguardando...): {Path(caminho).name}", "nivel": "WARNING"})
            return
            
        _fila_log.put({"tipo": "log", "msg": f"🔍 Extraindo: {Path(caminho).name}", "nivel": "INFO"})"""
        
        content = content.replace(old_start, new_start)
        
        # Now let's fix the Batch process try..finally
        old_batch = """        def _worker():
            for arquivo in arquivos:
                if not arquivo.exists(): continue
                self._log_gui(f"Processando lote: {arquivo.name}", "info")
                self._processar_arquivo_sincrono(str(arquivo))
                time.sleep(0.5)
                
            self._log_gui("✅ Lote Concluído!", "sucesso")
            self.after(0, lambda: self._btn_batch.configure(state="normal"))"""
            
        new_batch = """        def _worker():
            try:
                for arquivo in arquivos:
                    if not arquivo.exists(): continue
                    self._log_gui(f"Processando lote: {arquivo.name}", "info")
                    self._processar_arquivo_sincrono(str(arquivo))
                    time.sleep(0.5)
                    
                self._log_gui("✅ Lote Concluído!", "sucesso")
            finally:
                self.after(0, lambda: self._btn_batch.configure(state="normal"))"""

        content = content.replace(old_batch, new_batch)
        
        with open('main_window.py', 'w', encoding='utf-8') as f:
            f.write(content)
        print("Bug sweep protections applied")
    else:
        print("Could not find targets for bug sweep")

if __name__ == "__main__":
    main()
