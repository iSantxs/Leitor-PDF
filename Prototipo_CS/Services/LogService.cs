using System.IO;
using System.Text;
using LeitorPDF.Models;

namespace LeitorPDF.Services;

public sealed class LogService
{
    private readonly string _logFilePath;
    private readonly object _fileLock = new();

    public event Action<LogEntry>? LogAdded;

    public LogService(ConfigService configService)
    {
        _logFilePath = Path.Combine(configService.LogsDir, "processados.log");
    }

    public void Registrar(string mensagem, LogLevel nivel = LogLevel.Info, bool gravarEmArquivo = true)
    {
        var entry = new LogEntry
        {
            Timestamp = DateTime.Now,
            Mensagem = mensagem,
            Nivel = nivel
        };

        if (gravarEmArquivo)
        {
            var tag = nivel switch
            {
                LogLevel.Sucesso => "INFO",
                LogLevel.Aviso => "WARNING",
                LogLevel.Erro => "ERROR",
                _ => "INFO"
            };
            var linha = $"{entry.Timestamp:yyyy-MM-dd HH:mm:ss,fff}  {tag}  {mensagem}{Environment.NewLine}";

            lock (_fileLock)
            {
                try
                {
                    File.AppendAllText(_logFilePath, linha, Encoding.UTF8);
                }
                catch
                {
                    // Não interrompe fluxo principal se arquivo estiver bloqueado
                }
            }
        }

        LogAdded?.Invoke(entry);
    }

    public string LerHistorico()
    {
        lock (_fileLock)
        {
            try
            {
                if (!File.Exists(_logFilePath))
                    return "";
                return File.ReadAllText(_logFilePath, Encoding.UTF8);
            }
            catch
            {
                return "";
            }
        }
    }

    public void LimparHistorico()
    {
        lock (_fileLock)
        {
            try
            {
                File.WriteAllText(_logFilePath, "", Encoding.UTF8);
            }
            catch
            {
                // Ignora erro de I/O
            }
        }
    }
}
