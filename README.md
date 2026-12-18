# 📄 Leitor de PDF — Gestão de Comprovantes e Etiquetagem

Aplicação desktop Windows para automatizar a leitura, triagem via OCR, renomeação e organização de comprovantes digitalizados e folhas de etiquetagem em PDF.

---

## 🗂️ Estrutura do Repositório

```text
Leitor-PDF/
├── v2-csharp/          # Versão principal em C# (.NET 8 + WPF) — mais rápida e otimizada
│   ├── Models/
│   ├── Services/
│   ├── Views/
│   ├── LeitorPDF.sln
│   ├── LeitorPDF.csproj
│   └── compilar.bat
├── v1-python/          # Versão original em Python (CustomTkinter + PyMuPDF)
└── README.md
```

---

## ✨ Funcionalidades Principais (`v2-csharp`)

* **Monitoramento em Tempo Real:** detecta automaticamente novos PDFs na pasta do scanner via `FileSystemWatcher` (não recursivo) com debounce e verificação de liberação de arquivo.
* **Leitura Híbrida e OCR em Memória:**
  1. Leitura nativa instantânea via **PdfPig** (com coordenadas espaciais);
  2. Renderização PNG em memória via **Windows.Data.Pdf** (sem Poppler / sem janelas de prompt);
  3. **Pré-processamento de imagem** (estiramento de contraste, *deskew* automático, binarização adaptativa de Bradley e remoção de ruído);
  4. **Tesseract em memória** via pool de engines + fallback automático para **Windows OCR nativo** (`Windows.Media.Ocr`) e verificação de rotação (`90°/180°/270°`);
  5. **Fuzzy Matching (Levenshtein)** para reconhecer setores mesmo com pequenas trocas de OCR.
* **Módulos Suportados:**
  * Comprovantes de Saída / Transferência por Setor
  * Entrada de Produtos (Oncológicos / Controlados)
  * Empréstimos
  * Folhas de **Etiquetagem** (com seletor configurável de colaboradores e organização `{Colaborador}/{Ano}/{Mês}/ETQ ...`)
* **Intervenção Manual Segura:** janelas dedicadas com prévia de PDF (zoom e navegação de páginas), calendário integrado e fila sequencial livre de travamentos durante lotes.
* **Configurações Completas:** assistente inicial em 3 etapas, abas de pastas, padrões OCR, abreviações de setores e gerenciador interativo de colaboradores (`Adicionar`, `Editar`, `Remover`, `Ordenar`).

---

## 📥 Como Usar no Windows (Sem Instalar Nada)

1. Acesse a aba **[Releases](https://github.com/iSantxs/Leitor-PDF/releases)** deste repositório.
2. Baixe o arquivo **`LeitorPDF-Empresa.zip`**.
3. Extraia toda a pasta em um local do seu computador e execute **`LeitorPDF.exe`**.

---

## 🔨 Como Compilar a partir do Código-Fonte (`v2-csharp`)

**Pré-requisito:** [.NET 8.0 SDK (x64)](https://dotnet.microsoft.com/pt-br/download/dotnet/8.0)

Entre na pasta `v2-csharp/` e execute:
```bat
compilar.bat
```

O script gera automaticamente o pacote portátil autossuficiente em `v2-csharp/dist/LeitorPDF-CS/` e o arquivo pronto para distribuição em `v2-csharp/dist/LeitorPDF-Empresa.zip`.

---

## 🐍 Versão Legada (`v1-python`)

O código anterior em Python (`CustomTkinter` + `PyMuPDF` + `pytesseract`) está preservado na pasta `v1-python/` para consulta ou fallback.
