using System.Collections.Concurrent;
using System.IO;
using System.Runtime.InteropServices.WindowsRuntime;
using System.Windows.Media.Imaging;
using LeitorPDF.Models;
using Tesseract;
using Windows.Data.Pdf;
using Windows.Graphics.Imaging;
using Windows.Media.Ocr;
using Windows.Storage.Streams;
using PdfPigDocument = UglyToad.PdfPig.PdfDocument;
using WinBitmapDecoder = Windows.Graphics.Imaging.BitmapDecoder;
using WinBitmapEncoder = Windows.Graphics.Imaging.BitmapEncoder;
using OcrWord = LeitorPDF.Models.OcrWord;

namespace LeitorPDF.Services;

/// <summary>
/// Motor híbrido de leitura PDF e OCR:
/// 1) Extração nativa instantânea via PdfPig (com coordenadas X/Y).
/// 2) Renderização em memória via Windows.Data.Pdf (sem Poppler / sem CMD).
/// 3) Pré-processamento (deskew + contraste + despeckle + binarização adaptativa).
/// 4) Tesseract carregado em memória via pool (sem abrir tesseract.exe).
/// 5) Fallback automático com Windows.Media.Ocr e rotação automática.
/// </summary>
public sealed class PdfOcrService : IDisposable
{
    private readonly ConcurrentDictionary<string, ConcurrentBag<TesseractEngine>> _enginePool = new();
    private bool _disposed;

    public (bool TesseractOk, bool WindowsOcrOk, string Detalhe) VerificarMotores(AppConfig cfg)
    {
        string? tessdata = ConfigService.DetectarTessdata(cfg);
        bool tessOk = false;
        string detalheTess = "tessdata não encontrado";

        if (tessdata != null)
        {
            try
            {
                var eng = AlugarEngine(tessdata, cfg.IdiomaOcr);
                DevolverEngine(tessdata, cfg.IdiomaOcr, eng);
                tessOk = true;
                detalheTess = "Tesseract (Memória): OK";
            }
            catch (Exception ex)
            {
                detalheTess = $"Tesseract erro: {ex.Message}";
            }
        }

        bool winOcrOk = ObterWindowsOcrEngine() != null;
        string detalhe = tessOk
            ? (winOcrOk ? "✅ OCR Memória + WinOCR: OK" : "✅ Tesseract Memória: OK")
            : (winOcrOk ? "⚡ Windows OCR Nativo: OK (sem tessdata)" : $"⚠ OCR indisponível ({detalheTess})");

        return (tessOk, winOcrOk, detalhe);
    }

