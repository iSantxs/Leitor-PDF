using System.Collections.Concurrent;
using System.Collections.ObjectModel;
using System.Diagnostics;
using System.IO;
using System.Net.Http;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using LeitorPDF.Models;
using LeitorPDF.Services;

namespace LeitorPDF.Views;

public partial class MainWindow : Window
{
    private const int MaxLogLinhas = 500;

    private AppConfig _cfg;
    private FolderWatcherService? _watcher;
    private readonly ObservableCollection<LogItemView> _logs = [];
    private readonly ConcurrentDictionary<string, byte> _emProcessamento = new(StringComparer.OrdinalIgnoreCase);
    private readonly SemaphoreSlim _dialogLock = new(1, 1);

    private int _sucessos;
    private int _erros;
    private string _historicoCompleto = "";

    public MainWindow()
    {
        InitializeComponent();
        LstLog.ItemsSource = _logs;

        _cfg = App.ConfigService.Carregar();
        App.LogService.LogAdded += OnLogAdded;

        Loaded += MainWindow_Loaded;
        Closing += MainWindow_Closing;
    }

    private async void MainWindow_Loaded(object sender, RoutedEventArgs e)
    {
        TentarCarregarIcone();
        _ = CarregarLogoUnimedAsync();
        _ = VerificarMotoresOcrAsync();

        if (!ConfigService.ConfigValida(_cfg))
        {
            var wizard = new SetupWizardWindow(_cfg) { Owner = this };
            if (wizard.ShowDialog() == true)
            {
                _cfg = wizard.ConfigAtualizada;
                AplicarConfig(_cfg);
                App.LogService.Registrar("✅ Configuração concluída! Pronto para monitorar.", LogLevel.Sucesso);
            }
        }
        else
        {
            AplicarConfig(_cfg);
            if (_cfg.IniciarMonitorando)
                AlternarMonitoramento();
        }

        await Task.CompletedTask;
    }

    private void MainWindow_Closing(object? sender, System.ComponentModel.CancelEventArgs e)
    {
        _watcher?.Parar();
        _watcher?.Dispose();
    }

    private void TentarCarregarIcone()
    {
        try
        {
            string icoPath = Path.Combine(AppContext.BaseDirectory, "logo.ico");
            if (File.Exists(icoPath))
                Icon = BitmapFrame.Create(new Uri(icoPath, UriKind.Absolute));
        }
        catch
        {
            // Ignora caso não haja ícone
        }
    }

    private async Task CarregarLogoUnimedAsync()
    {
        try
        {
            string logoPath = Path.Combine(App.ConfigService.CacheDir, "logo.png");
            if (!File.Exists(logoPath))
            {
                using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
                var bytes = await http.GetByteArrayAsync("https://www.unimedvr.com.br/litoral/img/logo-nova.png");
                await File.WriteAllBytesAsync(logoPath, bytes);
            }

            if (File.Exists(logoPath))
            {
                var bmp = new BitmapImage();
                bmp.BeginInit();
                bmp.CacheOption = BitmapCacheOption.OnLoad;
                bmp.UriSource = new Uri(logoPath, UriKind.Absolute);
                bmp.EndInit();
                bmp.Freeze();

                ImgLogoUnimed.Source = bmp;
                ImgLogoUnimed.Visibility = Visibility.Visible;
            }
        }
        catch
        {
            // Sem internet ou cache ausente: apenas mantém oculto
        }
    }

    private async Task VerificarMotoresOcrAsync()
    {
        var (_, _, detalhe) = await Task.Run(() => App.PdfOcrService.VerificarMotores(_cfg));
        TxtOcrStatus.Text = detalhe;
        TxtOcrStatus.Foreground = detalhe.StartsWith("⚠")
            ? (Brush)FindResource("BrushDanger")
            : (Brush)FindResource("BrushPrimary");
    }

    private void AplicarConfig(AppConfig cfg)
    {
        TxtPastaMonitorada.Text = string.IsNullOrWhiteSpace(cfg.PastaEntrada) ? "—" : cfg.PastaEntrada;
        if (_watcher is { Ativo: true })
        {
            _watcher.Parar();
            _watcher.Dispose();
            _watcher = null;
            AtualizarStatusMonitor(false);
        }
    }

