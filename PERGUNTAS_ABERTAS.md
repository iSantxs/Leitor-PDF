# ❓ Perguntas Abertas — Para Completar a Configuração

> [!IMPORTANT]
> Estas perguntas precisam ser respondidas para que o programa consiga **ler corretamente o seu comprovante**. Sem essa informação, o OCR pode extrair o texto certo mas não saber onde está o Código do Pedido, o Setor e a Data.

---

## Pergunta 1 — Como o Código do Pedido aparece no comprovante?

O programa precisa saber o **texto que aparece imediatamente antes do número**.

**Exemplos — qual desses se parece com o seu?**

| Exemplo no documento | Rótulo a configurar |
|---|---|
| `Pedido: 12345` | `Pedido:` |
| `Nº Pedido: 12345` | `Nº Pedido:` |
| `Código do Pedido: 12345` | `Código do Pedido:` |
| `No. Requisição: 12345` | `No. Requisição:` |
| Outro formato | _(descreva aqui)_ |

**Resposta:** _______________________________________________

---

## Pergunta 2 — Como o Setor aparece no comprovante?

| Exemplo no documento | Rótulo a configurar |
|---|---|
| `Setor: TI` | `Setor:` |
| `Departamento: Recursos Humanos` | `Departamento:` |
| `Área: Financeiro` | `Área:` |
| Outro formato | _(descreva aqui)_ |

**Resposta:** _______________________________________________

---

## Pergunta 3 — Como a Data aparece no comprovante?

| Exemplo no documento | Rótulo a configurar |
|---|---|
| `Data: 24/06/2025` | `Data:` |
| `Data do Pedido: 24/06/2025` | `Data do Pedido:` |
| `Emitido em: 24/06/2025` | `Emitido em:` |
| Outro formato | _(descreva aqui)_ |

**Resposta:** _______________________________________________

---

## Pergunta 4 — Os nomes das pastas dos setores correspondem exatamente ao que aparece no comprovante?

O programa usará o setor extraído do comprovante para encontrar a pasta de destino.
Se no comprovante aparecer "TI" mas a pasta se chama "Tecnologia da Informação", será necessário um mapeamento.

- [ ] Sim, o nome no comprovante é igual ao nome da pasta
- [ ] Não — precisarei informar a correspondência

**Resposta:** _______________________________________________

---

## Como atualizar a configuração

Depois de responder as perguntas acima:

1. Abra o programa
2. Clique em **Configurações** na sidebar
3. Acesse a aba **Padrões OCR**
4. Substitua os rótulos padrão pelos rótulos reais do seu comprovante
5. Clique em **Salvar Configurações**

Você também pode editar o arquivo `config.json` diretamente com o Bloco de Notas.
Os rótulos ficam dentro da chave `"padroes"`.
