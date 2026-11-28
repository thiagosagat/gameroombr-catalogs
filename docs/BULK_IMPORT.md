# Importação em lote dos catálogos GAME ROOM BR

A ferramenta importa vários registros CSV para o JSON FPKGi consumido pela loja PS4. A execução padrão só mostra uma prévia; para escrever o arquivo é obrigatório usar `--write`.

## Arquivos

- Importador: `scripts/import_catalog.py`
- Modelo: `examples/bulk-import-template.csv`
- Validador: `scripts/validate_catalogs.py`
- Inspetor offline de PKG: `scripts/inspect_pkg_bgft.py`

## Colunas do CSV

| Campo | Obrigatório | Regra |
|---|---:|---|
| `pkg_url` | Sim | URL HTTPS direta terminada em `.pkg` |
| `name` | Sim | Nome não vazio |
| `size` | Sim | Tamanho exato em bytes, inteiro positivo |
| `title_id` | Não | Title ID confirmado; formato esperado pelo cliente: 4 alfanuméricos + 5 dígitos |
| `content_id` + `package_type` | Não | Para BGFT, preencher os dois juntos com dados reais extraídos do PKG |
| `pkg_file` | Com `--verify-pkg` | Caminho local do PKG no computador; usado para inspeção e nunca publicado no JSON |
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

### Inspecionar PKGs locais e preencher BGFT automaticamente

Adicione uma coluna `pkg_file` ao CSV com o caminho de cada PKG no computador. O valor é usado somente no computador e não entra no JSON publicado.

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --mode merge --verify-pkg
```

O comando lê o cabeçalho do PKG, encontra a entrada `PARAM.SFO`, extrai `CONTENT_ID` e `TITLE_ID`, mapeia o tipo interno do pacote para o valor BGFT, confere o Content ID do cabeçalho contra o do SFO, compara o tamanho real com a coluna `size` e calcula SHA-256. Se o CSV já trouxer `content_id`, `package_type` ou `title_id`, os valores precisam coincidir com o PKG. O importador preenche os campos BGFT ausentes e grava `pkg_sha256` e `pkg_inspected=true` como evidência de inspeção local.

Para gravar depois de conferir a prévia:

```bash
python scripts/import_catalog.py --input entrada.csv --catalog ps4.json --output ps4.json --mode merge --verify-pkg --write
```

A inspeção verifica metadados e tamanho; ela não substitui a validação criptográfica completa do PKG nem prova que o host remoto continuará entregando os mesmos bytes.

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
2. `content_id`: exatamente 36 caracteres A-Z, 0-9, hífen e sublinhado, conforme o tamanho do campo Content ID no cabeçalho PKG PS4. O BGFT da V0.41 aceita uma faixa mais ampla (20-48), mas o catálogo exige o tamanho real do PKG.
3. `package_type`: somente `PS4GD`, `PS4AC`, `PS4AL` ou `PS4DP`. O inspetor mapeia os códigos internos de cabeçalho `0x1A`, `0x1B`, `0x1C` e `0x1E`, respectivamente.
4. Para BGFT, `size` deve ser no mínimo 4.096 bytes.
5. Quando presente, `title_id` deve seguir o formato validado pelo cliente.
6. Se ambos os campos BGFT estiverem ausentes, o item é tratado como disponível apenas para download direto normal.

Para validar todos os registros já presentes nos catálogos com exigência BGFT:

```bash
python scripts/validate_catalogs.py --require-bgft
```

Não use essa opção para um conjunto misto que contenha itens destinados somente ao download direto.

## Limite da validação estática: provar que os dados pertencem ao PKG

As regras de formato sozinhas não provam que os valores pertencem ao arquivo PKG indicado. Use `--verify-pkg` para comparar os campos com um PKG local. A inspeção local confirma a estrutura do cabeçalho, Content ID, tipo, tamanho e correspondência do Content ID no PARAM.SFO; ela não verifica a assinatura criptográfica completa do pacote nem testa o BGFT no console.

Antes de marcar um registro como verificado para BGFT, o fluxo de revisão deve:

1. Obter o PKG de uma fonte oficial ou autorizada.
2. Preencher `pkg_file` com o caminho local do pacote e executar `--verify-pkg`. O inspetor lê o cabeçalho PKG, a tabela de entradas e `PARAM.SFO`; verifica tamanho declarado/real e Content ID do cabeçalho/SFO; mapeia o tipo interno e calcula SHA-256.
3. Se a fonte publicar SHA-256 oficial, preencher `official_sha256`; o importador compara esse valor com o hash do arquivo local.
4. Executar a validação criptográfica do PKG com a ferramenta de pacote disponível, por exemplo `PkgTool.Core pkg_validate caminho\\para\\arquivo.pkg` no OpenOrbis Toolchain.
5. Guardar o arquivo de inspeção ou os dados resultantes (versão da ferramenta, data, resultado e SHA-256) para auditoria.

**Limite que permanece:** `--verify-pkg` inspeciona o arquivo local. Ainda não baixa a URL remota para provar que ela entrega exatamente os mesmos bytes. Quando houver hash oficial, a comparação com o arquivo local dá essa referência; sem hash oficial, a igualdade entre o arquivo local e o servidor remoto ainda precisa de uma verificação de download/hash. A API BGFT também precisa ser testada no PS4: só a resposta real da API confirma que o firmware aceitou a tarefa.

## Testes

```bash
python -m unittest discover -s tests -v
python scripts/validate_catalogs.py
```

O CI executa esses testes nos Pull Requests e em atualizações na branch principal.