    private void AtualizarStatusMonitor(bool ativo)
    {
        if (ativo)
        {
            BtnMonitor.Content = "⏹ Parar Monitoramento";
            BtnMonitor.Style = (Style)FindResource("DangerButton");
            TxtCardStatus.Text = "● Ativo";
            TxtCardStatus.Foreground = (Brush)FindResource("BrushPrimary");
        }
        else
        {
            BtnMonitor.Content = "▶ Iniciar Monitoramento";
            BtnMonitor.Style = (Style)FindResource("PrimaryButton");
            TxtCardStatus.Text = "⏹ Parado";
            TxtCardStatus.Foreground = (Brush)FindResource("BrushDanger");
        }
    }

    private void AlternarMonitoramento()
    {
        if (_watcher is { Ativo: true })
        {
            _watcher.Parar();
            _watcher.Dispose();
            _watcher = null;
            AtualizarStatusMonitor(false);
            App.LogService.Registrar("🛑 Monitoramento parado.", LogLevel.Info);
            return;
        }

        string pasta = _cfg.PastaEntrada;
        if (string.IsNullOrWhiteSpace(pasta) || !Directory.Exists(pasta))
        {
            App.LogService.Registrar("⚠ Pasta de entrada inválida. Abra as Configurações.", LogLevel.Erro);
            return;
        }

        _watcher = new FolderWatcherService(ProcessarPdfAsync, App.LogService);
        _watcher.Iniciar(pasta);
        AtualizarStatusMonitor(true);
        App.LogService.Registrar($"▶ Monitorando: {pasta}", LogLevel.Sucesso);
    }

    private async Task ProcessarPdfAsync(string caminho)
    {
        if (!_emProcessamento.TryAdd(caminho, 0))
            return;

        var cfgSnapshot = _cfg;
        string nomeArq = Path.GetFileName(caminho);
        try
        {
            bool liberado = await FolderWatcherService.AguardarArquivoLiberadoAsync(caminho);
            if (!liberado)
            {
                App.LogService.Registrar($"⏳ Arquivo bloqueado ou removido antes da leitura: {nomeArq}", LogLevel.Aviso);
                return;
            }

            App.LogService.Registrar($"🔍 Extraindo: {nomeArq}", LogLevel.Info);
            var dados = await Task.Run(() => App.PdfOcrService.ExtrairDadosAsync(caminho, cfgSnapshot));

            if (dados.EhEtiquetagem)
            {
                var resp = await SolicitarIntervencaoNaUiAsync(caminho, dados, ehEtiquetagem: true);
                if (resp == null)
                    throw new OperationCanceledException("Etiquetagem cancelada pelo usuário.");
                dados = resp;
            }
            else if (!dados.CamposObrigatoriosPreenchidos)
            {
                var resp = await SolicitarIntervencaoNaUiAsync(caminho, dados, ehEtiquetagem: false);
                if (resp == null)
                    throw new OperationCanceledException("Correção manual cancelada pelo usuário.");
                dados = resp;
            }

            var resultado = await Task.Run(() => App.FileOrganizerService.Organizar(caminho, dados, cfgSnapshot));

            if (resultado.Sucesso)
            {
                int s = Interlocked.Increment(ref _sucessos);
                _ = Dispatcher.InvokeAsync(() => TxtCardSucesso.Text = s.ToString());
                App.LogService.Registrar($"{resultado.Mensagem} [{dados.OrigemLeitura}]", LogLevel.Sucesso);

                if (cfgSnapshot.Notificacoes)
                    App.NotificationService.Mostrar($"✓ {resultado.NomeFinal}", resultado.Setor);
            }
            else
            {
                int err = Interlocked.Increment(ref _erros);
                _ = Dispatcher.InvokeAsync(() => TxtCardErro.Text = err.ToString());
                App.LogService.Registrar(resultado.Mensagem, LogLevel.Aviso);
            }
        }
        catch (Exception ex)
        {
            int err = Interlocked.Increment(ref _erros);
            _ = Dispatcher.InvokeAsync(() => TxtCardErro.Text = err.ToString());
            App.LogService.Registrar($"❌ Erro ({nomeArq}): {ex.Message}", LogLevel.Erro);

            try
            {
                await Task.Run(() => FileOrganizerService.MoverParaErros(caminho, cfgSnapshot));
            }
            catch
            {
                // Ignora se já foi movido
            }
        }
        finally
        {
            _emProcessamento.TryRemove(caminho, out _);
        }
    }

