using System.Globalization;
using System.Text;
using System.Text.RegularExpressions;
using LeitorPDF.Models;

namespace LeitorPDF.Services;

public static partial class DocumentParser
{
    public static ExtractionResult Analisar(
        string textoBruto,
        IReadOnlyList<OcrWord>? palavras,
        AppConfig config,
        string origem,
        double confiancaMedia = 100.0)
    {
        var linhasEspaciais = palavras is { Count: > 0 }
            ? AgruparLinhasEspaciais(palavras)
            : [];

        var textoParaAnalise = linhasEspaciais.Count > 0 && string.IsNullOrWhiteSpace(textoBruto)
            ? string.Join(Environment.NewLine, linhasEspaciais.Select(l => string.Join(" ", l.Select(w => w.Text))))
            : textoBruto;

        var (cod, setor, data) = ExtrairModulos(textoParaAnalise, linhasEspaciais, config);

        return new ExtractionResult
        {
            CodigoPedido = cod,
            Setor = setor,
            Data = data,
            TextoBruto = textoParaAnalise,
            OrigemLeitura = origem,
            ConfiancaMedia = confiancaMedia
        };
    }

    public static void MesclarCamposFaltantes(ExtractionResult principal, ExtractionResult secundario, AppConfig config)
    {
        if (string.IsNullOrWhiteSpace(principal.CodigoPedido) && !string.IsNullOrWhiteSpace(secundario.CodigoPedido))
            principal.CodigoPedido = secundario.CodigoPedido;

        if (string.IsNullOrWhiteSpace(principal.Setor) && !string.IsNullOrWhiteSpace(secundario.Setor))
            principal.Setor = secundario.Setor;

        if ((string.IsNullOrWhiteSpace(principal.Data) || principal.Data == "SEM_DATA")
            && !string.IsNullOrWhiteSpace(secundario.Data) && secundario.Data != "SEM_DATA")
        {
            principal.Data = secundario.Data;
        }

        if (string.IsNullOrWhiteSpace(principal.TextoBruto) && !string.IsNullOrWhiteSpace(secundario.TextoBruto))
            principal.TextoBruto = secundario.TextoBruto;
    }

