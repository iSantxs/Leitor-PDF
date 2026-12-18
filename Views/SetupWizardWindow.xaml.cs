using System.IO;
using System.Windows;
using LeitorPDF.Models;
using Microsoft.Win32;

namespace LeitorPDF.Views;

public partial class SetupWizardWindow : Window
{
    private readonly AppConfig _config;
    private int _etapaAtual = 1;

    public AppConfig ConfigAtualizada => _config;

    public SetupWizardWindow(AppConfig config)
    {
        InitializeComponent();
        _config = config.Clone();

        TxtPastaEntrada.Text = _config.PastaEntrada;
        TxtPastaComprovantes.Text = _config.PastaComprovantes;
        TxtPastaErros.Text = _config.PastaErros;

        AtualizarEtapa();
    }

    private void AtualizarEtapa()
    {
        TxtEtapaIndicador.Text = $"Etapa {_etapaAtual} de 3";
        ProgressEtapa.Value = _etapaAtual;

        PanelEtapa1.Visibility = _etapaAtual == 1 ? Visibility.Visible : Visibility.Collapsed;
        PanelEtapa2.Visibility = _etapaAtual == 2 ? Visibility.Visible : Visibility.Collapsed;
        PanelEtapa3.Visibility = _etapaAtual == 3 ? Visibility.Visible : Visibility.Collapsed;

        BtnVoltar.IsEnabled = _etapaAtual > 1;
        BtnAvancar.Content = _etapaAtual switch
        {
            1 => "Começar →",
            2 => "Avançar →",
            _ => "✓  Salvar e Começar"
        };
    }

    private void BtnVoltar_Click(object sender, RoutedEventArgs e)
    {
        if (_etapaAtual > 1)
        {
            _etapaAtual--;
            AtualizarEtapa();
        }
    }

    private void BtnAvancar_Click(object sender, RoutedEventArgs e)
    {
        if (_etapaAtual == 2)
        {
            string entrada = TxtPastaEntrada.Text.Trim();
            if (string.IsNullOrWhiteSpace(entrada) || !Directory.Exists(entrada))
            {
                MessageBox.Show(this, "Selecione uma pasta de entrada válida do scanner.", "Campo obrigatório", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }
        }
        else if (_etapaAtual == 3)
        {
            string saida = TxtPastaComprovantes.Text.Trim();
            if (string.IsNullOrWhiteSpace(saida) || !Directory.Exists(saida))
            {
                MessageBox.Show(this, "Selecione uma pasta raiz de comprovantes válida.", "Campo obrigatório", MessageBoxButton.OK, MessageBoxImage.Warning);
                return;
            }

            _config.PastaEntrada = TxtPastaEntrada.Text.Trim();
            _config.PastaComprovantes = saida;
            _config.PastaErros = TxtPastaErros.Text.Trim();
            _config.Configurado = true;

            App.ConfigService.Salvar(_config);
            DialogResult = true;
            Close();
            return;
        }

        _etapaAtual++;
        AtualizarEtapa();
    }

    private void BtnProcurarEntrada_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtPastaEntrada);
    private void BtnProcurarComprovantes_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtPastaComprovantes);
    private void BtnProcurarErros_Click(object sender, RoutedEventArgs e) => EscolherPasta(TxtPastaErros);

    private void EscolherPasta(System.Windows.Controls.TextBox destino)
    {
        var dlg = new OpenFolderDialog { Title = "Selecionar pasta" };
        if (Directory.Exists(destino.Text))
            dlg.InitialDirectory = destino.Text;

        if (dlg.ShowDialog(this) == true)
            destino.Text = dlg.FolderName;
    }
}
