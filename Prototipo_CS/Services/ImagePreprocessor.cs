namespace LeitorPDF.Services;

/// <summary>
/// Pré-processamento rápido em memória (Gray8) para reduzir erros de OCR em papéis claros,
/// impressões matriciais/térmicas falhadas, sombras e folhas escaneadas tortas.
/// </summary>
public static class ImagePreprocessor
{
    public sealed record ProcessedImage(byte[] BgraPixels, int Width, int Height);

    /// <summary>
    /// Pipeline padrão: escala de cinza -> estiramento de contraste -> deskew -> despeckle -> binarização adaptativa (opcional).
    /// </summary>
    public static ProcessedImage Processar(byte[] bgra, int width, int height, bool binarizarAdaptativo, bool aplicarDeskew = true)
    {
        var gray = BgraParaGray(bgra, width, height);
        EstirarContraste(gray);

        if (aplicarDeskew)
        {
            double angle = EstimarInclinacao(gray, width, height);
            if (Math.Abs(angle) >= 0.35)
            {
                gray = RotacionarPequenoAngulo(gray, width, height, -angle);
            }
        }

        if (binarizarAdaptativo)
        {
            gray = BinarizarBradley(gray, width, height, windowRatio: 0.04, sensitivity: 0.14);
            gray = Despeckle3x3(gray, width, height);
        }
        else
        {
            // Realce suave preservando antialiasing para textos limpos
            RealcarNitidezTexto(gray);
        }

        var outBgra = GrayParaBgra(gray);
        return new ProcessedImage(outBgra, width, height);
    }

    public static ProcessedImage Rotacionar90Multiplo(byte[] bgra, int width, int height, int graus)
    {
        graus = ((graus % 360) + 360) % 360;
        if (graus == 0) return new ProcessedImage(bgra, width, height);

        int dstW = (graus == 90 || graus == 270) ? height : width;
        int dstH = (graus == 90 || graus == 270) ? width : height;
        var dst = new byte[dstW * dstH * 4];

        for (int y = 0; y < height; y++)
        {
            for (int x = 0; x < width; x++)
            {
                int nx, ny;
                switch (graus)
                {
                    case 90:
                        nx = height - 1 - y;
                        ny = x;
                        break;
                    case 180:
                        nx = width - 1 - x;
                        ny = height - 1 - y;
                        break;
                    case 270:
                        nx = y;
                        ny = width - 1 - x;
                        break;
                    default:
                        nx = x;
                        ny = y;
                        break;
                }

                int srcIdx = (y * width + x) * 4;
                int dstIdx = (ny * dstW + nx) * 4;
                dst[dstIdx] = bgra[srcIdx];
                dst[dstIdx + 1] = bgra[srcIdx + 1];
                dst[dstIdx + 2] = bgra[srcIdx + 2];
                dst[dstIdx + 3] = bgra[srcIdx + 3];
            }
        }

        return new ProcessedImage(dst, dstW, dstH);
    }

    private static byte[] BgraParaGray(byte[] bgra, int width, int height)
    {
        int len = width * height;
        var gray = new byte[len];
        for (int i = 0, p = 0; i < len; i++, p += 4)
        {
            // BGRA -> luminância ITU-R BT.601
            int b = bgra[p];
            int g = bgra[p + 1];
            int r = bgra[p + 2];
            gray[i] = (byte)((299 * r + 587 * g + 114 * b) / 1000);
        }
        return gray;
    }

    private static byte[] GrayParaBgra(byte[] gray)
    {
        var bgra = new byte[gray.Length * 4];
        for (int i = 0, p = 0; i < gray.Length; i++, p += 4)
        {
            byte v = gray[i];
            bgra[p] = v;
            bgra[p + 1] = v;
            bgra[p + 2] = v;
            bgra[p + 3] = 255;
        }
        return bgra;
    }

    private static void EstirarContraste(byte[] gray)
    {
        Span<int> hist = stackalloc int[256];
        // Amostragem rápida (cada 2 pixels) para performance
        int sampleCount = 0;
        for (int i = 0; i < gray.Length; i += 2)
        {
            hist[gray[i]]++;
            sampleCount++;
        }

        if (sampleCount == 0) return;

        int lowTarget = Math.Max(1, (int)(sampleCount * 0.01));
        int highTarget = Math.Max(lowTarget + 1, (int)(sampleCount * 0.985));

        int acc = 0, low = 0, high = 255;
        for (int v = 0; v < 256; v++)
        {
            acc += hist[v];
            if (acc >= lowTarget) { low = v; break; }
        }

        acc = 0;
        for (int v = 0; v < 256; v++)
        {
            acc += hist[v];
            if (acc >= highTarget) { high = v; break; }
        }

        if (high <= low + 10) return;

        double scale = 255.0 / (high - low);
        for (int i = 0; i < gray.Length; i++)
        {
            int val = (int)((gray[i] - low) * scale);
            gray[i] = val <= 0 ? (byte)0 : val >= 255 ? (byte)255 : (byte)val;
        }
    }

    private static void RealcarNitidezTexto(byte[] gray)
    {
        // Curva S suave para escurecer texto fraco e limpar fundo acinzentado
        for (int i = 0; i < gray.Length; i++)
        {
            byte v = gray[i];
            if (v > 210) gray[i] = 255;
            else if (v < 90) gray[i] = (byte)Math.Max(0, v - 18);
        }
    }

