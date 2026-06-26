# Leitor de PDF - Gestão de Comprovantes

Uma aplicação desktop desenvolvida em Python para automatizar a triagem, extração de dados e organização de comprovantes digitalizados (PDFs). O sistema monitora uma pasta de entrada, lê o conteúdo do PDF (nativamente ou via OCR) e move o arquivo para uma estrutura de pastas organizada com base no setor, data e código do pedido.

## 🚀 Funcionalidades

- **Monitoramento em Tempo Real:** Utiliza a biblioteca `watchdog` para monitorar a chegada de novos PDFs escaneados em uma pasta específica.
- **Extração Híbrida de Texto:** Tenta extrair o texto nativamente com `PyMuPDF`. Caso não seja possível (documentos digitalizados como imagem), aciona o OCR via `Tesseract`.
- **Identificação Automática:** Utiliza expressões regulares (Regex) configuráveis para identificar o Código do Pedido, Setor e Data do documento.
- **Organização Inteligente:** Renomeia o PDF seguindo um padrão configurável e o move para uma hierarquia estruturada (`Raiz / Ano / Mês / Setor`).
- **Correção Manual Integrada:** Caso o sistema não consiga identificar todos os campos obrigatórios, uma janela de correção é exibida, mostrando uma prévia interativa do PDF (com scroll) e permitindo a inserção manual dos dados faltantes.
- **Tratamento de Erros:** PDFs não identificados ou cancelados na triagem manual são isolados em uma pasta `Erros` e prefixados com `ERRO_`, evitando perda de documentos ou travamento do fluxo.
- **Interface Gráfica Moderna:** Desenvolvida com `customtkinter`, oferecendo uma experiência de usuário limpa, responsiva e agradável (Light Mode).
- **Notificações:** Alertas visuais integrados ao sistema operacional para informar o sucesso ou erro no processamento dos lotes.

## 🛠️ Tecnologias Utilizadas

- **[Python 3.x](https://www.python.org/)**
- **Interface Gráfica:** `customtkinter`, `tkinter`, `tkcalendar`
- **Manipulação de PDF e OCR:** `PyMuPDF (fitz)`, `pytesseract`, `pdf2image`, `Pillow`
- **Monitoramento do Sistema:** `watchdog`
- **Notificações:** `plyer`
- **Build:** `PyInstaller`

## ⚙️ Pré-requisitos

Para rodar o projeto a partir do código-fonte, é necessário ter o Python instalado e configurar algumas dependências externas:

1. **Poppler:** Necessário para o `pdf2image` converter PDFs em imagens.
2. **Tesseract OCR:** O motor de OCR para extração de texto em imagens. Lembre-se de incluir o pacote de idioma Português (`por`) durante a instalação.

*Nota: O script `instalar.bat` auxilia na configuração dessas dependências no Windows.*

## 📦 Instalação e Execução (Desenvolvimento)

1. Clone o repositório ou baixe os arquivos.
2. Execute o script de instalação para instalar as dependências do Python e configurar o Tesseract/Poppler (caso não os possua):
   ```bat
   instalar.bat
   ```
3. Para iniciar a aplicação:
   ```bat
   iniciar.bat
   ```
   *(Ou execute diretamente com `python main.py`)*

## 🖥️ Uso do Sistema

1. **Configuração Inicial:** Ao abrir o programa pela primeira vez, um *Wizard* de configuração guiará você para definir:
   - Pasta de entrada (onde o scanner salva os PDFs).
   - Pasta raiz de saída (onde os comprovantes serão organizados).
   - Pasta de erros (opcional).
2. **Monitoramento:** Na aba principal, clique em **Iniciar Monitoramento**. O sistema ficará escutando a pasta de entrada.
3. **Processamento em Lote:** É possível processar manualmente todos os arquivos que já estiverem na pasta clicando no botão "Processar todos agora".
4. **Histórico:** A aba de histórico mostra o log de atividades em tempo real, indicando sucessos, erros e avisos.

## 🔧 Configurações Avançadas

Dentro da aplicação, acessando a engrenagem de **Configurações**, é possível:
- Personalizar os padrões de busca (palavras-chave) para encontrar o Número do Pedido, Setor e Data.
- Definir o formato do nome do arquivo final (ex: `{pedido} {setor} {data}.pdf`).
- Configurar abreviações de setores para renomear os arquivos e criar as pastas corretamente.
- Escolher o DPI do OCR e o comportamento em relação ao arquivo original (apagar permanentemente ou manter uma cópia na subpasta de processados).

## 🔨 Gerando o Executável (.exe)

O projeto está configurado para ser compilado em um executável *standalone* contido em uma única pasta, facilitando a distribuição para usuários que não possuem o Python instalado.

Para gerar o build, basta executar o script:
```bat
build_exe.bat
```

Isso criará uma pasta `dist/LeitorPDF/` contendo o `LeitorPDF.exe` juntamente com as bibliotecas necessárias, incluindo os *hidden imports* fundamentais (como `tkcalendar` e `pymupdf`).
