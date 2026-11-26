# Guia do repositório — GAME ROOM BR Catálogos

## Identificação e responsabilidade

- Repositório: `thiagosagat/gameroombr-catalogs`
- Visibilidade: público.
- Branch consumida pelo cliente PS4: `main`.
- Responsabilidade: manter arquivos JSON de catálogos no formato FPKGi.
- Não contém: código-fonte do cliente PS4, aplicativo Windows Catalog Manager, site comercial ou arquivos PKG de jogos/aplicativos.

O aplicativo PS4 está no repositório privado [thiagosagat/loja-ps4](https://github.com/thiagosagat/loja-ps4). A branch de código V0.33 analisada foi `feature/v033-library-pkg-path`; o guia documental do projeto PS4 está na branch `docs/repository-guide-v033`.

## Como o sistema funciona

1. O programa que administra/publica os metadados atualiza os JSONs deste repositório. A documentação do repositório não identifica aqui o código-fonte de um utilitário Windows independente.
2. O aplicativo GAME ROOM BR PS4 obtém os JSONs por HTTPS, usando GitHub Raw.
3. Cada entrada contém uma URL direta para um arquivo PKG hospedado em outro servidor.
4. O aplicativo lê os metadados para listar os itens e usa a URL para fazer o download.

O repositório de catálogos não armazena os PKGs. Não colocar binários PKG grandes neste repositório.

## Estrutura atual de arquivos

| Arquivo | Função |
|---|---|
| `ps1.json` | Catálogo PS1 |
| `ps2.json` | Catálogo PS2 |
| `ps4.json` | Catálogo principal PS4 |
| `apps.json` | Aplicativos |
| `homebrew.json` | Itens classificados como Homebrew |
| `ps4/dlc.json` | DLCs PS4 |
| `ps4/updates.json` | Atualizações PS4 |
| `ps4/demos.json` | Demos PS4 |
| `ps4/themes.json` | Temas PS4 |
| `ps4/psp.json` | Conteúdo PSP |
| `ps4/emulators.json` | Emuladores PS4 |

A existência de um arquivo não significa que ele tenha itens. A contagem registrada no README é apenas a fotografia consultada no momento daquela revisão.

## Formato dos registros

Cada JSON deve ter objeto raiz `DATA`. Cada propriedade dentro de `DATA` usa a URL HTTPS direta do arquivo `.pkg` como chave. O valor é o objeto de metadados.

Exemplo estrutural:

```json
{
  "DATA": {
    "https://servidor-autorizado.exemplo/pacote.pkg": {
      "name": "Nome do pacote",
      "size": 123456
    }
  }
}
```

Campos obrigatórios:
- `name`: texto não vazio.
- `size`: tamanho positivo exato do arquivo em bytes.

Campos opcionais reconhecidos pelo validador incluem `title_id`, `region`, `version`, `release`, `min_fw`, `cover_url`, `developer`, `license`, `source_url` e `official_sha256`.

## Regras para cadastrar conteúdo

- Usar URL HTTPS cujo caminho termine em `.pkg`.
- Conferir o tamanho em bytes nos metadados oficiais do lançamento.
- Priorizar releases oficiais do desenvolvedor ou espelhos com autorização documentada.
- Respeitar as licenças, avisos e obrigações de disponibilização de código-fonte aplicáveis.
- Não incluir jogos comerciais, BIOS, ROMs ou outros conteúdos protegidos sem autorização.
- Não publicar senhas, tokens, cookies ou dados privados nos JSONs.

A validação estrutural não prova que o endereço remoto ainda está acessível nem que os bytes do arquivo correspondem ao tamanho ou hash informado.

## Validação e automação

O validador é `scripts/validate_catalogs.py`; os testes ficam em `tests/test_validate_catalogs.py`. O workflow `.github/workflows/validate-catalogs.yml` executa os testes e a validação nos eventos definidos em seu arquivo.

Execução local:

```bash
python -m unittest discover -s tests -v
python scripts/validate_catalogs.py
```

O validador verifica JSON, raiz `DATA`, URLs HTTPS terminadas em `.pkg`, campos obrigatórios, valores de tamanho, tipos dos campos opcionais, SHA-256 declarado e URLs duplicadas. Ele não baixa os arquivos PKG para provar disponibilidade/integridade remota.

## URLs Raw usadas pelo aplicativo

- PS1: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps1.json`
- PS2: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps2.json`
- PS4: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4.json`
- Aplicativos: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/apps.json`
- Homebrew: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/homebrew.json`
- Emuladores: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/emulators.json`
- PSP: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/psp.json`
- DLC: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/dlc.json`
- Atualizações: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/updates.json`
- Demos: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/demos.json`
- Temas: `https://raw.githubusercontent.com/thiagosagat/gameroombr-catalogs/main/ps4/themes.json`

## Relação com o gerenciador

A V0.33 do aplicativo PS4 possui uma tela interna chamada **Gerenciar Catálogos**, protegida por autenticação administrativa local. Ela testa e recarrega as fontes configuradas em `/data/gameroombr/sources.list`. Os endereços são alterados no arquivo de configuração fora da interface do PS4; a tela do console não funciona como editor de URLs.

O código dessa tela está em `thiagosagat/loja-ps4`, não neste repositório público de dados. Um aplicativo Windows Catalog Manager separado não foi identificado entre os arquivos deste repositório.

## Escopo desta documentação

Esta branch `docs/repository-guide` contém alterações documentais para revisão. A branch publicada `main` não foi modificada por este trabalho.
