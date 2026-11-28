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
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --output ps4.json --mode merge --write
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

## Limites importantes para BGFT

O leitor atual da loja PS4 interpreta diretamente `name`, `size` e `title_id` (ou tenta extrair o Title ID da URL). Campos adicionais como `content_id` e `package_type` podem ser preservados no JSON pelo importador, mas o código atual do cliente não os lê nem os usa no fluxo BGFT. Portanto, importar esses campos não corrige sozinho o problema de BGFT da V0.41: isso exigirá uma alteração separada no aplicativo, com extração/validação do manifesto real do PKG e integração explícita ao fluxo de instalação.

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
