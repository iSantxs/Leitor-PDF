using System.Windows;
using LeitorPDF.Services;

namespace LeitorPDF;

public partial class App : Application
{
    public static ConfigService ConfigService { get; } = new();
    public static LogService LogService { get; } = new(ConfigService);
    public static PdfOcrService PdfOcrService { get; } = new();
    public static FileOrganizerService FileOrganizerService { get; } = new();
    public static NotificationService NotificationService { get; } = new();

    protected override void OnExit(ExitEventArgs e)
    {
        PdfOcrService.Dispose();
        base.OnExit(e);
    }
}