    private static (string? Codigo, string? Setor, string? Data) ExtrairModulos(
        string textoCompleto,
        List<List<OcrWord>> linhasEspaciais,
        AppConfig config)
    {
        if (string.IsNullOrWhiteSpace(textoCompleto))
            return (null, null, null);

        string textoNorm = NormalizarBuscaOcr(textoCompleto);

        // 1. MÓDULO: COMPROVANTE DE ETIQUETAGEM
        if (textoNorm.Contains("ETIQUETAGEM", StringComparison.Ordinal) ||
            textoNorm.Contains("ETIOUETAGEM", StringComparison.Ordinal) ||
            textoNorm.Contains("TERMO DE COMPROMETIMENTO", StringComparison.Ordinal))
        {
            var mDataEtiq = Regex.Match(textoCompleto, @"Volta\s*Redonda[^\d]{1,8}(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)", RegexOptions.IgnoreCase);
            if (!mDataEtiq.Success)
                mDataEtiq = Regex.Match(textoCompleto, @"\b(\d{2}[/-]\d{2}[/-]\d{2,4})\b");

            string? dtEtiq = mDataEtiq.Success ? FormatarData(mDataEtiq.Groups[1].Value) : null;
            return ("COMPROVANTE", "ETIQUETAGEM", dtEtiq ?? "SEM_DATA");
        }

        // 2. MÓDULO: EMPRÉSTIMO (Entrada ou Saída)
        if (textoNorm.Contains("EMPRESTIMO", StringComparison.Ordinal) ||
            textoNorm.Contains("EMPRESTIM0", StringComparison.Ordinal))
        {
            var mCod = Regex.Match(textoCompleto, @"(\d{5,8})[\W_]{0,5}Data\s*Entrada", RegexOptions.IgnoreCase);
            if (!mCod.Success)
                mCod = Regex.Match(textoCompleto, @"(?:Entrada|Sa[ií]da)[\W_]{0,5}(\d{5,8})", RegexOptions.IgnoreCase);

            var mForn = Regex.Match(textoCompleto, @"(?:Fornecedor|Fomacador|Fomecedor|Fome)[\W_]{0,8}\d*\s*([A-Za-zÀ-ÿ]+)", RegexOptions.IgnoreCase);
            var mData = Regex.Match(textoCompleto, @"Em[\W_]{0,5}(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)", RegexOptions.IgnoreCase);
            if (!mData.Success)
                mData = Regex.Match(textoCompleto, @"\b(\d{2}[/-]\d{2}[/-]\d{2,4})\b");

            string? codigo = mCod.Success ? mCod.Groups[1].Value.Trim() : null;
            string? fornecedor = mForn.Success ? $"EMP {LimparNomeArquivo(mForn.Groups[1].Value.ToUpperInvariant())}" : null;
            string? data = mData.Success ? FormatarData(mData.Groups[1].Value) : null;
            return (codigo, fornecedor, data);
        }

        // 3. MÓDULO: ENTRADA (Oncológicos / Controlados)
        if (textoNorm.Contains("DOCUMENTO DE ENTRADA", StringComparison.Ordinal) ||
            textoNorm.Contains("ENTRADAS DE PRODUTOS", StringComparison.Ordinal) ||
            textoNorm.Contains("ONCOPROD", StringComparison.Ordinal) ||
            textoNorm.Contains("CRISTALIA", StringComparison.Ordinal))
        {
            var mCod = Regex.Match(textoCompleto, @"[Cçc]?[oóeé0]digo[\W_]{0,10}(\d{5,10})", RegexOptions.IgnoreCase);
            if (!mCod.Success)
                mCod = Regex.Match(textoCompleto, @"\b(00\d{4,8})\b");

            var mEstoque = Regex.Match(textoCompleto, @"(MAT[\W_]*MED|FARMACIA)", RegexOptions.IgnoreCase);
            var mData = Regex.Match(textoCompleto, @"(?:Em|Data|Dt\.)[\W_]{0,5}(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)", RegexOptions.IgnoreCase);
            if (!mData.Success)
                mData = Regex.Match(textoCompleto, @"\b(\d{2}[/-]\d{2}[/-]\d{2,4})\b");

            string? codigo = mCod.Success ? mCod.Groups[1].Value.Trim() : null;
            string? destino = null;
            if (mEstoque.Success)
            {
                string est = mEstoque.Groups[1].Value.ToUpperInvariant();
                destino = est.Contains("MAT") ? "MAT-MED"
                        : est.Contains("FARMACIA") ? "CONTROL"
                        : "ENTRADA";
            }
            string? data = mData.Success ? FormatarData(mData.Groups[1].Value) : null;
            return (codigo, destino, data);
        }

        // 4. MÓDULO: SAÍDA / TRANSFERÊNCIA POR SETOR
        string? codSaida = ExtrairCodigoSaida(textoCompleto, config);
        string? dataSaida = ExtrairDataSaida(textoCompleto, config);
        string? setorSaida = ExtrairSetorSaida(textoCompleto, linhasEspaciais, config);

        if (!string.IsNullOrWhiteSpace(setorSaida))
            setorSaida = ResolverSetorAproximado(setorSaida, config) ?? setorSaida.Trim();
        else
            setorSaida = ProcurarSetorConhecidoNoTexto(textoCompleto, config);

        return (codSaida, setorSaida, dataSaida);
    }

    private static string? ExtrairCodigoSaida(string texto, AppConfig config)
    {
        var mCod = Regex.Match(texto, @"[Cçc]?[oó0]d\.?[\W_]{0,5}Solic[\s\S]{1,60}?(\d{6,9})", RegexOptions.IgnoreCase);
        if (mCod.Success) return mCod.Groups[1].Value.Trim();

        // Padrões configuráveis pelo usuário em config.json
        foreach (var rotulo in config.Padroes.CodigoPedido)
        {
            if (string.IsNullOrWhiteSpace(rotulo)) continue;
            var pattern = Regex.Escape(rotulo.Trim()) + @"[\W_]{0,12}(\d{5,10})";
            var m = Regex.Match(texto, pattern, RegexOptions.IgnoreCase);
            if (m.Success) return m.Groups[1].Value.Trim();
        }

        var mFallback = Regex.Match(texto, @"\b(11\d{6,7})\b");
        return mFallback.Success ? mFallback.Groups[1].Value.Trim() : null;
    }