    public async Task<ExtractionResult> ExtrairDadosAsync(string caminhoPdf, AppConfig cfg, CancellationToken ct = default)
    {
        // 1. LEITURA NATIVA VIA PDFPIG
        var resultadoNativo = ExtrairTextoNativo(caminhoPdf, cfg);
        if (resultadoNativo.EhEtiquetagem || resultadoNativo.CamposObrigatoriosPreenchidos)
        {
            return resultadoNativo;
        }

        // 2. RENDERIZA PÁGINA 1 EM MEMÓRIA (SEM DISCO, SEM POPPLER)
        var render = await RenderizarPaginaBgraAsync(caminhoPdf, 0, cfg.DpiOcr, ct);
        if (render == null)
            return resultadoNativo;

        var (rawBgra, width, height) = render.Value;
        string? tessdata = ConfigService.DetectarTessdata(cfg);
        bool usarPre = cfg.UsarPreprocessamentoAvancado;

        // Passagem 1: Imagem limpa com deskew + realce de contraste (preserva antialiasing)
        var imgLimpa = usarPre
            ? ImagePreprocessor.Processar(rawBgra, width, height, binarizarAdaptativo: false, aplicarDeskew: true)
            : new ImagePreprocessor.ProcessedImage(rawBgra, width, height);

        ExtractionResult melhor = await ExecutarOcrAsync(imgLimpa, tessdata, cfg, PageSegMode.Auto, "OCR-1");

        // Se ainda for nativo com algum dado útil, preserva o que já tinha
        DocumentParser.MesclarCamposFaltantes(melhor, resultadoNativo, cfg);

        if (melhor.EhEtiquetagem || melhor.CamposObrigatoriosPreenchidos)
            return melhor;

        // Passagem 2: Binarização Adaptativa Bradley + Despeckle (excelente para papéis finos/claros/manchados)
        if (usarPre)
        {
            var imgBin = ImagePreprocessor.Processar(rawBgra, width, height, binarizarAdaptativo: true, aplicarDeskew: true);
            var resBin = await ExecutarOcrAsync(imgBin, tessdata, cfg, PageSegMode.Auto, "OCR-Adaptativo");
            DocumentParser.MesclarCamposFaltantes(melhor, resBin, cfg);

            if (!melhor.EhEtiquetagem && !melhor.CamposObrigatoriosPreenchidos && resBin.TextoBruto.Trim().Length < 50)
            {
                var resSparse = await ExecutarOcrAsync(imgBin, tessdata, cfg, PageSegMode.SparseText, "OCR-Sparse");
                DocumentParser.MesclarCamposFaltantes(melhor, resSparse, cfg);
            }
        }

        // Passagem 3: Fallback com Windows.Media.Ocr nativo (visão diferente de tabela/fonte)
        if (!melhor.EhEtiquetagem && !melhor.CamposObrigatoriosPreenchidos && cfg.UsarWindowsOcrFallback)
        {
            var resWin = await ExecutarWindowsOcrAsync(imgLimpa, cfg);
            if (resWin != null)
                DocumentParser.MesclarCamposFaltantes(melhor, resWin, cfg);
        }

        // Passagem 4: Verificação de folha girada (180°, 90°, 270°) se quase nada foi lido
        if (!melhor.EhEtiquetagem && !melhor.CamposObrigatoriosPreenchidos && melhor.TextoBruto.Trim().Length < 45)
        {
            foreach (int angulo in new[] { 180, 90, 270 })
            {
                ct.ThrowIfCancellationRequested();
                var rot = ImagePreprocessor.Rotacionar90Multiplo(imgLimpa.BgraPixels, imgLimpa.Width, imgLimpa.Height, angulo);
                var resRot = await ExecutarOcrAsync(rot, tessdata, cfg, PageSegMode.Auto, $"OCR-Rot{angulo}");
                if (resRot.TextoBruto.Trim().Length > melhor.TextoBruto.Trim().Length)
                {
                    DocumentParser.MesclarCamposFaltantes(melhor, resRot, cfg);
                    if (melhor.EhEtiquetagem || melhor.CamposObrigatoriosPreenchidos)
                        break;
                }
            }
        }

        return melhor;
    }

