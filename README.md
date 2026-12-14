<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo.svg">
  <img src="docs/brand/logo-dark.svg" alt="álbuns" width="340">
</picture>

<br><br>

**Uma variação do álbuns com back-end: contas de usuário, vitrine pública por pessoa, banco de dados e um painel de análise do gosto musical.**

Esta não é a versão base do projeto. O álbuns original e as outras variações estão em [Sobre o projeto](#sobre-o-projeto).

[**Ver a vitrine**](https://luanchr.github.io/albuns-api/) · [**Ver o painel de análise**](https://albuns-api-chr.streamlit.app)

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?logo=sqlalchemy&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white)
![testes](https://img.shields.io/badge/testes-84%20passando-0A9EDC?logo=pytest&logoColor=white)
[![CI](https://github.com/LuanCHR/albuns-api/actions/workflows/tests.yml/badge.svg)](https://github.com/LuanCHR/albuns-api/actions)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-green)

</div>

## Sumário

- [Sobre o projeto](#sobre-o-projeto)
- [A limitação do Spotify](#a-limitação-do-spotify)
- [O que funciona hoje](#o-que-funciona-hoje)
- [A vitrine](#a-vitrine)
- [Painel de análise](#painel-de-análise)
- [A API](#a-api)
- [Tecnologias](#tecnologias)
- [Arquitetura](#arquitetura)
- [Modelo de dados](#modelo-de-dados)
- [Decisões técnicas](#decisões-técnicas)
- [Como executar](#como-executar)
- [Testes e qualidade](#testes-e-qualidade)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Identidade visual](#identidade-visual)
- [Autor](#autor)
- [Licença](#licença)

## Sobre o projeto

O **álbuns** é o meu site de playlists do Spotify: as minhas playlists mostradas como capas de disco, com a lista de faixas ao abrir cada uma. Ele existe em mais de uma versão:

| Projeto | O que é |
|---|---|
| [**álbuns**](https://github.com/LuanCHR/albuns) ([site](https://luanchr.github.io/albuns/)) | **A versão base.** O meu site pessoal, e o que continuo desenvolvendo. |
| [álbuns · discografia](https://github.com/LuanCHR/albuns-discografia) | Uma variação: explorador de discografia, com o visual do álbuns. |
| **álbuns · api** (este repositório) | Uma variação: como seria o álbuns como serviço, com back-end, contas e uma vitrine pública por pessoa. |

**Este repositório não é a versão base.** Ele nasceu da pergunta "e se qualquer pessoa pudesse ter a própria vitrine?", e serviu para construir e documentar a parte de back-end: API, banco, autenticação, testes e um painel de análise. A ideia esbarrou em limites do Spotify (veja [A limitação do Spotify](#a-limitação-do-spotify)), então o álbuns original segue sendo o projeto principal.

Foi pensado como o tipo de serviço que se espera de uma vaga júnior de back-end: dados validados, regras de acesso claras, banco versionado por migrações, testes e execução em contêiner.

| Competência | Onde aparece |
|---|---|
| API REST | FastAPI com documentação automática em `/docs` (Swagger) |
| Banco relacional | SQLAlchemy 2, restrições de integridade e migrações com Alembic; SQLite para desenvolver, PostgreSQL para produção |
| Autenticação e autorização | Senhas com scrypt, tokens JWT e isolamento de dados por usuário |
| Análise de dados | pandas: décadas, artistas, adições por mês e similaridade entre playlists |
| Front-end | Página única sem frameworks (HTML, CSS e JavaScript), servida pela própria API: vitrine pública, detalhe da playlist e painel de importação |
| Visualização | Painel em Streamlit com gráficos Plotly e visual próprio |
| Qualidade | 84 testes, verificação de migrações e integração contínua (inclui PostgreSQL) |
| Infraestrutura | Dockerfile e `docker-compose` com API e banco |

> **Sobre os dados.** Os exemplos de código e o painel usam uma conta **fictícia** (`python -m app.seed`): artistas, faixas e playlists são gerados a partir de listas de palavras, e nenhuma corresponde a música ou artista real. Os prints com capas de verdade são da minha própria biblioteca, e as capas pertencem aos respectivos artistas e gravadoras.

## A limitação do Spotify

A ideia desta variação era "entrar com o seu perfil do Spotify e ver as suas playlists em vitrine". Isso não funciona como serviço aberto, por causa de regras do Spotify.

### O que impede

Pelo que consta na documentação do Spotify para desenvolvedores (consultada em dezembro de 2026; essas regras mudam, então vale conferir em [developer.spotify.com](https://developer.spotify.com/documentation/web-api)):

- Um app novo nasce em **modo de desenvolvimento**, que exige uma conta **Premium** e aceita no máximo **5 usuários autorizados** e um único `client ID`. Vale também para integrações antigas, desde março de 2026.
- Para abrir o app a qualquer pessoa é preciso pedir **acesso estendido**, que o Spotify reserva para apps estabelecidos, escaláveis e de impacto. Um projeto de portfólio não se enquadra.
- O conteúdo das playlists (as faixas) só é devolvido para as playlists **da própria pessoa logada**.

Na prática, um "entrar com Spotify" funcionaria para mim e para mais quatro pessoas.

### O que fiz para contornar

Este projeto **nunca acessa a conta do Spotify**. Cada pessoa exporta as suas playlists com o [Exportify](https://exportify.net) (um projeto aberto que faz o login no navegador da própria pessoa) e envia os arquivos CSV no painel. Isso não depende de credenciais, de aprovação nem de limite de usuários.

### O que esse caminho não resolve

| Limitação | Detalhe |
|---|---|
| Exportação manual | Cada pessoa precisa baixar os CSVs e enviar. |
| Capa da playlist | O CSV não traz a capa da playlist, só a de cada álbum. A vitrine monta um mosaico com as capas dos álbuns, ou usa uma imagem enviada pela pessoa. |
| Capas das faixas | Quando o CSV não traz o endereço da capa, a faixa aparece com uma capa gerada. O botão **Buscar capas que faltam** tenta preencher pelo código do álbum, mas ainda não entendi por que, nas minhas playlists, parte das faixas continua com a capa gerada (veja o print do detalhe). |
| Capa pelo link | O botão **Link do Spotify** tenta buscar a capa pelo oEmbed, que não é documentado para playlists e pode devolver vazio. É "melhor esforço". |
| Dados parados no tempo | A vitrine mostra o que foi exportado. Se a playlist mudar no Spotify, é preciso exportar e enviar de novo. |

## O que funciona hoje

- Criar conta, entrar e consultar o próprio perfil, com **foto de perfil** e endereço público
- Criar, listar (com paginação), editar e apagar playlists, cada uma com nome, descrição e gênero
- Adicionar e remover faixas; a mesma faixa em várias playlists é guardada uma vez só
- Importar vários CSVs do Exportify de uma vez (playlists e álbuns salvos); cada arquivo é reconhecido sozinho, e reenviar só atualiza
- Ter uma vitrine pública em `/v/seu-nome`, sem login para quem visita, com playlists que podem ser ocultadas
- Ver cada playlist como capa (mosaico das capas dos álbuns ou uma imagem própria) e abrir a lista de faixas com capa, artista e duração
- Guardar o link da playlist no Spotify para o botão **abrir no spotify** da vitrine
- Consultar estatísticas da biblioteca: totais, faixas por década, artistas mais frequentes, adições por mês e playlists parecidas
- Ver tudo isso num painel visual, com a conta de exemplo ou com os seus próprios CSVs

## A vitrine

Ela existe de duas formas: servida pela API (com conta, importação e painel) e como **site estático no GitHub Pages**, que é a que fica no ar: [luanchr.github.io/albuns-api](https://luanchr.github.io/albuns-api/). O site estático mostra a vitrine de exemplo, sem login; é só leitura, e o código é o mesmo da versão com API.

A versão com API é uma página só, servida pela própria API: `/` (início), `/v/{nome}` (vitrine pública) e `/painel` (conta, importação e playlists). Para testar, rode `python -m app.seed`, suba a API e abra `/v/demo`.

![Vitrine](docs/screenshots/vitrine-real.png)

*A vitrine com as minhas playlists: logo grande, foto e nome ao lado, e uma capa por playlist, com reflexo.*

![Detalhe da playlist](docs/screenshots/detalhe-real.png)

*Uma playlist aberta: capa, dados e a lista de faixas. As faixas ainda mostram capa gerada em vez da capa do álbum (veja a limitação acima).*

| Início | Celular |
|---|---|
| ![Página inicial](docs/screenshots/inicio.png) | <img src="docs/screenshots/vitrine-celular.png" width="260" alt="Vitrine no celular"> |

![Painel de importação](docs/screenshots/vitrine-painel.png)

*O painel (aqui com a conta de exemplo): link público, importação de vários CSVs de uma vez, controle de cada playlist e perfil.*

**Como entram os dados.** O álbuns nunca acessa a conta do Spotify. A pessoa exporta os CSVs no [Exportify](https://exportify.net) e os envia no painel. Isso evita o limite de 5 usuários autorizados do modo de desenvolvimento do Spotify.

**Capas.** A capa da própria playlist não vem no CSV. Por isso a playlist aparece como mosaico das capas dos álbuns (ou como a primeira, quando há menos de quatro), e dá para enviar uma imagem própria. O botão **Link do Spotify** guarda o link da playlist (que ativa o "abrir no spotify") e tenta buscar a capa pelo oEmbed; o botão **Buscar capas que faltam** tenta preencher as capas das faixas pelo código do álbum. Sem nenhuma imagem, a vitrine desenha uma capa gerada a partir do nome, sempre igual para o mesmo nome.

**Detalhes de interface.** A capa "viaja" da vitrine para o detalhe com a View Transitions API; elevação, inclinação que segue o cursor, brilho e reflexo só aparecem em dispositivos com mouse; `prefers-reduced-motion` desliga os movimentos; tudo funciona pelo teclado (Esc volta da playlist) e no celular.

## Painel de análise

Mostra o que a pessoa mais ouve, de que época e quando adicionou cada faixa. Funciona com a conta de exemplo ou com CSVs enviados na hora (lidos só na sessão, sem guardar nada).

![Painel completo](docs/screenshots/painel-analise.png)

O painel usa as cores e as fontes do site (a Bricolage Grotesque é a fonte do logo). Abre com uma frase que resume a biblioteca e segue por seções: as playlists em capas, a década dominante, os artistas que mais aparecem, o mês em que mais faixas entraram e as playlists que mais se parecem. Nos gráficos, o azul marca o maior valor. A semelhança entre playlists usa o índice de Jaccard (faixas em comum ÷ faixas somadas das duas, sem repetir).

## A API

Com a API no ar, a documentação interativa fica em `http://localhost:8000/docs`.

| Método | Rota | O que faz |
|---|---|---|
| `POST` | `/auth/register` | Cria a conta (e-mail único, senha com 8+ caracteres, endereço público opcional) |
| `POST` | `/auth/login` | Troca e-mail e senha por um token |
| `GET` `PATCH` | `/auth/me` | Dados do usuário logado; muda nome, endereço público (`handle`) e bio |
| `PUT` `DELETE` | `/auth/me/avatar` | Foto de perfil (PNG, JPG ou WebP, até 512 KB) |
| `GET` `POST` | `/playlists` | Lista (com `limit` e `offset`) e cria playlists |
| `GET` `PATCH` `DELETE` | `/playlists/{id}` | Detalha (com as faixas), edita (inclusive `is_public`) e apaga |
| `POST` | `/playlists/{id}/tracks` | Adiciona uma faixa |
| `DELETE` | `/playlists/{id}/tracks/{track_id}` | Remove uma faixa |
| `PUT` `DELETE` | `/playlists/{id}/cover` | Envia ou remove a capa própria (PNG, JPG ou WebP, até 1 MB) |
| `POST` | `/playlists/{id}/cover/from-link` | Guarda o link da playlist no Spotify e tenta buscar a capa por ele (melhor esforço) |
| `POST` | `/playlists/import` | Cria uma playlist a partir de um único CSV |
| `POST` | `/library/import` | Importa vários CSVs do Exportify de uma vez (playlists e álbuns salvos) |
| `POST` | `/library/fill-covers` | Busca, pelo oEmbed de álbum, a capa das faixas que vieram sem imagem no CSV |
| `GET` `DELETE` | `/albums`, `/albums/{id}` | Álbuns salvos |
| `GET` | `/u/{handle}` | **Pública.** Vitrine: perfil, playlists públicas e álbuns |
| `GET` | `/u/{handle}/playlists/{id}` | **Pública.** Playlist com as faixas |
| `GET` | `/u/{handle}/playlists/{id}/cover` | **Pública.** Capa própria da playlist |
| `GET` | `/u/{handle}/avatar` | **Pública.** Foto de perfil |
| `GET` | `/stats/overview` | Totais da biblioteca |
| `GET` | `/stats/decades` | Faixas por década |
| `GET` | `/stats/top-artists` | Artistas com mais faixas |
| `GET` | `/stats/additions` | Faixas adicionadas por mês |
| `GET` | `/stats/overlaps` | Pares de playlists com mais faixas em comum |
| `GET` | `/health` | Verifica a API e a conexão com o banco |

Exemplo, com a conta de exemplo carregada (`python -m app.seed`):

```bash
# 1. Entrar e guardar o token
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -d "username=demo@albuns.dev&password=demo-password" | python -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 2. Ver o resumo da biblioteca
curl -s -H "Authorization: Bearer $TOKEN" http://localhost:8000/stats/overview
# {"playlists":8,"tracks":205,"artists":33,"hours":12.4,"median_year":1999,"repeated_share":44.9,"top5_artists_share":31.3}

# 3. Importar uma playlist exportada do Spotify
curl -s -X POST -H "Authorization: Bearer $TOKEN" -F "file=@Madrugada.csv" http://localhost:8000/playlists/import
```

Códigos de resposta usados: `201` criado, `204` apagado, `401` sem login ou token inválido, `404` não encontrado, `409` conflito (e-mail, nome de playlist ou faixa repetidos), `413` arquivo grande demais e `422` dado inválido. As rotas `/u/...` não exigem login e só devolvem playlists marcadas como públicas; o e-mail nunca aparece nelas.

## Tecnologias

| Tecnologia | Uso no projeto | Por que foi escolhida |
|---|---|---|
| **Python 3.11+** | Linguagem de todo o projeto | Ecossistema forte tanto para web quanto para dados |
| **FastAPI** | API REST, validação e documentação automática | Tipagem de ponta a ponta e Swagger sem trabalho extra |
| **Pydantic** | Contratos de entrada e saída, configuração por variáveis de ambiente | Validação declarativa e mensagens de erro claras |
| **SQLAlchemy 2** | Acesso ao banco (ORM e consultas) | Mesmo código para SQLite e PostgreSQL |
| **Alembic** | Migrações do esquema | Esquema versionado, com `alembic check` no CI contra desvios |
| **PostgreSQL / SQLite** | Banco de produção e de desenvolvimento | Zero configuração para começar, banco de verdade para publicar |
| **PyJWT** | Tokens de acesso | Autenticação sem estado |
| **pandas** | Estatísticas da biblioteca | Agregações claras sobre dados tabulares |
| **Streamlit + Plotly** | Painel e gráficos | Interface de dados rápida de construir e interativa |
| **pytest + httpx** | Testes de unidade, de API e de interface | Testes curtos, com fixtures reutilizáveis |
| **Docker e GitHub Actions** | Execução em contêiner e integração contínua | Mesmo ambiente em qualquer máquina e testes a cada push |

## Arquitetura

As camadas são separadas para que as regras e as análises possam ser testadas sem subir servidor.

```mermaid
flowchart LR
    CLIENT["Navegador<br/>vitrine, painel, Swagger"]
    DASH["Painel Streamlit"]

    subgraph API["API (FastAPI)"]
        ROUTERS["routers/<br/>auth, playlists, stats, vitrine"]
        SERVICES["services/<br/>regras, importação, biblioteca"]
    end

    METRICS["analysis/metrics.py<br/>pandas, funções puras"]
    ORM["SQLAlchemy + Alembic"]
    DB[("SQLite ou PostgreSQL")]

    CLIENT --> ROUTERS
    ROUTERS --> SERVICES
    ROUTERS --> METRICS
    SERVICES --> ORM
    ORM --> DB
    DASH --> SERVICES
    DASH --> METRICS
```

Fluxo de uma estatística: a rota carrega a biblioteca do usuário como DataFrame (`services/library.py`), entrega à função pura de `analysis/metrics.py` e devolve o resultado como JSON. O painel usa exatamente as mesmas funções.

## Modelo de dados

```mermaid
erDiagram
    users ||--o{ playlists : possui
    users ||--o{ saved_albums : salva
    playlists ||--o{ playlist_tracks : contem
    tracks ||--o{ playlist_tracks : aparece_em
    artists ||--o{ tracks : grava

    users {
        int id PK
        text email "UNIQUE"
        text password_hash "scrypt com sal"
        text handle "UNIQUE, endereço público"
        blob avatar_data "foto de perfil, opcional"
    }
    saved_albums {
        int id PK
        int owner_id FK "ON DELETE CASCADE"
        text name "UNIQUE por dono, nome e artista"
        text image_url "somente https"
    }
    playlists {
        int id PK
        int owner_id FK "ON DELETE CASCADE"
        text name "UNIQUE por dono"
        text genre
        bool is_public
        text spotify_url "link para abrir no Spotify"
        blob cover_data "capa enviada, opcional"
    }
    artists {
        int id PK
        text name "UNIQUE"
    }
    tracks {
        int id PK
        text title
        text album
        text album_uri "código do álbum no Spotify"
        int release_year "CHECK 1900 a 2100"
        text image_url "capa do álbum, somente https"
        int duration_ms "CHECK maior que zero"
        int artist_id FK "ON DELETE RESTRICT"
    }
    playlist_tracks {
        int playlist_id PK
        int track_id PK
        datetime added_at
        int position
    }
```

## Decisões técnicas

- **Playlist de outra pessoa responde 404, não 403.** Assim a API não revela que o id existe. Há teste cobrindo leitura, edição, exclusão e inclusão de faixa.
- **Catálogo compartilhado de faixas.** A mesma faixa em duas playlists é uma linha só em `tracks`; a ligação é a tabela `playlist_tracks`, que guarda quando e em que posição ela entrou. É isso que permite medir sobreposição entre playlists.
- **Integridade no banco, não só na API.** `UNIQUE`, `CHECK`, chaves estrangeiras (`RESTRICT` em artistas, `CASCADE` ao apagar usuário ou playlist). No SQLite as chaves estrangeiras são ligadas explicitamente, porque vêm desligadas por padrão.
- **Comparação exata de nomes, e um bug que os testes acharam.** A primeira versão buscava artistas e faixas com `lower()`. O `lower()` do SQLite só trata letras sem acento, então "Última Estação" nunca era encontrada e a inserção quebrava na restrição `UNIQUE`. A busca agora usa a mesma regra do banco, e há teste com acentos.
- **Senhas com scrypt** (biblioteca padrão), sal aleatório por senha e comparação em tempo constante. Login errado devolve a mesma resposta para e-mail inexistente e senha incorreta.
- **Chave secreta obrigatória fora do SQLite.** Com PostgreSQL, a aplicação se recusa a iniciar com a chave de desenvolvimento ou com uma chave curta.
- **Migrações conferidas no CI.** `alembic check` falha se alguém alterar um modelo e esquecer a migração; um job separado aplica as migrações num PostgreSQL de verdade.
- **Análise em funções puras.** `analysis/metrics.py` só recebe e devolve DataFrames, sem banco, sem API e sem Streamlit. Meses sem adição aparecem com zero, e biblioteca vazia devolve `None`, não números inventados.
- **Faixa única nos totais.** Uma faixa em duas playlists conta uma vez na biblioteca e uma vez em cada playlist, para os totais não inflarem.
- **Vitrine pública sem vazar o resto.** As rotas `/u/...` montam a resposta só com nome, bio, playlists públicas e álbuns; playlist oculta ou de outra pessoa responde 404, e o e-mail nunca sai. Há teste para cada um desses casos.
- **Imagens: só `https` e só o que é imagem.** Links de capa que não começam com `https://` são descartados na importação (nada de `javascript:` ou `data:`). A capa enviada pela pessoa é validada pelos primeiros bytes do arquivo, não pelo tipo declarado: um HTML disfarçado de PNG é recusado. O front-end monta a página com `textContent`, então nome de playlist com HTML vira texto.
- **Busca de capa à prova de abuso.** O endereço do oEmbed é fixo, o link da playlist passa por expressão regular estrita, a imagem só vem de domínios do Spotify por https, sem seguir redirecionamentos, com limite de 1 MB e 8 s; assim o servidor não vira ponte para acessar endereços arbitrários.
- **Importação em lote que não cai por um arquivo ruim.** Cada CSV é reconhecido pelas colunas (faixas ou álbuns); um arquivo inválido vira erro naquele item e os outros entram. Reenviar o mesmo arquivo atualiza em vez de duplicar.
- **Um bug que só aparece com arquivo real.** A coluna de duração do Exportify se chama `Track Duration (ms)`, e a primeira versão só aceitava `Duration (ms)`: todas as linhas seriam ignoradas. Os testes novos usam o cabeçalho de verdade.
- **Importação por CSV do Exportify.** Evita depender de credenciais e de limites da API do Spotify. O leitor aceita variações de nome de coluna, ignora linhas inválidas contando quantas foram e limita o arquivo a 2 MB.
- **Dados de exemplo realmente determinísticos.** A semente já esteve dependente da ordem de um `set` de textos, que muda a cada execução do Python. Um teste agora roda a geração em três processos com sementes de hash diferentes e exige o mesmo resultado.

## Como executar

Requer **Python 3.11 ou superior**.

### API e vitrine

```bash
git clone https://github.com/LuanCHR/albuns-api.git
cd albuns-api
python -m venv .venv
source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\activate
pip install -r requirements-api.txt

alembic upgrade head             # cria as tabelas (SQLite em data/albuns.db)
python -m app.seed               # (opcional) conta de exemplo: demo@albuns.dev / demo-password
uvicorn app.main:app --reload
```

Depois abra:

| Endereço | O que é |
|---|---|
| `http://localhost:8000/v/demo` | A vitrine de exemplo |
| `http://localhost:8000/painel` | Criar conta, importar CSVs e cuidar das playlists |
| `http://localhost:8000/docs` | A documentação interativa da API (Swagger) |

> **Atenção à ordem:** rode `alembic upgrade head` **antes** de `python -m app.seed`. Sem as tabelas, o seed falha com `no such table: users`.
>
> No PowerShell, se a ativação do ambiente virtual for bloqueada, rode `Set-ExecutionPolicy -Scope Process Bypass` e tente de novo. Para os testes, instale `requirements-dev.txt` no lugar de `requirements-api.txt`.

### Publicar a vitrine no GitHub Pages

O Pages só serve arquivos, então a vitrine é exportada do banco para uma pasta com HTML, CSS, JS e JSON. Só entra o que é público (playlists marcadas como públicas, álbuns salvos, nome, bio e foto); e-mail e playlists ocultas ficam de fora.

```bash
python -m app.export_static --handle luan --out vitrine
```

- Sem a pasta `vitrine/` no repositório, o workflow `.github/workflows/pages.yml` publica a conta de exemplo.
- Com a pasta `vitrine/` commitada, o workflow publica o que estiver nela.
- Em **Settings > Pages**, escolha **GitHub Actions** como fonte.

### Importar as suas playlists

1. Abra o [Exportify](https://exportify.net), entre com o Spotify e baixe os CSVs das playlists (e dos álbuns salvos, se quiser).
2. No `/painel`, crie a conta e escolha o endereço da vitrine, por exemplo `luan`.
3. Arraste todos os CSVs de uma vez para a caixa de importação.
4. Abra `http://localhost:8000/v/luan`.

### Painel de análise

```bash
pip install -r requirements.txt
streamlit run dashboard/app.py
```

O painel não precisa da API no ar: ele gera a conta de exemplo em memória ou lê os CSVs enviados.

O painel também está online, com a conta de exemplo: [albuns-api-chr.streamlit.app](https://albuns-api-chr.streamlit.app).

### Com Docker (API + PostgreSQL)

```bash
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(48))")
docker compose up --build
```

A API sobe em `http://localhost:8000`, já com as migrações aplicadas no PostgreSQL.

### Variáveis de ambiente

| Variável | Padrão | Para que serve |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./data/albuns.db` | Banco. Ex.: `postgresql+psycopg://usuario:senha@host:5432/albuns` |
| `SECRET_KEY` | chave de desenvolvimento | Assina os tokens. **Obrigatória** fora do SQLite, com 32+ caracteres |
| `ACCESS_TOKEN_MINUTES` | `60` | Validade do token |

## Testes e qualidade

```bash
pip install -r requirements-dev.txt
pytest
```

| Arquivo | Testes | O que cobre |
|---|---:|---|
| `test_playlists.py` | 13 | CRUD, isolamento entre usuários, faixas repetidas, paginação |
| `test_metrics.py` | 11 | Todas as análises, inclusive biblioteca vazia e empates |
| `test_vitrine.py` | 29 | Importação em lote, vitrine pública, playlist oculta, capas, foto de perfil, endereço único, busca de capas, páginas, exportação estática |
| `test_import.py` | 10 | Leitura do CSV, linhas inválidas, arquivo grande, nome repetido |
| `test_seed_and_stats.py` | 8 | Dados de exemplo, rotas de estatísticas, determinismo entre processos |
| `test_auth.py` | 6 | Cadastro, login, token |
| `test_security.py` | 6 | Senhas, tokens adulterados ou expirados, chave secreta |
| `test_dashboard.py` | 1 | O painel abre sem erros e mostra as seções |
| **Total** | **84** | |

A cada push e pull request, o GitHub Actions roda a suíte em Python 3.11, 3.12 e 3.13, confere se as migrações acompanham os modelos e aplica as migrações num PostgreSQL 16.

O que **não** está coberto por testes automáticos: a conversa real com os servidores do Spotify (busca de capa por link e por álbum). Esses testes usam respostas simuladas, porque o ambiente de testes não acessa o Spotify.

## Estrutura do projeto

```
albuns-api/
├── app/
│   ├── main.py             # Aplicação FastAPI (API + páginas)
│   ├── config.py           # Configuração por variáveis de ambiente
│   ├── database.py         # Engine e sessão
│   ├── models.py           # Tabelas
│   ├── schemas.py          # Contratos da API
│   ├── security.py         # Senhas e tokens
│   ├── deps.py             # Dependências (sessão, usuário logado)
│   ├── seed.py             # Dados de exemplo
│   ├── export_static.py    # Exporta a vitrine como site estático
│   ├── routers/            # auth, playlists, stats, vitrine
│   └── services/           # playlists, importação, biblioteca, imagens, capas do Spotify
├── web/                    # Vitrine: index.html, static/ (style.css, app.js, logo, fonte)
├── analysis/metrics.py     # Análises com pandas (funções puras)
├── dashboard/              # Painel Streamlit (app, gráficos, estilo, fontes)
├── site/ ou vitrine/       # (gerado) vitrine estática para o GitHub Pages
├── migrations/             # Alembic
├── tests/                  # 84 testes
├── docs/
│   ├── brand/              # Logotipo, banner, capa do LinkedIn, foto de perfil
│   └── screenshots/        # Prints usados neste README
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/      # Testes (tests.yml) e publicação no Pages (pages.yml)
```

## Identidade visual

O logotipo do álbuns é a palavra em minúsculas, pesada e apertada, usada sempre inteira e sozinha. Os arquivos (SVG, PNG, foto de perfil, capa do LinkedIn e imagem de divulgação), as cores e as regras de uso estão em [`docs/brand`](docs/brand/README.md).

<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/brand/logo.svg">
  <img src="docs/brand/logo-dark.svg" alt="álbuns" width="280">
</picture>
</div>

## Autor

**Luan Christian**, estudante de tecnologia da informação.

- LinkedIn: [linkedin.com/in/luan-christian-silva](https://www.linkedin.com/in/luan-christian-silva/)
- GitHub: [github.com/LuanCHR](https://github.com/LuanCHR)
- Projeto base: [github.com/LuanCHR/albuns](https://github.com/LuanCHR/albuns)

## Licença

Distribuído sob a licença MIT. Veja o arquivo [LICENSE](LICENSE). As fontes Bricolage Grotesque e DM Sans do painel e da vitrine são distribuídas sob a licença SIL OFL (cópias em `dashboard/static/fonts/` e `web/static/fonts/`).
