using System.Collections.ObjectModel;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using LeitorPDF.Models;
using Microsoft.Win32;

namespace LeitorPDF.Views;

public partial class SettingsWindow : Window
{
    private readonly AppConfig _cfg;
    private readonly ObservableCollection<string> _colaboradores = [];

    public AppConfig? ConfigSalva { get; private set; }

    public SettingsWindow(AppConfig configAtual)
    {
        InitializeComponent();
        _cfg = configAtual.Clone();
        CarregarCampos();
    }

    private void CarregarCampos()
    {
        TxtEntrada.Text = _cfg.PastaEntrada;
        TxtComprovantes.Text = _cfg.PastaComprovantes;
        TxtEtiquetagem.Text = _cfg.PastaEtiquetagem;
        TxtErros.Text = _cfg.PastaErros;
        ChkApagarAposEscanear.IsChecked = _cfg.ApagarAposEscanear;
        ChkOrganizarPorData.IsChecked = _cfg.OrganizarPorData;

        TxtPadroesPedido.Text = string.Join(Environment.NewLine, _cfg.Padroes.CodigoPedido);
        TxtPadroesSetor.Text = string.Join(Environment.NewLine, _cfg.Padroes.Setor);
        TxtPadroesData.Text = string.Join(Environment.NewLine, _cfg.Padroes.Data);
        TxtAbreviacoes.Text = string.Join(Environment.NewLine, _cfg.AbreviacoesSetor.Select(kv => $"{kv.Key}={kv.Value}"));

        _colaboradores.Clear();
        foreach (var colab in _cfg.ColaboradoresEtiquetagem)
            _colaboradores.Add(colab);
        LstColaboradores.ItemsSource = _colaboradores;

        TxtTesseractCmd.Text = _cfg.TesseractCmd;
        TxtFormatoNome.Text = _cfg.FormatoNomeArquivo;
        TxtDpi.Text = _cfg.DpiOcr.ToString();
        TxtIdioma.Text = _cfg.IdiomaOcr;
        ChkNotificacoes.IsChecked = _cfg.Notificacoes;
        ChkAutoStart.IsChecked = _cfg.IniciarMonitorando;
        ChkPreprocessamento.IsChecked = _cfg.UsarPreprocessamentoAvancado;
        ChkWindowsOcr.IsChecked = _cfg.UsarWindowsOcrFallback;
    }