    private static string? ExtrairDataSaida(string texto, AppConfig config)
    {
        var mData = Regex.Match(texto, @"(?:Em|Dt\.?\s*Sa[ií]da|Data\s*Sa[ií]da)[\W_]{0,6}(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)", RegexOptions.IgnoreCase);
        if (mData.Success)
        {
            var dt = FormatarData(mData.Groups[1].Value);
            if (dt != null) return dt;
        }

        foreach (var rotulo in config.Padroes.Data)
        {
            if (string.IsNullOrWhiteSpace(rotulo)) continue;
            var pattern = Regex.Escape(rotulo.Trim()) + @"[\W_]{0,8}(\d{2}[/-]\d{2}(?:[/-]\d{2,4})?)";
            var m = Regex.Match(texto, pattern, RegexOptions.IgnoreCase);
            if (m.Success)
            {
                var dt = FormatarData(m.Groups[1].Value);
                if (dt != null) return dt;
            }
        }

        foreach (Match m in Regex.Matches(texto, @"\b(\d{2}[/-]\d{2}[/-]\d{2,4})\b"))
        {
            var dt = FormatarData(m.Groups[1].Value);
            if (dt != null) return dt;
        }

        return null;
    }

    private static string? ExtrairSetorSaida(string texto, List<List<OcrWord>> linhasEspaciais, AppConfig config)
    {
        // Estratégia A: Extração espacial por coordenadas (evita mistura de colunas vizinhas)
        if (linhasEspaciais.Count > 0)
        {
            var porCoordenadas = ExtrairSetorPorCoordenadas(linhasEspaciais, config);
            if (!string.IsNullOrWhiteSpace(porCoordenadas))
                return porCoordenadas;
        }

        // Estratégia B: Regex com freio de coluna
        const string freioColuna = @"(?=\s{2,}|\n|\r|Nr\.|Usu[aá]rio|C[oó]d|Data|Hora|Observa[çc][ãa]o|$)";
        var mSetor = Regex.Match(texto, @"Desc\.?\s*Setor\s*[:\-]?\s*(.*?)" + freioColuna, RegexOptions.IgnoreCase);
        if (mSetor.Success && !string.IsNullOrWhiteSpace(mSetor.Groups[1].Value))
            return LimparRuidoSetor(mSetor.Groups[1].Value);

        var mEstoque = Regex.Match(texto, @"Estoque\s*Destino\s*\d*\s*[:\-]?\s*(.*?)" + freioColuna, RegexOptions.IgnoreCase);
        if (mEstoque.Success && !string.IsNullOrWhiteSpace(mEstoque.Groups[1].Value))
            return LimparRuidoSetor(mEstoque.Groups[1].Value);

        // Estratégia C: Rótulos customizados do usuário
        foreach (var rotulo in config.Padroes.Setor)
        {
            if (string.IsNullOrWhiteSpace(rotulo)) continue;
            var pattern = Regex.Escape(rotulo.Trim()) + @"\s*(.*?)" + freioColuna;
            var m = Regex.Match(texto, pattern, RegexOptions.IgnoreCase);
            if (m.Success && !string.IsNullOrWhiteSpace(m.Groups[1].Value))
                return LimparRuidoSetor(m.Groups[1].Value);
        }

        return null;
    }

