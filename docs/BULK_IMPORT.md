# Importação em lote dos catálogos GAME ROOM BR

A importação em lote recebe um CSV, valida os dados e gera um JSON no formato FPKGi já consumido pela loja.

## Arquivos

- Ferramenta: `scripts/import_catalog.py`
- Modelo CSV: `examples/bulk-import-template.csv`
- Validador: `scripts/validate_catalogs.py`

## 1. Preparar o CSV

Use UTF-8 (com ou sem BOM) e mantenha estes cabeçalhos:

| Coluna | Obrigatória | Descrição |
|---|---:|---|
| `pkg_url` | Sim | URL HTTPS direta que termina em .pkg |
| `name` | Sim | Nome que será exibido |
| `size` | Sim | Tamanho exato em bytes, inteiro positivo |
| `title_id` | Não | Title ID confirmado |
| `content_id` | Não | Content ID extraído/confirmado |
| `package_type` | Não | Tipo real do pacote, quando confirmado |
| `version`, `release`, `region`, `min_fw` | Não | Metadados textuais |
| `cover_url` | Não | URL HTTPS da capa |
| `developer`, `license`, `source_url` | Não | Origem e licença |
| `official_sha256` | Não | SHA-256 oficial de 64 caracteres hexadecimais |
| `content_id` + `package_type` | Em conjunto | Dados BGFT do PKG, se confirmados; nunca inventar |

Não invente identificadores, tamanho, tipo ou hash. Deixe os campos opcionais vazios se ainda não foram confirmados. Para pacotes sem autorização de redistribuição, não inclua o item no catálogo.

## 2. Fazer uma prévia (não altera arquivos)

Na raiz deste repositório:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --mode merge
```

A prévia verifica o CSV e o catálogo resultante. Ela não grava nada.

## 3. Gerar o catálogo

Depois de revisar a prévia:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --output ps4.json --mode merge --write --require-bgft
```

- `merge`: preserva os registros existentes e atualiza/adiciona os URLs presentes no CSV.
- `replace`: substitui todo o objeto DATA pelo conteúdo do CSV. Use com cuidado.
- O mesmo URL não pode aparecer duas vezes no CSV.
- A ferramenta não baixa PKGs, não hospeda arquivos e não publica commits no GitHub.

## 4. Validar antes de publicar

```bash
python -m unittest discover -s tests -v
python scripts/validate_catalogs.py
```

Só publique o JSON depois de revisar a prévia e passar nos testes.

## Validação BGFT — regras da V0.41

A V0.41 **já lê** `content_id` e `package_type` do JSON e os passa para o BGFT. O importador não precisa mudar o formato FPKGi; precisa impedir metadados incompletos ou fora da allow-list do aplicativo.

O validador agora aplica as mesmas regras estáticas do código `app/common/bgft_manager.cpp` da branch `feature/visual-assets-integration`:

- `content_id` e `package_type` devem aparecer juntos; um campo sozinho é rejeitado.
- `content_id`: 20 a 48 caracteres, somente letras maiúsculas A-Z, números, hífen e sublinhado.
- `package_type`: somente `PS4GD`, `PS4AC`, `PS4AL` ou `PS4DP`.
- `size`: para BGFT, pelo menos 4.096 bytes.
- `title_id`, quando presente: quatro caracteres alfanuméricos maiúsculos seguidos de cinco dígitos.
- Campos ausentes de BGFT são permitidos para itens destinados somente ao download direto normal.

Para exigir que **todas as linhas novas do CSV** estejam sintaticamente prontas para BGFT:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --mode merge --require-bgft
```

Para exigir isso em todos os registros já publicados nos JSON:

```bash
python scripts/validate_catalogs.py --require-bgft
```

Não use `--require-bgft` para um catálogo misto que inclua itens deliberadamente disponíveis apenas pelo download direto.

### O que a validação estática NÃO prova

Passar nessas regras não prova que os valores foram extraídos do PKG verdadeiro. Um CSV pode conter um Content ID com formato correto, mas pertencente a outro pacote. Antes de marcar um item como pronto para BGFT, a equipe ainda precisa:

1. Obter o PKG de uma fonte oficial ou autorizada.
2. Confirmar tamanho exato e, quando disponível, SHA-256 publicado pelo responsável.
3. Inspecionar o PKG com ferramenta compatível e extrair os metadados reais do pacote.
4. Conferir que o Content ID e o tipo correspondem ao PKG inspecionado; não deduzir o tipo apenas pela extensão, pelo nome do arquivo ou por um texto fornecido pelo CSV.
5. Registrar a origem/evidência da inspeção para auditoria.

O validador atual verifica formato, campos, allow-list e limites usados pelo BGFT. Ele não baixa nem interpreta os bytes do PKG e não testa se o BGFT do console aceita aquele pacote. Essa última confirmação só ocorre no PS4, com a resposta real da API BGFT.

### Resultado esperado

- **BGFT pronto (sintaxe):** os dois campos existem e passam nas regras estáticas.
- **Somente download direto:** os dois campos estão ausentes.
- **Rejeitado:** só um campo está presente, ou algum valor viola as regras.
- **Inspeção do PKG pendente:** sintaxe aprovada, mas ainda não existe evidência de que os valores correspondem ao arquivo real.

## Formato de saída

O JSON mantém a estrutura compatível:

```json
{
  "DATA": {
    "https://servidor-autorizado.example/game.pkg": {
      "name": "Nome do item",
      "size": 123456789,
      "title_id": "CUSA00000",
      "content_id": "IV0000-EXAMPLE000_00-EXAMPLE000000000"
    }
  }
}
```

O exemplo acima é ilustrativo; não representa um pacote real.
