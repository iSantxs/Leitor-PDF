using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Animation;
using System.Windows.Media.Effects;
using System.Windows.Threading;

namespace LeitorPDF.Services;

/// <summary>
/// Exibe notificações toast modernas no canto inferior direito sem depender de WinForms ou MSIX.
/// </summary>
public sealed class NotificationService
{
    private readonly List<Window> _ativas = [];

    public void Mostrar(string titulo, string corpo)
    {
        Application.Current?.Dispatcher.InvokeAsync(() =>
        {
            var toast = CriarJanelaToast(titulo, corpo);
            PosicionarToasts();
            toast.Show();

            var timer = new DispatcherTimer { Interval = TimeSpan.FromSeconds(4.5) };
            timer.Tick += (_, _) =>
            {
                timer.Stop();
                FecharSuave(toast);
            };
            timer.Start();
        });
    }

    private Window CriarJanelaToast(string titulo, string corpo)
    {
        var win = new Window
        {
            Width = 340,
            SizeToContent = SizeToContent.Height,
            WindowStyle = WindowStyle.None,
            AllowsTransparency = true,
            Background = Brushes.Transparent,
            Topmost = true,
            ShowInTaskbar = false,
            ShowActivated = false,
            ResizeMode = ResizeMode.NoResize
        };

        var card = new Border
        {
            Background = Brushes.White,
            CornerRadius = new CornerRadius(10),
            BorderBrush = new SolidColorBrush((Color)ColorConverter.ConvertFromString("#DCE5E0")),
            BorderThickness = new Thickness(1),
            Margin = new Thickness(10),
            Effect = new DropShadowEffect
            {
                BlurRadius = 16,
                ShadowDepth = 3,
                Opacity = 0.16,
                Color = Colors.Black
            }
        };

        var grid = new Grid();
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(5) });
        grid.ColumnDefinitions.Add(new ColumnDefinition { Width = new GridLength(1, GridUnitType.Star) });

        var accent = new Border
        {
            Background = new SolidColorBrush((Color)ColorConverter.ConvertFromString("#008A4F")),
            CornerRadius = new CornerRadius(10, 0, 0, 10)
        };
        Grid.SetColumn(accent, 0);
        grid.Children.Add(accent);

        var stack = new StackPanel { Margin = new Thickness(14, 12, 14, 12) };
        stack.Children.Add(new TextBlock
        {
            Text = "LeitorPDF — " + titulo,
            FontFamily = new FontFamily("Segoe UI"),
            FontSize = 13,
            FontWeight = FontWeights.SemiBold,
            Foreground = new SolidColorBrush((Color)ColorConverter.ConvertFromString("#1F2937")),
            TextTrimming = TextTrimming.CharacterEllipsis
        });

        if (!string.IsNullOrWhiteSpace(corpo))
        {
            stack.Children.Add(new TextBlock
            {
                Text = corpo,
                Margin = new Thickness(0, 3, 0, 0),
                FontFamily = new FontFamily("Segoe UI"),
                FontSize = 12,
                Foreground = new SolidColorBrush((Color)ColorConverter.ConvertFromString("#6B7280")),
                TextWrapping = TextWrapping.Wrap
            });
        }

        Grid.SetColumn(stack, 1);
        grid.Children.Add(stack);
        card.Child = grid;
        win.Content = card;

        win.MouseLeftButtonUp += (_, _) => FecharSuave(win);
        _ativas.Add(win);
        return win;
    }

    private void PosicionarToasts()
    {
        var area = SystemParameters.WorkArea;
        double bottom = area.Bottom - 12;

        for (int i = _ativas.Count - 1; i >= 0; i--)
        {
            var w = _ativas[i];
            w.Left = area.Right - w.Width - 12;
            double h = w.ActualHeight > 0 ? w.ActualHeight : 88;
            bottom -= h;
            w.Top = bottom;
            bottom -= 6;
        }
    }

    private void FecharSuave(Window toast)
    {
        if (!_ativas.Contains(toast)) return;
        var anim = new DoubleAnimation(1, 0, TimeSpan.FromMilliseconds(220));
        anim.Completed += (_, _) =>
        {
            _ativas.Remove(toast);
            toast.Close();
            PosicionarToasts();
        };
        toast.BeginAnimation(UIElement.OpacityProperty, anim);
    }
}