    public async Task<(BitmapImage? Image, int TotalPaginas)> RenderizarPreviewAsync(string caminhoPdf, int pageIndex, double dpi = 160)
    {
        await using var fs = new FileStream(caminhoPdf, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        using var ras = fs.AsRandomAccessStream();
        var doc = await PdfDocument.LoadFromStreamAsync(ras);
        int total = (int)doc.PageCount;
        if (total == 0) return (null, 0);

        uint idx = (uint)Math.Clamp(pageIndex, 0, total - 1);
        using var page = doc.GetPage(idx);

        double scale = dpi / 96.0;
        var options = new PdfPageRenderOptions
        {
            DestinationWidth = Math.Max(200u, (uint)Math.Round(page.Size.Width * scale)),
            DestinationHeight = Math.Max(200u, (uint)Math.Round(page.Size.Height * scale)),
            BitmapEncoderId = WinBitmapEncoder.PngEncoderId
        };

        using var outRas = new InMemoryRandomAccessStream();
        await page.RenderToStreamAsync(outRas, options);
        outRas.Seek(0);

        var bmp = new BitmapImage();
        bmp.BeginInit();
        bmp.CacheOption = BitmapCacheOption.OnLoad;
        bmp.StreamSource = outRas.AsStreamForRead();
        bmp.EndInit();
        bmp.Freeze();

        return (bmp, total);
    }

    private static ExtractionResult ExtrairTextoNativo(string caminhoPdf, AppConfig cfg)
    {
        try
        {
            using var doc = PdfPigDocument.Open(caminhoPdf);
            if (doc.NumberOfPages == 0)
                return new ExtractionResult { OrigemLeitura = "Nativo-Vazio" };

            var page = doc.GetPage(1);
            string texto = page.Text ?? "";
            if (texto.Trim().Length < 40)
                return new ExtractionResult { OrigemLeitura = "Nativo-Insuficiente" };

            double pageH = page.Height;
            var palavras = page.GetWords()
                .Select(w => new OcrWord
                {
                    Text = w.Text,
                    X1 = w.BoundingBox.Left,
                    X2 = w.BoundingBox.Right,
                    Y1 = pageH - w.BoundingBox.Top,
                    Y2 = pageH - w.BoundingBox.Bottom,
                    Confidence = 100f
                })
                .ToList();

            return DocumentParser.Analisar(texto, palavras, cfg, "PDF-Nativo", 100.0);
        }
        catch
        {
            return new ExtractionResult { OrigemLeitura = "Nativo-Erro" };
        }
    }

    private static async Task<(byte[] Bgra, int Width, int Height)?> RenderizarPaginaBgraAsync(
        string caminhoPdf, uint pageIndex, int dpi, CancellationToken ct)
    {
        await using var fs = new FileStream(caminhoPdf, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);
        using var ras = fs.AsRandomAccessStream();
        var doc = await PdfDocument.LoadFromStreamAsync(ras);
        if (pageIndex >= doc.PageCount) return null;

        ct.ThrowIfCancellationRequested();
        using var page = doc.GetPage(pageIndex);

        int safeDpi = Math.Clamp(dpi, 150, 600);
        double scale = safeDpi / 96.0;
        var options = new PdfPageRenderOptions
        {
            DestinationWidth = Math.Max(300u, (uint)Math.Round(page.Size.Width * scale)),
            DestinationHeight = Math.Max(300u, (uint)Math.Round(page.Size.Height * scale)),
            BitmapEncoderId = WinBitmapEncoder.PngEncoderId
        };

        using var outRas = new InMemoryRandomAccessStream();
        await page.RenderToStreamAsync(outRas, options);
        outRas.Seek(0);

        var decoder = await WinBitmapDecoder.CreateAsync(outRas);
        var pixelData = await decoder.GetPixelDataAsync(
            BitmapPixelFormat.Bgra8,
            BitmapAlphaMode.Premultiplied,
            new BitmapTransform(),
            ExifOrientationMode.RespectExifOrientation,
            ColorManagementMode.DoNotColorManage);

        return (pixelData.DetachPixelData(), (int)decoder.PixelWidth, (int)decoder.PixelHeight);
    }

    private async Task<ExtractionResult> ExecutarOcrAsync(
        ImagePreprocessor.ProcessedImage img,
        string? tessdata,
        AppConfig cfg,
        PageSegMode psm,
        string origem)
    {
        if (tessdata != null)
        {
            try
            {
                var pngBytes = await CodificarPngEmMemoriaAsync(img.BgraPixels, img.Width, img.Height, cfg.DpiOcr);
                var engine = AlugarEngine(tessdata, cfg.IdiomaOcr);
                try
                {
                    using var pix = Pix.LoadFromMemory(pngBytes);
                    using var page = engine.Process(pix, psm);
                    string texto = page.GetText() ?? "";

                    var palavras = new List<OcrWord>();
                    double sumConf = 0;
                    int countConf = 0;

                    using var iter = page.GetIterator();
                    iter.Begin();
                    do
                    {
                        string? word = iter.GetText(PageIteratorLevel.Word);
                        if (string.IsNullOrWhiteSpace(word)) continue;

                        float conf = iter.GetConfidence(PageIteratorLevel.Word);
                        sumConf += conf;
                        countConf++;

                        if (iter.TryGetBoundingBox(PageIteratorLevel.Word, out var box))
                        {
                            palavras.Add(new OcrWord
                            {
                                Text = word.Trim(),
                                X1 = box.X1,
                                Y1 = box.Y1,
                                X2 = box.X2,
                                Y2 = box.Y2,
                                Confidence = conf
                            });
                        }
                    } while (iter.Next(PageIteratorLevel.Word));

                    double mediaConf = countConf > 0 ? sumConf / countConf : 0;
                    return DocumentParser.Analisar(texto, palavras, cfg, origem, mediaConf);
                }
                finally
                {
                    DevolverEngine(tessdata, cfg.IdiomaOcr, engine);
                }
            }
            catch
            {
                // Cai para Windows OCR se Tesseract falhar
            }
        }

        if (cfg.UsarWindowsOcrFallback)
        {
            var win = await ExecutarWindowsOcrAsync(img, cfg);
            if (win != null) return win;
        }

        return new ExtractionResult { OrigemLeitura = origem };
    }

    private static async Task<ExtractionResult?> ExecutarWindowsOcrAsync(ImagePreprocessor.ProcessedImage img, AppConfig cfg)
    {
        var engine = ObterWindowsOcrEngine();
        if (engine == null) return null;

        try
        {
            using var sb = new SoftwareBitmap(BitmapPixelFormat.Bgra8, img.Width, img.Height, BitmapAlphaMode.Premultiplied);
            sb.CopyFromBuffer(img.BgraPixels.AsBuffer());
            var ocrResult = await engine.RecognizeAsync(sb);

            var palavras = new List<OcrWord>();
            foreach (var line in ocrResult.Lines)
            {
                foreach (var w in line.Words)
                {
                    palavras.Add(new OcrWord
                    {
                        Text = w.Text,
                        X1 = w.BoundingRect.X,
                        Y1 = w.BoundingRect.Y,
                        X2 = w.BoundingRect.X + w.BoundingRect.Width,
                        Y2 = w.BoundingRect.Y + w.BoundingRect.Height,
                        Confidence = 90f
                    });
                }
            }

            return DocumentParser.Analisar(ocrResult.Text ?? "", palavras, cfg, "Windows-OCR", 90.0);
        }
        catch
        {
            return null;
        }
    }

    private static OcrEngine? ObterWindowsOcrEngine()
    {
        try
        {
            return OcrEngine.TryCreateFromLanguage(new Windows.Globalization.Language("pt-BR"))
                ?? OcrEngine.TryCreateFromUserProfileLanguages();
        }
        catch
        {
            return null;
        }
    }

    private static async Task<byte[]> CodificarPngEmMemoriaAsync(byte[] bgra, int width, int height, double dpi)
    {
        using var ras = new InMemoryRandomAccessStream();
        var encoder = await WinBitmapEncoder.CreateAsync(WinBitmapEncoder.PngEncoderId, ras);
        encoder.SetPixelData(
            BitmapPixelFormat.Bgra8,
            BitmapAlphaMode.Premultiplied,
            (uint)width,
            (uint)height,
            dpi,
            dpi,
            bgra);
        await encoder.FlushAsync();

        ras.Seek(0);
        using var ms = new MemoryStream();
        await ras.AsStreamForRead().CopyToAsync(ms);
        return ms.ToArray();
    }

    private TesseractEngine AlugarEngine(string tessdata, string idioma)
    {
        string key = $"{tessdata}|{idioma}";
        var bag = _enginePool.GetOrAdd(key, _ => new ConcurrentBag<TesseractEngine>());
        if (bag.TryTake(out var engine))
            return engine;

        try
        {
            return new TesseractEngine(tessdata, idioma, EngineMode.Default);
        }
        catch
        {
            // Fallback se um dos idiomas (ex: eng) não existir na pasta tessdata
            if (idioma.Contains('+'))
            {
                string primeiro = idioma.Split('+')[0].Trim();
                return new TesseractEngine(tessdata, primeiro, EngineMode.Default);
            }
            throw;
        }
    }

    private void DevolverEngine(string tessdata, string idioma, TesseractEngine engine)
    {
        if (_disposed)
        {
            engine.Dispose();
            return;
        }
        string key = $"{tessdata}|{idioma}";
        _enginePool.GetOrAdd(key, _ => new ConcurrentBag<TesseractEngine>()).Add(engine);
    }

    public void Dispose()
    {
        if (_disposed) return;
        _disposed = true;
        foreach (var bag in _enginePool.Values)
        {
            while (bag.TryTake(out var engine))
                engine.Dispose();
        }
        _enginePool.Clear();
    }
}
