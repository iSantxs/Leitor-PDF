# 📄 Leitor de PDF — Versão C# (.NET 8 + WPF)

Aplicação desktop Windows desenvolvida em **C# (.NET 8 + WPF)** para automatizar a triagem, leitura via OCR em memória, renomeação e organização de comprovantes digitalizados e folhas de etiquetagem em PDF.

---

## ✨ Funcionalidades

* **Monitoramento em Tempo Real:** detecta automaticamente novos PDFs na pasta do scanner via `FileSystemWatcher` (não recursivo, evitando loops com `__processados`) com debounce e checagem de liberação exclusiva de arquivo.
* **Motor Híbrido de Leitura e OCR em Memória (sem janelas de CMD):**
  1. **Leitura Nativa Instantânea:** extração de texto e coordenadas `(X, Y)` via **PdfPig**.
  2. **Renderização em RAM:** página renderizada em PNG sem perdas via **Windows.Data.Pdf** (sem Poppler nem arquivos temporários).
  3. **Pré-processamento de Imagem:** estiramento de contraste, alinhamento automático de folha torta (*deskew*), binarização adaptativa de Bradley e remoção de ruído (`Despeckle3x3`).
  4. **OCR em Memória:** pool de `TesseractEngine` em RAM + fallback automático para **Windows OCR nativo** (`Windows.Media.Ocr`) e verificação de rotação (`180°`, `90°`, `270°`).
  5. **Extração Inteligente:** parser por coordenadas espaciais, regex configuráveis, validação de datas reais e **Fuzzy Matching (Levenshtein)** para tolerar pequenas falhas de OCR nos nomes dos setores.
* **Módulos Suportados:**
  * Comprovantes de Saída / Transferência por Setor
  * Entrada de Produtos (Oncológicos / Controlados)
  * Empréstimos
  * Folhas de **Etiquetagem** (`{PastaEtiquetagem}/{Colaborador}/{Ano}/{Mês}/ETQ {Colaborador} {dd-MM-yyyy}.pdf`)
* **Processamento em Lote Assíncrono:** leitura paralela com barra de progresso em tempo real e sem travar a interface.
* **Janelas de Intervenção Manual:** prévia do PDF com **zoom**, navegação de páginas, visualização do texto lido pelo OCR, calendário integrado e fila sequencial sem travamentos.
* **Configurações Completas:** assistente inicial de 3 etapas, abas de pastas, padrões OCR, abreviações de setores, gerenciador interativo de colaboradores (`Adicionar`, `Editar`, `Remover`, `Ordenar`) e ajustes avançados.

---

## 🗂️ Estrutura do Projeto

```text
.
├── Models/
│   ├── AppConfig.cs                # Esquema do config.json e defaults
│   └── PdfModels.cs                # Modelos de extração, palavras e logs
├── Services/
│   ├── ConfigService.cs            # Persistência de Configuracoes/config.json e detecção de tessdata
│   ├── LogService.cs               # Gravação thread-safe em Configuracoes/logs/processados.log
│   ├── ImagePreprocessor.cs        # Deskew, contraste, Bradley threshold e despeckle
│   ├── DocumentParser.cs           # Parser espacial, regex configuráveis e fuzzy matching
│   ├── PdfOcrService.cs            # PdfPig + Windows.Data.Pdf + Tesseract Pool + Windows OCR
│   ├── FileOrganizerService.cs     # Regras de pastas, renomeação, __processados e Erros
│   ├── FolderWatcherService.cs     # Monitoramento de pasta via FileSystemWatcher
│   └── NotificationService.cs      # Toast notifications nativas em WPF
├── Views/
│   ├── MainWindow.xaml(.cs)        # Tela principal (Monitor, Lote, Histórico)
│   ├── SetupWizardWindow.xaml(.cs) # Assistente de primeiro uso (3 etapas)
│   ├── SettingsWindow.xaml(.cs)    # Configurações em 4 abas
│   ├── EtiquetagemWindow.xaml(.cs) # Registro manual de etiquetagem com preview PDF
│   └── CorrecaoManualWindow.xaml(.cs) # Correção manual de comprovantes com preview PDF
├── App.xaml(.cs)                   # Tema Unimed Light, estilos e inicialização
├── LeitorPDF.csproj
├── LeitorPDF.sln
├── compilar.bat                    # Script automatizado de build Release e empacotamento
├── .gitignore
└── README.md
```

---

## 🔨 Como Compilar

**Pré-requisito:** [.NET 8.0 SDK (x64)](https://dotnet.microsoft.com/pt-br/download/dotnet/8.0)

Execute o script na raiz do projeto:

```bat
compilar.bat
```

O script detecta automaticamente `%ProgramFiles%\dotnet\dotnet.exe`, restaura os pacotes NuGet, compila em modo **Release** (`win-x64`, `--self-contained true`, **`PublishSingleFile=true`**, `ReadyToRun`, compactado), copia a pasta `tessdata` (se encontrada no sistema) e gera:

* Executável único autossuficiente: `dist\LeitorPDF-CS\LeitorPDF.exe` *(funciona sozinho usando o Windows OCR nativo, ou com a pasta `tessdata` ao lado para usar também o Tesseract em memória)*
* Pacote compactado para distribuição: `dist\LeitorPDF-Empresa.zip`

Para rodar em desenvolvimento via CLI:

```powershell
dotnet run
```

---

## 📦 Uso em Outro Computador (Ex.: Notebook da Empresa)

1. Baixe o arquivo **`LeitorPDF-Empresa.zip`** na aba **Releases** do repositório (ou copie toda a pasta `dist\LeitorPDF-CS\`).
2. Extraia em qualquer pasta e abra **`LeitorPDF.exe`** (não requer instalação de .NET, Python, Poppler ou Tesseract).
3. Na primeira execução, conclua o assistente inicial escolhendo as pastas de Entrada e Comprovantes.