    private async Task<ExtractionResult?> SolicitarIntervencaoNaUiAsync(string caminho, ExtractionResult dados, bool ehEtiquetagem)
    {
        // Garante apenas 1 janela manual aberta por vez sem causar deadlock em lote paralelo
        await _dialogLock.WaitAsync();
        try
        {
            return await Dispatcher.InvokeAsync(() =>
            {
                if (ehEtiquetagem)
                {
                    var win = new EtiquetagemWindow(caminho, dados, _cfg) { Owner = this };
                    return win.ShowDialog() == true ? win.Resultado : null;
                }
                else
                {
                    var win = new CorrecaoManualWindow(caminho, dados, _cfg) { Owner = this };
                    return win.ShowDialog() == true ? win.Resultado : null;
                }
            });
        }
        finally
        {
            _dialogLock.Release();
        }
    }

    private void BtnMonitor_Click(object sender, RoutedEventArgs e) => AlternarMonitoramento();

    private async void BtnLote_Click(object sender, RoutedEventArgs e)
    {
        string pasta = _cfg.PastaEntrada;
        if (string.IsNullOrWhiteSpace(pasta) || !Directory.Exists(pasta))
        {
            App.LogService.Registrar("⚠ Pasta de entrada inválida.", LogLevel.Erro);
            return;
        }

        var arquivos = Directory.GetFiles(pasta, "*.pdf", SearchOption.TopDirectoryOnly);
        if (arquivos.Length == 0)
        {
            App.LogService.Registrar("Nenhum PDF encontrado na pasta de entrada.", LogLevel.Info);
            return;
        }

        BtnLote.IsEnabled = false;
        PanelProgressoLote.Visibility = Visibility.Visible;
        ProgressLote.Maximum = arquivos.Length;
        ProgressLote.Value = 0;
        TxtProgressoLote.Text = $"Processando 0 de {arquivos.Length} arquivos...";
        App.LogService.Registrar($"🚀 Iniciando Lote: {arquivos.Length} arquivos...", LogLevel.Info);

        int concluidos = 0;
        try
        {
            int concorrencia = Math.Clamp(Environment.ProcessorCount / 2, 2, 4);
            using var sem = new SemaphoreSlim(concorrencia);

            var tasks = arquivos.Select(async arq =>
            {
                await sem.WaitAsync();
                try
                {
                    if (File.Exists(arq))
                        await ProcessarPdfAsync(arq);
                }
                finally
                {
                    sem.Release();
                    int done = Interlocked.Increment(ref concluidos);
                    await Dispatcher.InvokeAsync(() =>
                    {
                        ProgressLote.Value = done;
                        TxtProgressoLote.Text = $"Processando {done} de {arquivos.Length} arquivos...";
                    });
                }
            });

            await Task.WhenAll(tasks);
            App.LogService.Registrar("✅ Lote Concluído!", LogLevel.Sucesso);
        }
        finally
        {
            BtnLote.IsEnabled = true;
            PanelProgressoLote.Visibility = Visibility.Collapsed;
        }
    }

    private void BtnConfiguracoes_Click(object sender, RoutedEventArgs e)
    {
        var win = new SettingsWindow(_cfg) { Owner = this };
        if (win.ShowDialog() == true && win.ConfigSalva != null)
        {
            _cfg = win.ConfigSalva;
            AplicarConfig(_cfg);
            _ = VerificarMotoresOcrAsync();
            App.LogService.Registrar("⚙ Configurações atualizadas.", LogLevel.Sucesso);
        }
    }

    private void BtnNavMonitor_Click(object sender, RoutedEventArgs e) => MostrarPagina("monitor");

    private void BtnNavHistorico_Click(object sender, RoutedEventArgs e) => MostrarPagina("historico");