    private static string? ExtrairSetorPorCoordenadas(List<List<OcrWord>> linhas, AppConfig config)
    {
        var rotulos = new List<string> { "DESC. SETOR", "DESC SETOR", "ESTOQUE DESTINO" };
        rotulos.AddRange(config.Padroes.Setor.Where(s => !string.IsNullOrWhiteSpace(s)).Select(NormalizarBuscaOcr));

        foreach (var linha in linhas)
        {
            for (int i = 0; i < linha.Count; i++)
            {
                string janela1 = NormalizarBuscaOcr(linha[i].Text);
                string janela2 = i + 1 < linha.Count
                    ? NormalizarBuscaOcr($"{linha[i].Text} {linha[i + 1].Text}")
                    : janela1;

                int startIdx = -1;
                if (janela1.Contains("DESC") && janela1.Contains("SETOR")) startIdx = i + 1;
                else if (janela1.Contains("ESTOQUE") && janela1.Contains("DESTINO")) startIdx = i + 1;
                else if (janela2.Contains("DESC") && janela2.Contains("SETOR")) startIdx = i + 2;
                else if (janela2.Contains("ESTOQUE") && janela2.Contains("DESTINO")) startIdx = i + 2;
                else if (rotulos.Any(r => r.Length >= 3 && janela1.StartsWith(r.TrimEnd(':'), StringComparison.Ordinal)))
                    startIdx = i + 1;

                if (startIdx < 0 || startIdx >= linha.Count) continue;

                var coletados = new List<string>();
                double prevX2 = linha[startIdx - 1].X2;
                double avgH = linha.Average(w => w.Height);

                for (int j = startIdx; j < linha.Count; j++)
                {
                    var w = linha[j];
                    string normW = NormalizarBuscaOcr(w.Text);

                    // Para se houver coluna distante ou cabeçalho de coluna vizinha
                    if (coletados.Count > 0 && (w.X1 - prevX2) > avgH * 3.8)
                        break;
                    if (Regex.IsMatch(normW, @"^(NR\.?|USUARIO|COD\.?|DATA|HORA|OBSERVACAO)$"))
                        break;

                    // Ignora código numérico solto logo após "Estoque Destino 123"
                    if (coletados.Count == 0 && Regex.IsMatch(w.Text.Trim(), @"^\d{1,5}$"))
                    {
                        prevX2 = w.X2;
                        continue;
                    }

                    coletados.Add(w.Text);
                    prevX2 = w.X2;
                }

                var candidato = LimparRuidoSetor(string.Join(" ", coletados));
                if (!string.IsNullOrWhiteSpace(candidato) && candidato.Length >= 2)
                    return candidato;
            }
        }

        return null;
    }

