using System.IO;
using System.Windows;
using System.Windows.Controls;
using LeitorPDF.Models;
using LeitorPDF.Services;

namespace LeitorPDF.Views;

public partial class CorrecaoManualWindow : Window
{
    private readonly string _caminhoArquivo;
    private readonly ExtractionResult _dados;
    private int _paginaAtual;
    private int _totalPaginas = 1;
    private double _zoom = 1.0;

    public ExtractionResult? Resultado { get; private set; }

    public CorrecaoManualWindow(string caminhoArquivo, ExtractionResult dados, AppConfig cfg)
    {
        InitializeComponent();
        _caminhoArquivo = caminhoArquivo;
        _dados = dados;

        TxtNomeArquivo.Text = $"Arquivo: {Path.GetFileName(caminhoArquivo)}";
        TxtCodigo.Text = dados.CodigoPedido ?? "";
        TxtOcrBruto.Text = string.IsNullOrWhiteSpace(dados.TextoBruto)
            ? "(Nenhum texto extraído automaticamente)"
            : dados.TextoBruto;

        var setores = cfg.AbreviacoesSetor.Keys
            .Select(k => k.ToUpperInvariant())
            .Distinct()
            .OrderBy(k => k)
            .ToList();

        if (setores.Count == 0)
            setores.Add("(Nenhum setor configurado)");

        CmbSetor.ItemsSource = setores;
        if (!string.IsNullOrWhiteSpace(dados.Setor))
        {
            string upper = dados.Setor.ToUpperInvariant();
            if (setores.Contains(upper))
                CmbSetor.SelectedItem = upper;
            else
                CmbSetor.Text = upper;
        }
        else
        {
            CmbSetor.SelectedIndex = 0;
        }

        if (!string.IsNullOrWhiteSpace(dados.Data))
            TxtData.Text = dados.Data.Replace('-', '/');

        Loaded += async (_, _) =>
        {
            if (string.IsNullOrWhiteSpace(TxtCodigo.Text))
                TxtCodigo.Focus();
            await CarregarPreviewAsync();
        };
    }

    private async Task CarregarPreviewAsync()
    {
        try
        {
            var (img, total) = await App.PdfOcrService.RenderizarPreviewAsync(_caminhoArquivo, _paginaAtual, 180);
            _totalPaginas = Math.Max(1, total);
            TxtPaginaInfo.Text = $"Página {_paginaAtual + 1} de {_totalPaginas}";
            BtnPagAnt.IsEnabled = _paginaAtual > 0;
            BtnPagProx.IsEnabled = _paginaAtual + 1 < _totalPaginas;

            if (img != null)
            {
                ImgPreview.Source = img;
                TxtPdfStatus.Visibility = Visibility.Collapsed;
            }
            else
            {
                TxtPdfStatus.Text = "Não foi possível renderizar o PDF.";
            }
        }
        catch (Exception ex)
        {
            TxtPdfStatus.Text = $"Erro ao carregar PDF:\n{ex.Message}";
        }
    }

    private async void BtnPagAnt_Click(object sender, RoutedEventArgs e)
    {
        if (_paginaAtual > 0)
        {
            _paginaAtual--;
            await CarregarPreviewAsync();
        }
    }

    private async void BtnPagProx_Click(object sender, RoutedEventArgs e)
    {
        if (_paginaAtual + 1 < _totalPaginas)
        {
            _paginaAtual++;
            await CarregarPreviewAsync();
        }
    }

    private void BtnZoomMais_Click(object sender, RoutedEventArgs e)
    {
        _zoom = Math.Min(3.0, _zoom + 0.25);
        PreviewScale.ScaleX = _zoom;
        PreviewScale.ScaleY = _zoom;
    }

    private void BtnZoomMenos_Click(object sender, RoutedEventArgs e)
    {
        _zoom = Math.Max(0.5, _zoom - 0.25);
        PreviewScale.ScaleX = _zoom;
        PreviewScale.ScaleY = _zoom;
    }

    private void BtnZoomReset_Click(object sender, RoutedEventArgs e)
    {
        _zoom = 1.0;
        PreviewScale.ScaleX = 1.0;
        PreviewScale.ScaleY = 1.0;
    }

    private void BtnCalendario_Click(object sender, RoutedEventArgs e)
    {
        PopupCalendario.IsOpen = !PopupCalendario.IsOpen;
    }

    private void CalendarioCtrl_SelectedDatesChanged(object? sender, SelectionChangedEventArgs e)
    {
        if (CalendarioCtrl.SelectedDate.HasValue)
        {
            TxtData.Text = CalendarioCtrl.SelectedDate.Value.ToString("dd/MM/yyyy");
            PopupCalendario.IsOpen = false;
        }
    }

    private void BtnAdicionar_Click(object sender, RoutedEventArgs e)
    {
        string codigo = TxtCodigo.Text.Trim();
        string setor = (CmbSetor.SelectedItem?.ToString() ?? CmbSetor.Text ?? "").Trim();
        string? dataNorm = DocumentParser.FormatarData(TxtData.Text);

        if (string.IsNullOrWhiteSpace(codigo))
        {
            MessageBox.Show(this, "Informe o Código do Pedido.", "Campo obrigatório", MessageBoxButton.OK, MessageBoxImage.Warning);
            TxtCodigo.Focus();
            return;
        }

        if (string.IsNullOrWhiteSpace(setor) || setor.StartsWith("(Nenhum"))
        {
            MessageBox.Show(this, "Selecione ou informe o Setor.", "Campo obrigatório", MessageBoxButton.OK, MessageBoxImage.Warning);
            CmbSetor.Focus();
            return;
        }

        if (dataNorm == null)
        {
            MessageBox.Show(this, "Informe uma data válida no formato DD/MM/AAAA.", "Data inválida", MessageBoxButton.OK, MessageBoxImage.Warning);
            TxtData.Focus();
            return;
        }

        _dados.CodigoPedido = codigo;
        _dados.Setor = setor;
        _dados.Data = dataNorm;

        Resultado = _dados;
        DialogResult = true;
        Close();
    }

    private void BtnCancelar_Click(object sender, RoutedEventArgs e)
    {
        Resultado = null;
        DialogResult = false;
        Close();
    }
}
