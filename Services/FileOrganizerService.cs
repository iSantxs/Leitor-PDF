using System.IO;
using System.Text.RegularExpressions;
using LeitorPDF.Models;

namespace LeitorPDF.Services;

public sealed class FileOrganizerService
{
    private static readonly string[] Meses =
    [
        "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
        "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro"
    ];

    public static string Sanitizar(string texto)
    {
        var semAcento = DocumentParser.RemoverAcentos(texto ?? "");
        return Regex.Replace(semAcento, @"[\\/:*?""<>|]", "_").Trim();
    }

    private static string LimparStr(string s)
    {
        var semAcento = DocumentParser.RemoverAcentos(s ?? "");
        return Regex.Replace(semAcento, @"\s+", " ").Trim().ToLowerInvariant();
    }

    public static (string Ano, string Mes) ObterAnoMes(string? dataStr)
    {
        if (string.IsNullOrWhiteSpace(dataStr))
            return ("Desconhecido", "Desconhecido");

        var partes = Regex.Split(dataStr.Trim(), @"[-/_]");
        if (partes.Length == 3)
        {
            try
            {
                string ano;
                int mes;
                if (partes[0].Length == 4)
                {
                    ano = partes[0];
                    mes = int.Parse(partes[1]);
                }
                else
                {
                    string anoStr = partes[2];
                    ano = anoStr.Length == 2 ? "20" + anoStr : anoStr;
                    mes = int.Parse(partes[1]);
                }

                if (mes is >= 1 and <= 12)
                    return (ano, Meses[mes - 1]);
            }
            catch
            {
                // Ignora e retorna Desconhecido
            }
        }

        return ("Desconhecido", "Desconhecido");
    }

    private static string ObterNomeExtenso(string setorAbrev, Dictionary<string, string> abreviacoes)
    {
        string setorLimpo = LimparStr(setorAbrev);
        foreach (var (original, abrev) in abreviacoes)
        {
            if (LimparStr(abrev) == setorLimpo)
                return original.ToUpperInvariant();
            if (LimparStr(original).Length > 0 && setorLimpo.Contains(LimparStr(original), StringComparison.Ordinal))
                return original.ToUpperInvariant();
        }
        return setorAbrev.ToUpperInvariant();
    }

    private static string ObterAbreviacao(string setorExtenso, Dictionary<string, string> abreviacoes)
    {
        string setorLimpo = LimparStr(setorExtenso);
        foreach (var (original, abrev) in abreviacoes)
        {
            if (LimparStr(original).Length > 0 && setorLimpo.Contains(LimparStr(original), StringComparison.Ordinal))
                return abrev;
        }
        return setorExtenso;
    }

