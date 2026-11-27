# middleware-dt

Este projeto apresenta a primeira versão de um middleware para gêmeos digitais, que atua como uma camada de abstração entre o [ThingsBoard](https://thingsboard.io/) (ou outro gateway IoT) e uma API para plataformas visuais de gêmeos digitais.  
A solução visa integrar dispositivos físicos cadastrados em um gateway IoT com modelos DTDL, permitindo consultas complexas, representações hierárquicas e relações causais através de bancos de dados relacionais e orientados a grafos (Neo4j).

---

## Objetivo

O objetivo principal é criar uma camada intermediária em Python para conectar e gerenciar a comunicação entre dispositivos físicos (através do gateway IoT, como o ThingsBoard) e suas contrapartes de gêmeos digitais, facilitando a integração, expansão e manutenção da solução.

---

## Arquitetura dos Dados

- **PostgreSQL (ou outro BD relacional)**  
  Armazena dados estruturados, como usuários, dispositivos, modelos e informações tabulares.

- **Neo4j (banco de dados orientado a grafos)**  
  Usado para representar gêmeos digitais (nós) e suas propriedades, além de conexões (arestas) entre gêmeos. Permite consultas complexas e análise de relacionamentos hierárquicos e causais.

- **InfluxDB (banco de dados temporal)**
  Usado para armazenar séries temporais, leituras de sensores e métricas históricas do middleware e dos dispositivos integrados.
---

## Arquitetura do Middleware

O middleware é organizado em camadas para facilitar manutenção, escalabilidade e evolução:

- **Orchestrator:**  
  Coordena as operações entre os modelos de gêmeos digitais (DTDL) e o gateway IoT (OE Facade).

- **Facade:**  
  Fornece uma interface unificada para comunicação com o gateway IoT (ex: ThingsBoard).

- **Core:**  
  Gerencia a lógica principal do middleware, incluindo configurações, cadastro de gateways e demais recursos centrais.

- **Utils:**  
  Conjunto de utilitários e helpers para auxiliar diversas partes do middleware.

---

## Estrutura de Diretórios (Exemplo)

    middleware-dt/
    ├── core/
    │   ├── admin.py
    │   ├── api.py
    │   ├── models.py
    │   ├── schemas.py
    │   ├── urls.py
    │   └── views.py
    │
    ├── facade/
    │   ├── admin.py
    │   ├── api.py
    │   ├── models.py
    │   ├── schemas.py
    │   ├── urls.py
    │   └── views.py
    │
    ├── middleware-dt/
    │   ├── settings_base.py
    │   ├── settings.py
    │   ├── urls.py
    │   └── wsgi.py
    │
    ├── orchestrator/
    │   ├── admin.py
    │   ├── api.py
    │   ├── models.py
    │   ├── schemas.py
    │   ├── urls.py
    │   └── views.py
    │
    ├── manage.py
    └── requirements/
        ├── base.txt


Esta arquitetura modular permite fácil manutenção e expansão futura.

---

## Comece por aqui

Você pode usar o middleware de duas formas principais e complementar com os guias de suporte abaixo.

### Roteiro de laboratório para alunos

Para executar o teste completo do zero, siga o [Roteiro House 2.0](roteiro-teste-house.md). Ele inclui configuração das credenciais, acesso aos serviços, dispositivos do simulador, descoberta, criação dos gêmeos, associação automática e evidências da atividade.

### Fluxo rápido (primeira execução)

Se você quer apenas subir o ambiente completo local pela primeira vez, siga esta sequência:

1. `cp .env.example .env`
2. Revise as credenciais no `.env` conforme o [guia de acessos e senhas](docs/demo-make.md#2-preparar-o-ambiente). Para cadastrar o ThingsBoard nos dois serviços durante o seed, configure também o [gateway automático](docs/demo-make.md#cadastrar-o-gateway-automaticamente-no-seed).
3. `make build-with-deps`
4. `make up`
5. `make healthcheck`
6. `make seed-house`
7. [Crie o administrador do simulador e valide os logins](docs/demo-make.md#login-e-criação-do-administrador-do-simulador).

Se algum contexto de build estiver faltando (`iot_simulator` ou `middts-client`), o `make` vai avisar com instruções de correção.

### Comandos do dia a dia — MidDiTS, Simulator e Client

Execute os comandos abaixo **na raiz deste repositório**, onde estão o `Makefile`
e o `docker-compose.yml`, mesmo quando o serviço desejado for o simulator ou o
client. É necessário ter Docker em execução, Docker Compose v2, Make e permissão
para acessar o Docker. Os comandos `exec` pressupõem que o serviço esteja rodando.

| Aplicação | Nome do serviço no Compose | Acesso local padrão |
| --- | --- | --- |
| MidDiTS | `middleware` (acesso HTTP via `nginx`) | [Swagger](http://localhost:8000/api/docs) · [Admin](http://localhost:8000/admin/) |
| IoT Simulator | `simulator` | [Dashboard](http://localhost:8001/) · [Admin](http://localhost:8001/admin/) |
| MidDiTS Client | `client` | [Aplicação](http://localhost:8002/) · [Admin](http://localhost:8002/admin/) |

As portas do simulator e do client podem ser alteradas por `SIMULATOR_PORT` e
`CLIENT_PORT` no `.env`. Em uma máquina remota, substitua `localhost` pelo host
correspondente. As credenciais são configuradas no ambiente ou no cadastro de
cada aplicação; consulte o [guia de acessos](docs/demo-make.md#2-preparar-o-ambiente).

#### Ambiente completo

| Objetivo | Comando | Comportamento |
| --- | --- | --- |
| Ver os atalhos disponíveis | `make help` | Lista os principais alvos do Makefile. |
| Iniciar todos os serviços | `make up` | Inclui simulator, client e dependências. |
| Construir imagens e aplicar alterações | `make build && make up` | Reconstrói os três projetos e aplica imagens/configurações atualizadas. |
| Consultar estado dos contêineres | `docker compose --profile simulator --profile client ps` | Mostra status e portas. |
| Verificar disponibilidade | `make healthcheck` | Verifica HTTP, PostgreSQL e Redis; confira os resultados `OK`/`FAIL` impressos. |
| Acompanhar logs da stack | `make logs` | Mostra os últimos 200 registros e acompanha novos logs. `Ctrl+C` sai dos logs sem parar serviços. |
| Parar a stack | `make down` | Remove contêineres e rede, preservando os volumes nomeados. |

Para reiniciar **os três aplicativos e o nginx**, sem reconstruir imagens:

```bash
make restart SERVICES="middleware nginx simulator client"
```

O atalho acima recria os contêineres com as imagens e configurações atuais.
**Reiniciar não é o mesmo que atualizar:** `docker compose restart` mantém a
imagem e a configuração do contêiner existente. Após alterar código, use
`make build && make up`. Após alterar somente `.env` ou configurações do Compose,
use `make up`; não é necessário reconstruir imagens.

#### Reiniciar ou atualizar somente um aplicativo

Os comandos com `--no-deps` abaixo são destinados a um ambiente cujos bancos e
dependências já estejam iniciados. Para subir o ambiente do zero, use `make up`.

| Aplicação | Reinício simples, sem novo código/configuração | Aplicar nova imagem ou configuração já disponível |
| --- | --- | --- |
| MidDiTS + nginx | `docker compose restart middleware nginx` | `make restart` |
| Simulator | `docker compose --profile simulator restart simulator` | `make restart SERVICES=simulator` |
| Client | `docker compose --profile client restart client` | `make restart SERVICES=client` |

**Sem `SERVICES`, `make restart` recria apenas middleware e nginx.** Ele aplica
a imagem já construída, mas não executa build. Para selecionar vários serviços,
informe os nomes entre aspas, como no exemplo acima.

Os atalhos que já existem para simulator e client são:

| Comando Make | Finalidade |
| --- | --- |
| `make sim-up` | Sobe os serviços sem profile e os do profile simulator; pode iniciar dependências. |
| `make sim-down` | Para e remove somente o contêiner do simulator, preservando seu volume. |
| `make client-up` | Inicia o client e suas dependências necessárias. |
| `make client-down` | Para e remove somente o contêiner do client, preservando seu volume. |
| `make client-build` | Constrói apenas a imagem do client; aplique-a com `make client-up` ou `make restart SERVICES=client`. |

Para alterar código e atualizar apenas o aplicativo correspondente:

```bash
# MidDiTS (inclui templates, Swagger e estilos do administrativo)
docker compose build middleware && make restart

# Simulator
docker compose --profile simulator build simulator && make restart SERVICES=simulator

# Client
make client-build && make restart SERVICES=client
```

O build utiliza o código do contexto selecionado: `./iot_simulator` ou
`../iot_simulator`, e `./middts-client` ou `../middts-client`. Se houver cópias
duplicadas, confirme em `make help` qual será utilizada. Os alvos Make aceitam
`SIMULATOR_CONTEXT` e `CLIENT_CONTEXT`; para comandos Docker diretos com outro
contexto, exporte essas mesmas variáveis no terminal antes do build.

#### Logs, terminal e tarefas administrativas

| Tarefa | MidDiTS | Simulator | Client |
| --- | --- | --- | --- |
| Acompanhar logs | `make logs SERVICES="middleware nginx"` | `make logs SERVICES=simulator` | `make logs SERVICES=client` |
| Abrir terminal | `make shell` | `docker compose --profile simulator exec simulator sh` | `docker compose --profile client exec client sh` |
| Aplicar migrações | `make migrate` | `docker compose --profile simulator exec simulator python manage.py migrate` | `docker compose --profile client exec client python manage.py migrate` |
| Criar administrador interativamente | `docker compose exec middleware python manage.py createsuperuser` | `docker compose --profile simulator exec simulator python manage.py createsuperuser` | `docker compose --profile client exec client python manage.py createsuperuser` |
| Coletar arquivos estáticos | `make collectstatic` | `docker compose --profile simulator exec simulator python manage.py collectstatic --noinput` | `docker compose --profile client exec client python manage.py collectstatic --noinput` |

Para visualizar o log do receptor de telemetria do MidDiTS:

```bash
docker compose exec middleware tail -n 100 -f /middleware-dt/logs/listen_gateway.log
```

O simulator gerencia o worker `send_telemetry` pelo dashboard/admin, com início
automático conforme `SIMULATOR_AUTO_START`. Evite iniciar outra cópia manualmente
enquanto o worker já estiver ativo. Veja o [README do simulator](iot_simulator/README.md).

#### Cenário de demonstração e descoberta

Com os serviços já iniciados e as credenciais do gateway configuradas:

| Comando | Finalidade |
| --- | --- |
| `make seed-gateway` | Cadastra gateways ausentes no middleware e simulator, se o bootstrap estiver habilitado. |
| `make seed-house` | Executa o bootstrap do gateway e carrega os modelos House 2.0. |
| `make discover-devices` | Dispara a descoberta de dispositivos dos gateways cadastrados. |
| `make seed-house-devices` | Combina o seed House 2.0 com a descoberta. |
| `make reset-house ARGS="--dry-run"` | Mostra a simulação do reset protegido dos modelos de exemplo. |

O seed não substitui o cadastro de dispositivos nem a criação/associação das
instâncias digitais. Siga o [roteiro completo](roteiro-teste-house.md) para essas etapas.

**Não use `make clean`, `make fullclean`, `make prune-all` ou `docker compose down -v`
para reiniciar serviços:** esses comandos podem remover volumes e dados. Para
parar e retomar preservando os volumes, use `make down` e depois `make up`.

#### Se o Neo4j impedir o `make up`

Confira os logs com `make logs SERVICES=neo4j`. Se o contêiner estiver parado
e o erro for `Neo4j is already running (pid:...)`, pode haver um PID obsoleto
na camada temporária do contêiner. Recrie somente esse serviço e retome a stack:

```bash
make restart SERVICES=neo4j
make up
make healthcheck
```

Essa recriação preserva o volume `neo4j_data`. Outros erros, como autenticação,
permissões ou incompatibilidade do banco, precisam ser diagnosticados pelos logs;
não exigem automaticamente apagar os dados.

### <a id="execucao-docker-make"></a>Execução com Docker e Make

Fluxo recomendado para subir a stack completa com Docker Compose e `make`.

[Abrir guia de execução com Docker e Make](docs/demo-make.md)

### <a id="instalacao-manual"></a>Instalação manual

Fluxo para subir cada serviço separadamente fora do compose principal.

[Abrir guia de instalação manual](docs/instalacao-manual.md)

### <a id="fluxo-thingsboard"></a>Fluxo com ThingsBoard

Cenário funcional para cadastro de gateway, descoberta de devices e vínculo com DTDL.

[Abrir guia de fluxo com ThingsBoard](docs/fluxo-thingsboard.md)

### <a id="configuracoes-importantes"></a>Configurações importantes

Resumo de parâmetros operacionais relevantes (como `DEFAULT_INACTIVITY_TIMEOUT`).

[Abrir configurações importantes](docs/configuracoes-importantes.md)

### <a id="relatorios-influxdb"></a>Relatórios InfluxDB

Consultas e relatórios para análise de latência e métricas temporais.

[Abrir documentação de relatórios InfluxDB](docs/README.md)

### <a id="changelog-tecnico"></a>Changelog técnico

Registro de mudanças de autenticação, parser e migrações recentes.

[Abrir changelog técnico](docs/changelog.md)

## Visão geral

O middleware conecta dispositivos físicos, gateway IoT, modelos DTDL e camadas de persistência relacional, grafo e séries temporais. A arquitetura segue quatro blocos principais:

- `Orchestrator`: coordena os modelos de gêmeos digitais e a integração com o gateway IoT.
- `Facade`: abstrai a comunicação com ThingsBoard ou outro gateway compatível.
- `Core`: concentra a lógica central, autenticação, configurações e cadastros.
- `Utils`: reúne utilitários compartilhados.

## Codespaces, CSRF e ALLOWED_HOSTS (atualizações)

Pequenas mudanças foram feitas para facilitar execução em ambientes GitHub Codespaces e similares:

- Cada serviço (`middleware`, `client`, `iot_simulator`) agora deriva entradas seguras para `CSRF_TRUSTED_ORIGINS` a partir das variáveis de ambiente `CODESPACE_NAME` e `GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN` quando presentes. O formato gerado é:

  `https://<CODESPACE_NAME>-<PORT>.<GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN>`

  - `MIDDLEWARE_PORT` (padrão `8000`) é usado para o `middleware`.
  - `CLIENT_PORT` (padrão `8002`) é usado para o `client`.
  - `SIMULATOR_PORT` (padrão `8001`) é usado para o `iot_simulator`.

- Cada serviço também inclui `localhost`, `127.0.0.1` e, quando definido, `HOST_IP` em `ALLOWED_HOSTS` e em `CSRF_TRUSTED_ORIGINS` (com e sem porta).

- Para ativar no Codespace, adicione ao arquivo `.env` (ou exporte no ambiente):

```env
CODESPACE_NAME=your-codespace-name
GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN=app.github.dev
MIDDLEWARE_PORT=8000
CLIENT_PORT=8002
SIMULATOR_PORT=8001
```

- Reinicie os serviços afetados após alterar o `.env` (não é necessário rebuild):

```bash
docker compose up -d --no-deps --force-recreate middleware client simulator
```

Nota: o arquivo `.env.example` já contém as chaves `CODESPACE_NAME` e
`GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN` (vazias por padrão). Você pode
copiá-lo para `.env` e preencher essas variáveis localmente ou adicionar as
mesmas nas configurações do Codespace. Após alterar `.env`, reinicie os
serviços como mostrado acima.

- Se houver erros de CSRF após a troca de host, limpe os cookies do navegador para esses domínios e tente novamente.

Essas mudanças são pontuais — podemos depois mover para um padrão por-service `.env` e documentação mais completa.