    private static byte[] BinarizarBradley(byte[] gray, int width, int height, double windowRatio, double sensitivity)
    {
        var output = new byte[gray.Length];
        var integral = new long[(width + 1) * (height + 1)];
        int stride = width + 1;

        for (int y = 0; y < height; y++)
        {
            long rowSum = 0;
            int grayRow = y * width;
            int intRow = (y + 1) * stride;
            int prevIntRow = y * stride;
            for (int x = 0; x < width; x++)
            {
                rowSum += gray[grayRow + x];
                integral[intRow + x + 1] = integral[prevIntRow + x + 1] + rowSum;
            }
        }

        int s = Math.Max(15, (int)(Math.Min(width, height) * windowRatio));
        int half = s / 2;
        double factor = 1.0 - sensitivity;

        for (int y = 0; y < height; y++)
        {
            int y1 = Math.Max(0, y - half);
            int y2 = Math.Min(height - 1, y + half);
            int rowOffset = y * width;

            for (int x = 0; x < width; x++)
            {
                int x1 = Math.Max(0, x - half);
                int x2 = Math.Min(width - 1, x + half);
                int count = (x2 - x1 + 1) * (y2 - y1 + 1);

                long sum = integral[(y2 + 1) * stride + (x2 + 1)]
                         - integral[y1 * stride + (x2 + 1)]
                         - integral[(y2 + 1) * stride + x1]
                         + integral[y1 * stride + x1];

                double threshold = (sum / (double)count) * factor;
                // Evita transformar áreas totalmente brancas em ruído
                if (gray[rowOffset + x] < 225 && gray[rowOffset + x] < threshold)
                    output[rowOffset + x] = 0;
                else
                    output[rowOffset + x] = 255;
            }
        }

        return output;
    }

    private static byte[] Despeckle3x3(byte[] bin, int width, int height)
    {
        var dst = (byte[])bin.Clone();
        for (int y = 1; y < height - 1; y++)
        {
            int r = y * width;
            for (int x = 1; x < width - 1; x++)
            {
                if (bin[r + x] != 0) continue;

                // Conta vizinhos pretos em janela 3x3
                int blacks = 0;
                if (bin[r - width + x - 1] == 0) blacks++;
                if (bin[r - width + x] == 0) blacks++;
                if (bin[r - width + x + 1] == 0) blacks++;
                if (bin[r + x - 1] == 0) blacks++;
                if (bin[r + x + 1] == 0) blacks++;
                if (bin[r + width + x - 1] == 0) blacks++;
                if (bin[r + width + x] == 0) blacks++;
                if (bin[r + width + x + 1] == 0) blacks++;

                if (blacks <= 1) dst[r + x] = 255;
            }
        }
        return dst;
    }

    private static double EstimarInclinacao(byte[] gray, int width, int height)
    {
        // Downsample rápido para ~500px de largura para calcular ângulo em <5ms
        int step = Math.Max(1, width / 500);
        int sw = width / step;
        int sh = height / step;
        if (sw < 60 || sh < 60) return 0;

        var darkPoints = new List<(int X, int Y)>(8192);
        for (int y = 0; y < sh; y++)
        {
            int sy = y * step;
            for (int x = 0; x < sw; x++)
            {
                if (gray[sy * width + x * step] < 140)
                    darkPoints.Add((x, y));
            }
        }

        if (darkPoints.Count < 80) return 0;

        double bestAngle = 0;
        double bestScore = -1;
        int[] rowHist = new int[sh];

        // Varredura grossa de -4.5° a +4.5°
        for (double ang = -4.5; ang <= 4.5; ang += 0.5)
        {
            double score = PontuarProjecao(darkPoints, rowHist, ang, sw, sh);
            if (score > bestScore)
            {
                bestScore = score;
                bestAngle = ang;
            }
        }

        // Refino em ±0.5°
        double center = bestAngle;
        for (double ang = center - 0.5; ang <= center + 0.5; ang += 0.2)
        {
            double score = PontuarProjecao(darkPoints, rowHist, ang, sw, sh);
            if (score > bestScore)
            {
                bestScore = score;
                bestAngle = ang;
            }
        }

        return bestAngle;
    }

    private static double PontuarProjecao(List<(int X, int Y)> points, int[] hist, double angleDeg, int w, int h)
    {
        Array.Clear(hist, 0, hist.Length);
        double rad = angleDeg * Math.PI / 180.0;
        double sin = Math.Sin(rad);
        double cos = Math.Cos(rad);
        double cx = w * 0.5;
        double cy = h * 0.5;

        foreach (var (x, y) in points)
        {
            int ny = (int)((x - cx) * sin + (y - cy) * cos + cy);
            if ((uint)ny < (uint)h)
                hist[ny]++;
        }

        double energy = 0;
        for (int i = 0; i < hist.Length; i++)
        {
            double v = hist[i];
            energy += v * v;
        }
        return energy;
    }

    private static byte[] RotacionarPequenoAngulo(byte[] gray, int width, int height, double angleDeg)
    {
        var dst = new byte[gray.Length];
        Array.Fill(dst, (byte)255);

        double rad = angleDeg * Math.PI / 180.0;
        double cos = Math.Cos(rad);
        double sin = Math.Sin(rad);
        double cx = width * 0.5;
        double cy = height * 0.5;

        for (int y = 0; y < height; y++)
        {
            double dy = y - cy;
            int rowOffset = y * width;
            for (int x = 0; x < width; x++)
            {
                double dx = x - cx;
                int sx = (int)Math.Round(dx * cos + dy * sin + cx);
                int sy = (int)Math.Round(-dx * sin + dy * cos + cy);

                if ((uint)sx < (uint)width && (uint)sy < (uint)height)
                    dst[rowOffset + x] = gray[sy * width + sx];
            }
        }

        return dst;
    }
}
