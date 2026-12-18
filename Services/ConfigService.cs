using System.IO;
using System.Text.Json;
using LeitorPDF.Models;

namespace LeitorPDF.Services;

public sealed class ConfigService
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        WriteIndented = true,
        Encoder = System.Text.Encodings.Web.JavaScriptEncoder.UnsafeRelaxedJsonEscaping
    };

    public string BaseDir { get; }
    public string ConfigFilePath { get; }
    public string LogsDir { get; }
    public string CacheDir { get; }

    public ConfigService()
    {
        BaseDir = Path.Combine(AppContext.BaseDirectory, "Configuracoes");
        LogsDir = Path.Combine(BaseDir, "logs");
        CacheDir = Path.Combine(BaseDir, "cache");
        Directory.CreateDirectory(BaseDir);
        Directory.CreateDirectory(LogsDir);
        Directory.CreateDirectory(CacheDir);
        ConfigFilePath = Path.Combine(BaseDir, "config.json");

        TryImportParentConfigIfMissing();
    }

    private void TryImportParentConfigIfMissing()
    {
        if (File.Exists(ConfigFilePath))
            return;

        try
        {
            var current = new DirectoryInfo(AppContext.BaseDirectory);
            for (int i = 0; i < 6 && current != null; i++, current = current.Parent)
            {
                var candidate = Path.Combine(current.FullName, "Configuracoes", "config.json");
                if (File.Exists(candidate))
                {
                    File.Copy(candidate, ConfigFilePath, overwrite: false);
                    return;
                }
            }
        }
        catch
        {
            // Ignora silenciosamente se não houver config prévia
        }
    }

    public AppConfig Carregar()
    {
        if (File.Exists(ConfigFilePath))
        {
            try
            {
                var json = File.ReadAllText(ConfigFilePath);
                var loaded = JsonSerializer.Deserialize<AppConfig>(json, JsonOptions);
                if (loaded != null)
                {
                    NormalizarDefaults(loaded);
                    return loaded;
                }
            }
            catch
            {
                // Fallback para defaults se JSON estiver corrompido
            }
        }

        return new AppConfig();
    }

    public void Salvar(AppConfig config)
    {
        Directory.CreateDirectory(BaseDir);
        var json = JsonSerializer.Serialize(config, JsonOptions);
        File.WriteAllText(ConfigFilePath, json, System.Text.Encoding.UTF8);
    }

    public static bool ConfigValida(AppConfig config) =>
        config.Configurado &&
        !string.IsNullOrWhiteSpace(config.PastaEntrada) &&
        !string.IsNullOrWhiteSpace(config.PastaComprovantes);

    private static void NormalizarDefaults(AppConfig cfg)
    {
        var defaults = new AppConfig();
        cfg.Padroes ??= defaults.Padroes;
        if (cfg.Padroes.CodigoPedido.Count == 0) cfg.Padroes.CodigoPedido = defaults.Padroes.CodigoPedido;
        if (cfg.Padroes.Setor.Count == 0) cfg.Padroes.Setor = defaults.Padroes.Setor;
        if (cfg.Padroes.Data.Count == 0) cfg.Padroes.Data = defaults.Padroes.Data;
        if (cfg.ColaboradoresEtiquetagem.Count == 0) cfg.ColaboradoresEtiquetagem = defaults.ColaboradoresEtiquetagem;
        if (cfg.AbreviacoesSetor.Count == 0) cfg.AbreviacoesSetor = defaults.AbreviacoesSetor;
        if (string.IsNullOrWhiteSpace(cfg.FormatoNomeArquivo)) cfg.FormatoNomeArquivo = defaults.FormatoNomeArquivo;
        if (string.IsNullOrWhiteSpace(cfg.IdiomaOcr)) cfg.IdiomaOcr = defaults.IdiomaOcr;
        if (cfg.DpiOcr < 100 || cfg.DpiOcr > 600) cfg.DpiOcr = defaults.DpiOcr;
    }

    public static string? DetectarTessdata(AppConfig cfg)
    {
        var candidatos = new List<string>();

        if (!string.IsNullOrWhiteSpace(cfg.TesseractCmd))
        {
            var dir = Path.GetDirectoryName(cfg.TesseractCmd);
            if (!string.IsNullOrWhiteSpace(dir))
                candidatos.Add(Path.Combine(dir, "tessdata"));
            if (Directory.Exists(cfg.TesseractCmd) && cfg.TesseractCmd.EndsWith("tessdata", StringComparison.OrdinalIgnoreCase))
                candidatos.Add(cfg.TesseractCmd);
        }

        candidatos.Add(Path.Combine(AppContext.BaseDirectory, "tessdata"));
        candidatos.Add(Path.Combine(AppContext.BaseDirectory, "vendor", "tesseract", "tessdata"));
        candidatos.Add(@"C:\Program Files\Tesseract-OCR\tessdata");
        candidatos.Add(@"C:\Program Files (x86)\Tesseract-OCR\tessdata");
        candidatos.Add(Path.Combine(
            Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
            "Tesseract-OCR", "tessdata"));

        foreach (var path in candidatos.Distinct(StringComparer.OrdinalIgnoreCase))
        {
            if (Directory.Exists(path) && Directory.EnumerateFiles(path, "*.traineddata").Any())
                return path;
        }

        return null;
    }
}
