namespace LeitorPDF.Models;

public sealed class OcrWord
{
    public string Text { get; init; } = "";
    public double X1 { get; init; }
    public double Y1 { get; init; }
    public double X2 { get; init; }
    public double Y2 { get; init; }
    public float Confidence { get; init; }

    public double CenterY => (Y1 + Y2) * 0.5;
    public double Height => Math.Max(1.0, Y2 - Y1);
}

public sealed class ExtractionResult
{
    public string? CodigoPedido { get; set; }
    public string? Setor { get; set; }
    public string? Data { get; set; }
    public string? Colaborador { get; set; }
    public string TextoBruto { get; set; } = "";
    public string OrigemLeitura { get; set; } = "";
    public double ConfiancaMedia { get; set; }

    public bool EhEtiquetagem =>
        string.Equals(Setor, "ETIQUETAGEM", StringComparison.OrdinalIgnoreCase);

    public bool CamposObrigatoriosPreenchidos =>
        !string.IsNullOrWhiteSpace(CodigoPedido) &&
        !string.IsNullOrWhiteSpace(Setor) &&
        !string.IsNullOrWhiteSpace(Data);
}

public sealed class OrganizeResult
{
    public bool Sucesso { get; init; }
    public string Destino { get; init; } = "";
    public string Mensagem { get; init; } = "";
    public string NomeFinal { get; init; } = "";
    public string Setor { get; init; } = "";
    public List<string> CamposFaltando { get; init; } = [];
}

public enum LogLevel
{
    Info,
    Sucesso,
    Aviso,
    Erro
}

public sealed class LogEntry
{
    public DateTime Timestamp { get; init; } = DateTime.Now;
    public string Mensagem { get; init; } = "";
    public LogLevel Nivel { get; init; } = LogLevel.Info;
}

public sealed class ManualInterventionRequest
{
    public required string CaminhoArquivo { get; init; }
    public required ExtractionResult Dados { get; init; }
    public required bool EhEtiquetagem { get; init; }
    public required TaskCompletionSource<ExtractionResult?> Completion { get; init; }
}