    private void MostrarPagina(string pagina)
    {
        bool ehMonitor = pagina == "monitor";
        PageMonitor.Visibility = ehMonitor ? Visibility.Visible : Visibility.Collapsed;
        PageHistorico.Visibility = ehMonitor ? Visibility.Collapsed : Visibility.Visible;
        TxtTituloPagina.Text = ehMonitor ? "Monitor de Pasta" : "Histórico de Processamentos";

        var primary = (Brush)FindResource("BrushPrimary");
        var activeBg = (Brush)FindResource("BrushPrimaryActive");
        var normalText = (Brush)FindResource("BrushText");

        BtnNavMonitor.Background = ehMonitor ? activeBg : Brushes.Transparent;
        BtnNavMonitor.Foreground = ehMonitor ? primary : normalText;
        BtnNavMonitor.FontWeight = ehMonitor ? FontWeights.SemiBold : FontWeights.Normal;

        BtnNavHistorico.Background = !ehMonitor ? activeBg : Brushes.Transparent;
        BtnNavHistorico.Foreground = !ehMonitor ? primary : normalText;
        BtnNavHistorico.FontWeight = !ehMonitor ? FontWeights.SemiBold : FontWeights.Normal;

        if (!ehMonitor)
            _ = CarregarHistoricoAsync();
    }

    private async Task CarregarHistoricoAsync()
    {
        _historicoCompleto = await Task.Run(() => App.LogService.LerHistorico());
        await AplicarFiltroHistoricoAsync();
    }

    private async Task AplicarFiltroHistoricoAsync()
    {
        if (string.IsNullOrWhiteSpace(_historicoCompleto))
        {
            TxtHistorico.Text = "(nenhum registro ainda)";
            return;
        }

        string filtro = TxtBuscaHistorico.Text.Trim();
        if (string.IsNullOrEmpty(filtro))
        {
            TxtHistorico.Text = _historicoCompleto;
        }
        else
        {
            string texto = _historicoCompleto;
            string filtrado = await Task.Run(() =>
            {
                var linhas = texto
                    .Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries)
                    .Where(l => l.Contains(filtro, StringComparison.OrdinalIgnoreCase));
                return string.Join(Environment.NewLine, linhas);
            });
            TxtHistorico.Text = filtrado;
        }
    }

    private async void TxtBuscaHistorico_TextChanged(object sender, System.Windows.Controls.TextChangedEventArgs e) =>
        await AplicarFiltroHistoricoAsync();

    private async void BtnAtualizarHistorico_Click(object sender, RoutedEventArgs e) =>
        await CarregarHistoricoAsync();

    private async void BtnLimparHistorico_Click(object sender, RoutedEventArgs e)
    {
        await Task.Run(() => App.LogService.LimparHistorico());
        _historicoCompleto = "";
        TxtHistorico.Text = "(histórico limpo)";
    }

    private void BtnLimparLogTela_Click(object sender, RoutedEventArgs e) => _logs.Clear();

    private void BtnAbrirPastaEntrada_Click(object sender, RoutedEventArgs e) => AbrirPastaNoExplorer(_cfg.PastaEntrada);

    private void BtnAbrirPastaSaida_Click(object sender, RoutedEventArgs e) => AbrirPastaNoExplorer(_cfg.PastaComprovantes);

    private void AbrirPastaNoExplorer(string pasta)
    {
        if (!string.IsNullOrWhiteSpace(pasta) && Directory.Exists(pasta))
        {
            Process.Start(new ProcessStartInfo(pasta) { UseShellExecute = true });
        }
        else
        {
            MessageBox.Show(this, "A pasta configurada não existe ou está vazia.", "Pasta indisponível", MessageBoxButton.OK, MessageBoxImage.Information);
        }
    }

    private void OnLogAdded(LogEntry entry)
    {
        Dispatcher.InvokeAsync(() =>
        {
            var cor = entry.Nivel switch
            {
                LogLevel.Sucesso => (Brush)FindResource("BrushPrimary"),
                LogLevel.Aviso => (Brush)FindResource("BrushWarning"),
                LogLevel.Erro => (Brush)FindResource("BrushDanger"),
                _ => (Brush)FindResource("BrushTextMuted")
            };

            if (_logs.Count >= MaxLogLinhas)
            {
                for (int i = 0; i < 50 && _logs.Count > 0; i++)
                    _logs.RemoveAt(0);
            }

            var item = new LogItemView($"[{entry.Timestamp:HH:mm:ss}]", entry.Mensagem, cor);
            _logs.Add(item);
            LstLog.ScrollIntoView(item);
        });
    }

    public sealed record LogItemView(string TimestampTexto, string Mensagem, Brush CorBrush);
}
