using System.Collections.Concurrent;
using System.IO;
using LeitorPDF.Models;

namespace LeitorPDF.Services;

/// <summary>
/// Monitora uma pasta por novos PDFs usando FileSystemWatcher nativo (sem recursão para evitar loops com __processados).
/// </summary>
public sealed class FolderWatcherService : IDisposable
{
    private const int DebounceMs = 1500;

    private FileSystemWatcher? _watcher;
    private readonly ConcurrentDictionary<string, CancellationTokenSource> _pendentes = new(StringComparer.OrdinalIgnoreCase);
    private readonly Func<string, Task> _onPdfReady;
    private readonly LogService _log;

    public bool Ativo { get; private set; }
    public string PastaAtual { get; private set; } = "";

    public FolderWatcherService(Func<string, Task> onPdfReady, LogService log)
    {
        _onPdfReady = onPdfReady;
        _log = log;
    }

    public void Iniciar(string pasta)
    {
        Parar();

        if (!Directory.Exists(pasta))
            throw new DirectoryNotFoundException($"Pasta não encontrada: {pasta}");

        PastaAtual = pasta;
        _watcher = new FileSystemWatcher(pasta, "*.pdf")
        {
            IncludeSubdirectories = false, // OBRIGATÓRIO para não ler __processados em loop
            NotifyFilter = NotifyFilters.FileName | NotifyFilters.Size | NotifyFilters.LastWrite,
            InternalBufferSize = 64 * 1024,
            EnableRaisingEvents = true
        };

        _watcher.Created += (_, e) => Agendar(e.FullPath);
        _watcher.Renamed += (_, e) =>
        {
            if (e.FullPath.EndsWith(".pdf", StringComparison.OrdinalIgnoreCase))
                Agendar(e.FullPath);
        };
        _watcher.Error += (_, e) =>
        {
            _log.Registrar($"⚠ Aviso no monitor de pasta: {e.GetException().Message}", LogLevel.Aviso);
        };

        Ativo = true;
    }

    public void Parar()
    {
        Ativo = false;
        if (_watcher != null)
        {
            _watcher.EnableRaisingEvents = false;
            _watcher.Dispose();
            _watcher = null;
        }

        foreach (var kv in _pendentes)
        {
            kv.Value.Cancel();
            kv.Value.Dispose();
        }
        _pendentes.Clear();
    }

    private void Agendar(string caminho)
    {
        if (!caminho.EndsWith(".pdf", StringComparison.OrdinalIgnoreCase))
            return;

        if (_pendentes.TryRemove(caminho, out var anterior))
        {
            anterior.Cancel();
            anterior.Dispose();
        }

        var cts = new CancellationTokenSource();
        _pendentes[caminho] = cts;

        _log.Registrar($"📄 PDF detectado: {Path.GetFileName(caminho)} — aguardando estabilização...", LogLevel.Info);

        _ = Task.Run(async () =>
        {
            try
            {
                await Task.Delay(DebounceMs, cts.Token);
                _pendentes.TryRemove(caminho, out _);

                if (!File.Exists(caminho))
                    return;

                await AguardarArquivoLiberadoAsync(caminho, cts.Token);
                await _onPdfReady(caminho);
            }
            catch (OperationCanceledException)
            {
                // Novo evento de escrita reiniciou o debounce
            }
            catch (Exception ex)
            {
                _log.Registrar($"❌ Erro ao preparar {Path.GetFileName(caminho)}: {ex.Message}", LogLevel.Erro);
            }
            finally
            {
                cts.Dispose();
            }
        });
    }

    public static async Task<bool> AguardarArquivoLiberadoAsync(string caminho, CancellationToken ct = default)
    {
        long tamanhoAnterior = -1;
        for (int i = 0; i < 12; i++)
        {
            ct.ThrowIfCancellationRequested();
            if (!File.Exists(caminho))
                return false;

            try
            {
                var info = new FileInfo(caminho);
                long tamanho = info.Length;
                if (tamanho > 0 && tamanho == tamanhoAnterior)
                {
                    using var fs = new FileStream(caminho, FileMode.Open, FileAccess.ReadWrite, FileShare.None);
                    return true;
                }
                tamanhoAnterior = tamanho;
            }
            catch (IOException)
            {
                // Ainda sendo gravado pelo scanner
            }
            catch (UnauthorizedAccessException)
            {
                return false;
            }

            await Task.Delay(400, ct);
        }

        return File.Exists(caminho);
    }

    public void Dispose() => Parar();
}
