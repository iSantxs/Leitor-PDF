# LeitorPDF — Protótipo em C# (.NET 8 + WPF)

Protótipo completo reescrito em **C# (.NET 8 + WPF)** mantendo todas as funcionalidades do aplicativo original em Python, com motor de leitura/OCR em memória, redução de erros de scan e interface visual polida.

## Estrutura do Projeto

- `Models/AppConfig.cs` — Estrutura de configuração compatível com `Configuracoes/config.json`.
- `Models/PdfModels.cs` — Modelos de extração, palavras com coordenadas, organização e logs.
- `Services/ConfigService.cs` — Carregamento/salvamento do `config.json` (importa automaticamente do projeto pai na 1ª execução se existir) e detecção de `tessdata`.
- `Services/ImagePreprocessor.cs` — Escala de cinza, estiramento de contraste, **deskew** (alinhamento de folha torta), **binarização adaptativa (Bradley)** e remoção de ruído (`Despeckle3x3`).
- `Services/DocumentParser.cs` — Extração por **coordenadas espaciais (X/Y)**, regex tolerante, validação real de datas e **fuzzy matching (Levenshtein)** para nomes de setores.
- `Services/PdfOcrService.cs` — Pipeline híbrido: `PdfPig` (texto nativo) → `Windows.Data.Pdf` (renderização em memória sem Poppler) → `Tesseract` em pool de memória (sem janela CMD) → fallback `Windows.Media.Ocr` + rotação automática (90°/180°/270°).
- `Services/FileOrganizerService.cs` — Mesmas regras de renomeação e pastas (Comprovantes, Etiquetagem, `Erros`, `__processados`).
- `Services/FolderWatcherService.cs` — `FileSystemWatcher` nativo não-recursivo com debounce e verificação de trava de escrita.
- `Services/NotificationService.cs` — Notificações toast nativas em WPF.
- `Views/` — `MainWindow`, `SetupWizardWindow`, `SettingsWindow` (com CRUD interativo de colaboradores), `EtiquetagemWindow` e `CorrecaoManualWindow` (com preview PDF, zoom e paginação).

## Como executar e gerar o executável (Windows)

Requisito para compilar: **.NET 8 SDK** (`winget install Microsoft.DotNet.SDK.8`).

Na pasta `Prototipo_CS`:

```powershell
# Rodar em modo desenvolvimento
dotnet run

# Gerar pasta portátil (não precisa de .NET instalado no notebook do trabalho)
dotnet publish -c Release -r win-x64 --self-contained true -o .\dist\LeitorPDF-CS
```

> **Dica:** Se quiser usar também o Tesseract em memória sem depender apenas do OCR nativo do Windows, copie a pasta `tessdata` (com `por.traineddata` e `eng.traineddata`) para dentro de `dist\LeitorPDF-CS\tessdata` (ou mantenha o Tesseract instalado em `C:\Program Files\Tesseract-OCR`).
