using System.Text.Json.Serialization;

namespace LeitorPDF.Models;

public sealed class PadroesOcrConfig
{
    [JsonPropertyName("codigo_pedido")]
    public List<string> CodigoPedido { get; set; } =
    [
        "Pedido:",
        "Nº Pedido:",
        "No. Pedido:",
        "Cod. Pedido:",
        "Código do Pedido:",
        "Numero do Pedido:"
    ];

    [JsonPropertyName("setor")]
    public List<string> Setor { get; set; } =
    [
        "Setor:",
        "Departamento:",
        "Dep.:",
        "Area:",
        "Área:"
    ];

    [JsonPropertyName("data")]
    public List<string> Data { get; set; } =
    [
        "Data:",
        "Data do Pedido:",
        "Dt.:",
        "Data de Emissão:",
        "Emitido em:"
    ];
}

public sealed class AppConfig
{
    [JsonPropertyName("configurado")]
    public bool Configurado { get; set; } = false;

    [JsonPropertyName("pasta_entrada")]
    public string PastaEntrada { get; set; } = "";

    [JsonPropertyName("pasta_comprovantes")]
    public string PastaComprovantes { get; set; } = "";

    [JsonPropertyName("pasta_erros")]
    public string PastaErros { get; set; } = "";

    [JsonPropertyName("pasta_etiquetagem")]
    public string PastaEtiquetagem { get; set; } = "";

    [JsonPropertyName("colaboradores_etiquetagem")]
    public List<string> ColaboradoresEtiquetagem { get; set; } =
    [
        "Nathan Barbosa",
        "Ithalo Dias",
        "Alex Junior",
        "Luigi Ribeiro",
        "Dimitri Reis"
    ];

    [JsonPropertyName("padroes")]
    public PadroesOcrConfig Padroes { get; set; } = new();

    [JsonPropertyName("formato_nome_arquivo")]
    public string FormatoNomeArquivo { get; set; } = "{pedido} {setor} {data}";

    [JsonPropertyName("idioma_ocr")]
    public string IdiomaOcr { get; set; } = "por+eng";

    [JsonPropertyName("dpi_ocr")]
    public int DpiOcr { get; set; } = 350;

    [JsonPropertyName("notificacoes")]
    public bool Notificacoes { get; set; } = true;

    [JsonPropertyName("iniciar_monitorando")]
    public bool IniciarMonitorando { get; set; } = false;

    [JsonPropertyName("tesseract_cmd")]
    public string TesseractCmd { get; set; } = "";

    [JsonPropertyName("organizar_por_data")]
    public bool OrganizarPorData { get; set; } = true;

    [JsonPropertyName("apagar_apos_escanear")]
    public bool ApagarAposEscanear { get; set; } = true;

    [JsonPropertyName("usar_preprocessamento_avancado")]
    public bool UsarPreprocessamentoAvancado { get; set; } = true;

    [JsonPropertyName("usar_windows_ocr_fallback")]
    public bool UsarWindowsOcrFallback { get; set; } = true;

    [JsonPropertyName("abreviacoes_setor")]
    public Dictionary<string, string> AbreviacoesSetor { get; set; } = new(StringComparer.OrdinalIgnoreCase)
    {
        ["farmacia- angra"] = "CAF",
        ["farmacia litoral"] = "CAF SET",
        ["farmacia satelite pa- angra"] = "PA CAF",
        ["unidades de internacao litoral"] = "UI",
        ["hospitalidade litoral"] = "HOSP",
        ["kanban cti"] = "CTI",
        ["kanban centro cirurgico"] = "CCG",
        ["atendimento litoral"] = "ATEND",
        ["cme litoral"] = "CME",
        ["nutricao litoral"] = "NUTRI",
        ["higienizacao litoral"] = "HIGI",
        ["imagem- angra"] = "IMG",
        ["mamografia litoral"] = "MAMO",
        ["tomografia litoral"] = "TOMO",
        ["radiologia litoral"] = "RADIO",
        ["ultrassonografia litoral"] = "ULTRA",
        ["ortopedia- angra"] = "ORTO",
        ["pa litoral"] = "PA SET",
        ["kanban laboratorio"] = "LAB",
        ["laboratorio litoral"] = "LAB SET",
        ["manutencao litoral"] = "MANU",
        ["financeiro litoral"] = "FINANC",
        ["servicos administrativos litoral"] = "ADM",
        ["almoxarifado litoral"] = "ALMOX SET",
        ["central de opme litoral"] = "OPME",
        ["supervisao assistencial litoral"] = "SUP. ASSIS.",
        ["ambulatorio litoral"] = "AMBU",
        ["endoscopia litoral"] = "ENDO"
    };

    public AppConfig Clone()
    {
        var json = System.Text.Json.JsonSerializer.Serialize(this);
        return System.Text.Json.JsonSerializer.Deserialize<AppConfig>(json) ?? new AppConfig();
    }
}