    public OrganizeResult Organizar(string caminhoArquivo, ExtractionResult dados, AppConfig config)
    {
        string pastaComprovantes = config.PastaComprovantes;
        string pastaErros = string.IsNullOrWhiteSpace(config.PastaErros)
            ? Path.Combine(pastaComprovantes, "Erros")
            : config.PastaErros;

        var faltando = new List<string>();
        if (string.IsNullOrWhiteSpace(dados.CodigoPedido)) faltando.Add("Código do Pedido");
        if (string.IsNullOrWhiteSpace(dados.Setor)) faltando.Add("Setor");
        if (string.IsNullOrWhiteSpace(dados.Data)) faltando.Add("Data");

        if (faltando.Count > 0)
        {
            string destinoErro = MoverParaErros(caminhoArquivo, pastaErros);
            string msgErro = $"⚠ Campos não identificados: {string.Join(", ", faltando)} → movido para erros";
            return new OrganizeResult
            {
                Sucesso = false,
                Destino = destinoErro,
                Mensagem = msgErro,
                CamposFaltando = faltando
            };
        }

        string pastaDestino;
        string novoNome;
        string setorInfo;

        if (dados.EhEtiquetagem)
        {
            string colab = string.IsNullOrWhiteSpace(dados.Colaborador) ? "DESCONHECIDO" : dados.Colaborador;
            string dataNormalizada = DocumentParser.FormatarData(dados.Data) ?? dados.Data!.Replace('/', '-');
            string dataS = Sanitizar(dataNormalizada);
            novoNome = $"ETQ {Sanitizar(colab)} {dataS}.pdf";

            string raizEtiq = string.IsNullOrWhiteSpace(config.PastaEtiquetagem)
                ? pastaComprovantes
                : config.PastaEtiquetagem;

            var (ano, mes) = ObterAnoMes(dataNormalizada);
            pastaDestino = Path.Combine(raizEtiq, Sanitizar(colab), ano, mes);
            setorInfo = $"ETIQUETAGEM / {colab}";
        }
        else
        {
            string setorLido = dados.Setor!;
            string setorArquivo = ObterAbreviacao(setorLido, config.AbreviacoesSetor);
            string nomePasta = ObterNomeExtenso(setorLido, config.AbreviacoesSetor);

            string pedidoS = Sanitizar(dados.CodigoPedido!);
            string setorS = Sanitizar(setorArquivo);
            string dataNormalizada = DocumentParser.FormatarData(dados.Data) ?? dados.Data!.Replace('/', '-');
            string dataS = Sanitizar(dataNormalizada);

            string formato = string.IsNullOrWhiteSpace(config.FormatoNomeArquivo)
                ? "{pedido} {setor} {data}"
                : config.FormatoNomeArquivo;

            novoNome = formato
                .Replace("{pedido}", pedidoS, StringComparison.OrdinalIgnoreCase)
                .Replace("{setor}", setorS, StringComparison.OrdinalIgnoreCase)
                .Replace("{data}", dataS, StringComparison.OrdinalIgnoreCase) + ".pdf";

            if (config.OrganizarPorData)
            {
                var (ano, mes) = ObterAnoMes(dataNormalizada);
                pastaDestino = Path.Combine(pastaComprovantes, ano, mes, Sanitizar(nomePasta));
            }
            else
            {
                pastaDestino = Path.Combine(pastaComprovantes, Sanitizar(nomePasta));
            }

            setorInfo = nomePasta;
        }

        Directory.CreateDirectory(pastaDestino);
        string destinoFinal = NomeUnico(Path.Combine(pastaDestino, novoNome));

        if (config.ApagarAposEscanear)
        {
            File.Move(caminhoArquivo, destinoFinal);
        }
        else
        {
            File.Copy(caminhoArquivo, destinoFinal);
            string pastaProc = Path.Combine(Path.GetDirectoryName(caminhoArquivo)!, "__processados");
            Directory.CreateDirectory(pastaProc);
            string destProc = NomeUnico(Path.Combine(pastaProc, Path.GetFileName(caminhoArquivo)));
            File.Move(caminhoArquivo, destProc);
        }

        string nomeOriginal = Path.GetFileName(caminhoArquivo);
        string nomeFinal = Path.GetFileName(destinoFinal);
        return new OrganizeResult
        {
            Sucesso = true,
            Destino = destinoFinal,
            NomeFinal = nomeFinal,
            Setor = setorInfo,
            Mensagem = $"✓ {nomeOriginal} → {nomeFinal}"
        };
    }

    public static string MoverParaErros(string caminhoArquivo, AppConfig config)
    {
        string pastaErros = string.IsNullOrWhiteSpace(config.PastaErros)
            ? Path.Combine(config.PastaComprovantes, "Erros")
            : config.PastaErros;
        return MoverParaErros(caminhoArquivo, pastaErros);
    }

    public static string MoverParaErros(string caminhoArquivo, string pastaErros)
    {
        Directory.CreateDirectory(pastaErros);
        string destino = NomeUnico(Path.Combine(pastaErros, $"ERRO_{Path.GetFileName(caminhoArquivo)}"));
        if (File.Exists(caminhoArquivo))
            File.Move(caminhoArquivo, destino);
        return destino;
    }

    public static string NomeUnico(string caminho)
    {
        if (!File.Exists(caminho))
            return caminho;

        string dir = Path.GetDirectoryName(caminho) ?? "";
        string stem = Path.GetFileNameWithoutExtension(caminho);
        string ext = Path.GetExtension(caminho);

        int i = 1;
        while (true)
        {
            string candidato = Path.Combine(dir, $"{stem} ({i}){ext}");
            if (!File.Exists(candidato))
                return candidato;
            i++;
        }
    }
}
