# Importação em lote dos catálogos GAME ROOM BR

A ferramenta importa vários registros CSV para o JSON FPKGi consumido pela loja PS4. A execução padrão só mostra uma prévia; para escrever o arquivo é obrigatório usar `--write`.

## Arquivos

- Importador: `scripts/import_catalog.py`
- Modelo: `examples/bulk-import-template.csv`
- Validador: `scripts/validate_catalogs.py`

## Colunas do CSV

| Campo | Obrigatório | Regra |
|---|---:|---|
| `pkg_url` | Sim | URL HTTPS direta terminada em `.pkg` |
| `name` | Sim | Nome não vazio |
| `size` | Sim | Tamanho exato em bytes, inteiro positivo |
| `title_id` | Não | Title ID confirmado; formato esperado pelo cliente: 4 alfanuméricos + 5 dígitos |
| `content_id` + `package_type` | Não | Para BGFT, preencher os dois juntos com dados reais extraídos do PKG |
| `version`, `release`, `region`, `min_fw` | Não | Metadados textuais |
| `cover_url` | Não | URL HTTPS da capa |
| `developer`, `license`, `source_url` | Não | Origem e licença |
| `official_sha256` | Não | SHA-256 publicado oficialmente, 64 caracteres hexadecimais |

Nunca invente tamanho, Content ID, tipo de pacote ou hash. Deixe os campos BGFT vazios quando não houver inspeção confiável do PKG. Itens sem os metadados BGFT podem continuar disponíveis pelo download direto normal.

## Prévia de importação

Para mesclar registros, preservando os que já estão cadastrados:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --mode merge
```

Para exigir que todos os registros novos estejam sintaticamente prontos para BGFT:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --mode merge --require-bgft
```

As duas execuções acima são apenas prévias e não alteram arquivos.

## Gravar o JSON depois de revisar a prévia

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --output ps4.json --mode merge --write
```

Para exigir metadados BGFT nas linhas novas, acrescente `--require-bgft` ao comando.

- `merge`: preserva registros existentes e adiciona/atualiza URLs do CSV.
- `replace`: substitui todo o objeto `DATA`; use somente quando realmente quiser reconstruir o catálogo.
- URLs duplicadas dentro do mesmo CSV são rejeitadas.
- A ferramenta não baixa nem hospeda PKGs e não publica commits no GitHub.

## Regras estáticas BGFT compatíveis com a V0.41

O leitor V0.41 já interpreta `content_id` e `package_type` no JSON. O importador e validador aplicam as regras encontradas em `app/common/bgft_manager.cpp` da branch `feature/visual-assets-integration`:

1. `content_id` e `package_type` devem aparecer juntos; se só um for preenchido, a entrada é rejeitada.
2. `content_id`: 20 a 48 caracteres, apenas A-Z, 0-9, hífen e sublinhado.
3. `package_type`: somente `PS4GD`, `PS4AC`, `PS4AL` ou `PS4DP`.
4. Para BGFT, `size` deve ser no mínimo 4.096 bytes.
5. Quando presente, `title_id` deve seguir o formato validado pelo cliente.
6. Se ambos os campos BGFT estiverem ausentes, o item é tratado como disponível apenas para download direto normal.

Para validar todos os registros já presentes nos catálogos com exigência BGFT:

```bash
python scripts/validate_catalogs.py --require-bgft
```

Não use essa opção para um conjunto misto que contenha itens destinados somente ao download direto.

## Limite da validação estática: provar que os dados pertencem ao PKG

As regras acima conferem formato e compatibilidade com o allow-list do código; **não provam que os valores foram extraídos do arquivo PKG indicado**. Uma string pode ter formato válido e ainda pertencer a outro pacote.

Antes de marcar um registro como verificado para BGFT, o fluxo de revisão deve:

1. Obter o PKG de uma fonte oficial ou autorizada.
2. Confirmar o tamanho real do arquivo e comparar com `size`.
3. Calcular SHA-256 do arquivo quando possível e comparar com o hash oficial publicado, se houver.
4. Inspecionar os metadados reais do PKG com uma ferramenta compatível, identificando Content ID e categoria/tipo.
5. Comparar os metadados extraídos com `content_id` e `package_type` no CSV.
6. Guardar a evidência da inspeção (nome/versão da ferramenta, data, resultado e hash do arquivo) para auditoria.

O importador atual não baixa nem inspeciona os bytes do PKG. A API BGFT do console também precisa ser testada no PS4: só a resposta real da API confirma que o firmware aceitou a tarefa.

## Testes

```bash
python -m unittest discover -s tests -v
python scripts/validate_catalogs.py
```

O CI executa esses testes nos Pull Requests e em atualizações na branch principal.