    private void BtnPastaEntrada_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtEntrada);
    private void BtnPastaComprovantes_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtComprovantes);
    private void BtnPastaEtiquetagem_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtEtiquetagem);
    private void BtnPastaErros_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtErros);

    private void EscolherPasta(TextBox destino)
    {
        var dlg = new OpenFolderDialog { Title = "Selecionar pasta" };
        if (Directory.Exists(destino.Text))
            dlg.InitialDirectory = destino.Text;
        if (dlg.ShowDialog(this) == true)
            destino.Text = dlg.FolderName;
    }

    private void BtnProcurarTess_Click(object sender, RoutedEventArgs e)
    {
        var dlg = new OpenFileDialog
        {
            Title = "Selecionar tesseract.exe",
            Filter = "Executáveis (*.exe)|*.exe|Todos os arquivos (*.*)|*.*"
        };
        if (dlg.ShowDialog(this) == true)
            TxtTesseractCmd.Text = dlg.FileName;
    }

    private void LstColaboradores_SelectionChanged(object sender, SelectionChangedEventArgs e)
    {
        if (LstColaboradores.SelectedItem is string nome)
            TxtNovoColaborador.Text = nome;
    }

    private void BtnAddColaborador_Click(object sender, RoutedEventArgs e)
    {
        string nome = TxtNovoColaborador.Text.Trim();
        if (string.IsNullOrWhiteSpace(nome)) return;

        if (!_colaboradores.Any(c => c.Equals(nome, StringComparison.OrdinalIgnoreCase)))
        {
            _colaboradores.Add(nome);
            TxtNovoColaborador.Clear();
        }
    }

    private void BtnEditarColaborador_Click(object sender, RoutedEventArgs e)
    {
        int idx = LstColaboradores.SelectedIndex;
        string novo = TxtNovoColaborador.Text.Trim();
        if (idx < 0 || string.IsNullOrWhiteSpace(novo)) return;

        _colaboradores[idx] = novo;
        LstColaboradores.SelectedIndex = idx;
    }

    private void BtnRemoverColaborador_Click(object sender, RoutedEventArgs e)
    {
        int idx = LstColaboradores.SelectedIndex;
        if (idx >= 0)
        {
            _colaboradores.RemoveAt(idx);
            TxtNovoColaborador.Clear();
        }
    }

    private void BtnSubirColaborador_Click(object sender, RoutedEventArgs e)
    {
        int idx = LstColaboradores.SelectedIndex;
        if (idx > 0)
        {
            _colaboradores.Move(idx, idx - 1);
            LstColaboradores.SelectedIndex = idx - 1;
        }
    }

    private void BtnDescerColaborador_Click(object sender, RoutedEventArgs e)
    {
        int idx = LstColaboradores.SelectedIndex;
        if (idx >= 0 && idx < _colaboradores.Count - 1)
        {
            _colaboradores.Move(idx, idx + 1);
            LstColaboradores.SelectedIndex = idx + 1;
        }
    }

    private void BtnSalvar_Click(object sender, RoutedEventArgs e)
    {
        if (!int.TryParse(TxtDpi.Text.Trim(), out int dpi) || dpi < 100 || dpi > 600)
        {
            MessageBox.Show(this, "DPI deve ser um número inteiro entre 100 e 600 (ex: 350).", "Erro", MessageBoxButton.OK, MessageBoxImage.Error);
            return;
        }

        _cfg.Configurado = true;
        _cfg.PastaEntrada = TxtEntrada.Text.Trim();
        _cfg.PastaComprovantes = TxtComprovantes.Text.Trim();
        _cfg.PastaEtiquetagem = TxtEtiquetagem.Text.Trim();
        _cfg.PastaErros = TxtErros.Text.Trim();
        _cfg.ApagarAposEscanear = ChkApagarAposEscanear.IsChecked ?? true;
        _cfg.OrganizarPorData = ChkOrganizarPorData.IsChecked ?? true;

        _cfg.Padroes.CodigoPedido = LerLinhas(TxtPadroesPedido.Text);
        _cfg.Padroes.Setor = LerLinhas(TxtPadroesSetor.Text);
        _cfg.Padroes.Data = LerLinhas(TxtPadroesData.Text);

        var abrev = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
        foreach (var linha in LerLinhas(TxtAbreviacoes.Text))
        {
            int eq = linha.IndexOf('=');
            if (eq > 0)
            {
                string k = linha[..eq].Trim();
                string v = linha[(eq + 1)..].Trim();
                if (!string.IsNullOrWhiteSpace(k))
                    abrev[k] = v;
            }
        }
        _cfg.AbreviacoesSetor = abrev;

        _cfg.ColaboradoresEtiquetagem = _colaboradores.Where(c => !string.IsNullOrWhiteSpace(c)).ToList();
        _cfg.TesseractCmd = TxtTesseractCmd.Text.Trim();
        _cfg.FormatoNomeArquivo = string.IsNullOrWhiteSpace(TxtFormatoNome.Text) ? "{pedido} {setor} {data}" : TxtFormatoNome.Text.Trim();
        _cfg.DpiOcr = dpi;
        _cfg.IdiomaOcr = string.IsNullOrWhiteSpace(TxtIdioma.Text) ? "por+eng" : TxtIdioma.Text.Trim();
        _cfg.Notificacoes = ChkNotificacoes.IsChecked ?? true;
        _cfg.IniciarMonitorando = ChkAutoStart.IsChecked ?? false;
        _cfg.UsarPreprocessamentoAvancado = ChkPreprocessamento.IsChecked ?? true;
        _cfg.UsarWindowsOcrFallback = ChkWindowsOcr.IsChecked ?? true;

        App.ConfigService.Salvar(_cfg);
        ConfigSalva = _cfg;

        MessageBox.Show(this, "As configurações foram salvas com sucesso!", "Configurações salvas", MessageBoxButton.OK, MessageBoxImage.Information);
        DialogResult = true;
        Close();
    }

    private void BtnCancelar_Click(object sender, RoutedEventArgs e)
    {
        DialogResult = false;
        Close();
    }

    private static List<string> LerLinhas(string texto) =>
        texto.Split(['\r', '\n'], StringSplitOptions.RemoveEmptyEntries)
             .Select(l => l.Trim())
             .Where(l => l.Length > 0)
             .ToList();
}