    private static string? ProcurarSetorConhecidoNoTexto(string texto, AppConfig config)
    {
        var linhas = texto.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries);
        foreach (var linha in linhas)
        {
            string normLinha = NormalizarSetor(linha);
            foreach (var chave in config.AbreviacoesSetor.Keys)
            {
                string normChave = NormalizarSetor(chave);
                if (normChave.Length >= 5 && normLinha.Contains(normChave, StringComparison.Ordinal))
                    return chave.ToUpperInvariant();
            }
        }
        return null;
    }

    public static string? ResolverSetorAproximado(string bruto, AppConfig config)
    {
        string limpo = NormalizarSetor(bruto);
        if (string.IsNullOrWhiteSpace(limpo) || limpo == "OBSERVACAO")
            return null;

        // 1. Match exato ou substring direto
        foreach (var kv in config.AbreviacoesSetor)
        {
            string chaveNorm = NormalizarSetor(kv.Key);
            string abrevNorm = NormalizarSetor(kv.Value);
            if (limpo == chaveNorm || limpo == abrevNorm || limpo.Contains(chaveNorm, StringComparison.Ordinal))
                return kv.Key.ToUpperInvariant();
        }

        // 2. Fuzzy matching (Levenshtein) tolerante a trocas comuns de OCR
        string limpoOcr = CorrigirTrocasOcrSetor(limpo);
        string? melhorChave = null;
        double melhorScore = 0;

        foreach (var chave in config.AbreviacoesSetor.Keys)
        {
            string chaveOcr = CorrigirTrocasOcrSetor(NormalizarSetor(chave));
            double sim = CalcularSimilaridade(limpoOcr, chaveOcr);
            if (sim > melhorScore)
            {
                melhorScore = sim;
                melhorChave = chave;
            }
        }

        if (melhorChave != null && melhorScore >= 0.78)
            return melhorChave.ToUpperInvariant();

        return bruto.Trim();
    }

    public static List<List<OcrWord>> AgruparLinhasEspaciais(IReadOnlyList<OcrWord> palavras)
    {
        var ordenadas = palavras
            .Where(w => !string.IsNullOrWhiteSpace(w.Text))
            .OrderBy(w => w.CenterY)
            .ToList();

        var linhas = new List<List<OcrWord>>();
        foreach (var w in ordenadas)
        {
            var linhaAlvo = linhas.LastOrDefault();
            if (linhaAlvo != null)
            {
                double avgY = linhaAlvo.Average(x => x.CenterY);
                double avgH = linhaAlvo.Average(x => x.Height);
                if (Math.Abs(w.CenterY - avgY) <= Math.Max(6.0, avgH * 0.65))
                {
                    linhaAlvo.Add(w);
                    continue;
                }
            }
            linhas.Add([w]);
        }

        foreach (var l in linhas)
            l.Sort((a, b) => a.X1.CompareTo(b.X1));

        return linhas;
    }

    public static string? FormatarData(string? dataBruta)
    {
        if (string.IsNullOrWhiteSpace(dataBruta))
            return null;

        var limpo = dataBruta.Trim();
        var m = Regex.Match(limpo, @"^(\d{2})[/-](\d{2})(?:[/-](\d{2,4}))?$");
        if (!m.Success) return null;

        if (!int.TryParse(m.Groups[1].Value, out int dia) ||
            !int.TryParse(m.Groups[2].Value, out int mes))
            return null;

        if (dia < 1 || dia > 31 || mes < 1 || mes > 12)
            return null;

        int ano;
        if (m.Groups[3].Success)
        {
            string anoStr = m.Groups[3].Value;
            ano = anoStr.Length == 4
                ? int.Parse(anoStr, CultureInfo.InvariantCulture)
                : 2000 + int.Parse(anoStr[^2..], CultureInfo.InvariantCulture);
        }
        else
        {
            ano = DateTime.Now.Year;
        }

        if (ano < 2000 || ano > 2099)
            return null;

        // Valida existência no calendário (ex: evita 31/02)
        try
        {
            _ = new DateTime(ano, mes, dia);
        }
        catch
        {
            return null;
        }

        return $"{dia:00}-{mes:00}-{ano:0000}";
    }

    public static string RemoverAcentos(string texto)
    {
        if (string.IsNullOrEmpty(texto)) return texto;
        var norm = texto.Normalize(NormalizationForm.FormD);
        var sb = new StringBuilder(norm.Length);
        foreach (char c in norm)
        {
            if (CharUnicodeInfo.GetUnicodeCategory(c) != UnicodeCategory.NonSpacingMark)
                sb.Append(c);
        }
        return sb.ToString().Normalize(NormalizationForm.FormC);
    }

    private static string LimparNomeArquivo(string nome) =>
        Regex.Replace(nome, @"[\\/*?:""<>|\n\r]", "").Trim();

    private static string LimparRuidoSetor(string s) =>
        Regex.Replace(s.Trim(' ', ':', '-', '_', '|'), @"\s+", " ").Trim();

    private static string NormalizarBuscaOcr(string s) =>
        RemoverAcentos(s).ToUpperInvariant();

    private static string NormalizarSetor(string s)
    {
        var semAcento = RemoverAcentos(s).ToLowerInvariant();
        semAcento = Regex.Replace(semAcento, @"[^a-z0-9\s\-]", " ");
        return Regex.Replace(semAcento, @"\s+", " ").Trim();
    }

    private static string CorrigirTrocasOcrSetor(string s) =>
        s.Replace('0', 'o').Replace('1', 'i').Replace('5', 's').Replace("-", " ");

    private static double CalcularSimilaridade(string a, string b)
    {
        if (a.Length == 0 || b.Length == 0) return 0;
        if (a == b) return 1.0;
        int dist = Levenshtein(a, b);
        return 1.0 - (double)dist / Math.Max(a.Length, b.Length);
    }

    private static int Levenshtein(string s, string t)
    {
        int n = s.Length, m = t.Length;
        var d = new int[m + 1];
        for (int j = 0; j <= m; j++) d[j] = j;

        for (int i = 1; i <= n; i++)
        {
            int prev = d[0];
            d[0] = i;
            for (int j = 1; j <= m; j++)
            {
                int temp = d[j];
                int cost = s[i - 1] == t[j - 1] ? 0 : 1;
                d[j] = Math.Min(Math.Min(d[j] + 1, d[j - 1] + 1), prev + cost);
                prev = temp;
            }
        }
        return d[m];
    }
}
