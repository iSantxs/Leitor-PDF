"""
Monitoramento de pasta por novos arquivos PDF.
Usa a biblioteca watchdog para detecção em tempo real.
"""

import time
import logging
from pathlib import Path
from threading import Timer, Event
from typing import Callable

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

logger = logging.getLogger(__name__)

# Tempo de espera após detecção antes de processar (aguarda fim da escrita pelo scanner)
DEBOUNCE_SEGUNDOS = 4.0


class _PDFHandler(FileSystemEventHandler):
    """Detecta novos PDFs na pasta monitorada."""

    def __init__(self, callback: Callable[[str], None]):
        super().__init__()
        self.callback = callback
        self._timers: dict = {}

    # Arquivo criado diretamente na pasta
    def on_created(self, event):
        if not event.is_directory and event.src_path.lower().endswith(".pdf"):
            self._agendar(event.src_path)

    # Arquivo movido/copiado para a pasta
    def on_moved(self, event):
        if not event.is_directory and event.dest_path.lower().endswith(".pdf"):
            self._agendar(event.dest_path)

    def _agendar(self, caminho: str):
        """Agenda o processamento com debounce para evitar leituras parciais."""
        if caminho in self._timers:
            self._timers[caminho].cancel()

        t = Timer(DEBOUNCE_SEGUNDOS, self._executar, args=[caminho])
        self._timers[caminho] = t
        t.start()
        logger.info(f"📄 PDF detectado: {Path(caminho).name} — aguardando {DEBOUNCE_SEGUNDOS}s...")

    def _executar(self, caminho: str):
        self._timers.pop(caminho, None)

        if not Path(caminho).exists():
            logger.warning(f"Arquivo desapareceu antes de ser processado: {caminho}")
            return

        self._esperar_estavel(caminho)

        try:
            self.callback(caminho)
        except Exception as exc:
            logger.error(f"Erro ao processar {Path(caminho).name}: {exc}", exc_info=True)

    @staticmethod
    def _esperar_estavel(caminho: str, tentativas: int = 12, intervalo: float = 0.5):
        """Aguarda o tamanho do arquivo se estabilizar (fim da escrita do scanner)."""
        tamanho_anterior = -1
        for _ in range(tentativas):
            try:
                tamanho = Path(caminho).stat().st_size
                if tamanho == tamanho_anterior:
                    return
                tamanho_anterior = tamanho
            except OSError:
                pass
            time.sleep(intervalo)


class MonitorDePasta:
    """
    Monitora uma pasta por novos arquivos PDF e chama um callback ao detectar.

    Uso:
        monitor = MonitorDePasta("/caminho/pasta", meu_callback)
        monitor.iniciar()
        # ... (roda em background) ...
        monitor.parar()
    """

    def __init__(self, pasta: str, callback: Callable[[str], None]):
        self.pasta = pasta
        self.callback = callback
        self._observer: Observer | None = None
        self._ativo = False

    def iniciar(self) -> None:
        if self._ativo:
            return
        handler = _PDFHandler(self.callback)
        self._observer = Observer()
        self._observer.schedule(handler, self.pasta, recursive=False)
        # ATENÇÃO: recursive=False é OBRIGATÓRIO.
        # A opção "Não apagar original" move os PDFs para uma subpasta __processados
        # dentro da pasta monitorada. Se recursive=True, o watcher detectaria
        # esse movimento e processaria o arquivo novamente em loop infinito.
        self._observer.start()
        self._ativo = True
        logger.info(f"✅ Monitoramento iniciado: {self.pasta}")

    def parar(self) -> None:
        if self._observer and self._ativo:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._ativo = False
            logger.info("🛑 Monitoramento parado.")

    @property
    def ativo(self) -> bool:
        return self._ativo
