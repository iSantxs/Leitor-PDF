import re

def main():
    with open("main_window.py", "r", encoding="utf-8") as f:
        content = f.read()

    # We need to replace `_processar_pdf_em_background` up to `_log_gui`
    
    # 1. New processar_arquivo_sincrono method
    sincrono_method = """    def _processar_arquivo_sincrono(self, caminho: str):
        _fila_log.put({"tipo": "log", "msg": f"🔍 Extraindo: {Path(caminho).name}", "nivel": "INFO"})
        try:
            dados = extrair_dados_pdf(
                caminho,
                padroes=self._cfg["padroes"],
                idioma=self._cfg.get("idioma_ocr", "por+eng"),
                dpi=self._cfg.get("dpi_ocr", 300),
            )
            
            # Intervenção Manual
            if dados.get("setor") == "ETIQUETAGEM":
                _fila_log.put({"tipo": "pedir_colaborador", "arquivo": caminho})
                colab = _fila_dialog.get() # Bloqueia até a UI responder
                if not colab: colab = "DESCONHECIDO"
                dados["colaborador"] = colab
            else:
                campos_req = {"setor": "Setor", "codigo_pedido": "Código do Pedido", "data": "Data"}
                faltando = [k for k in campos_req.keys() if not dados.get(k)]
                if faltando:
                    _fila_log.put({"tipo": "pedir_correcao_manual", "arquivo": caminho, "dados": dados})
                    resp = _fila_dialog.get()
                    if resp: # dicionario preenchido
                        dados.update(resp)
            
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
            
            try:
                import shutil
                from file_organizer import _nome_unico
                p_erros = self._cfg.get("pasta_erros", "")
                if not p_erros:
                    p_erros = Path(self._cfg.get("pasta_comprovantes", "")) / "__nao_identificados"
                else:
                    p_erros = Path(p_erros)
                p_erros.mkdir(parents=True, exist_ok=True)
                destino = _nome_unico(p_erros / Path(caminho).name)
                shutil.move(caminho, destino)
            except Exception:
                pass

    def _processar_pdf_em_background(self, caminho: str):
        threading.Thread(target=self._processar_arquivo_sincrono, args=(caminho,), daemon=True).start()
"""

    # 2. Batch processor logic
    batch_method = """    def _processar_lote_agora(self):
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
            for arquivo in arquivos:
                if not arquivo.exists(): continue
                self._log_gui(f"Processando lote: {arquivo.name}", "info")
                self._processar_arquivo_sincrono(str(arquivo))
                time.sleep(0.5)
                
            self._log_gui("✅ Lote Concluído!", "sucesso")
            self.after(0, lambda: self._btn_batch.configure(state="normal"))
            
        threading.Thread(target=_worker, daemon=True).start()"""
        
    start_bg = content.find("def _processar_pdf_em_background")
    end_bg = content.find("def _processar_lote_agora")
    end_batch = content.find("def _log_gui")
    
    if start_bg != -1 and end_bg != -1 and end_batch != -1:
        new_content = content[:start_bg] + sincrono_method + "\n" + batch_method + "\n\n    " + content[end_batch:]
        with open("main_window.py", "w", encoding="utf-8") as f:
            f.write(new_content)
        print("Success")
    else:
        print("Failed to find boundaries")

if __name__ == "__main__":
    main()
