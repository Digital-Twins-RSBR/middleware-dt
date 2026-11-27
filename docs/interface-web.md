# Documentação e administrativo MidDiTS

`/api/docs` usa um template próprio, o Swagger distribuído pelo Django Ninja e
assets locais em `core/static/middts/`. Não há CDN, Bootstrap ou dependência de
tema adicional. A logo SVG é compartilhada com `/admin/` e o favicon.

Na documentação:

- Cabeçalho mostra o usuário da sessão Django, ou Visitante quando não há sessão.
- Entrar encaminha ao login administrativo e retorna à documentação; o login
  administrativo exige usuário ativo com permissão de equipe, como no Django.
- Acesso ao administrativo, OpenAPI JSON e atalhos para os três módulos.
- Os cards limpam a busca ativa, expandem o módulo correspondente e levam
  rolagem e foco até seu título, inclusive quando o grupo estava recolhido.
- Busca por rota, método, resumo ou módulo e tempo de duração das requisições.
- Painel para aplicar/remover um JWT nas chamadas feitas pelo Swagger. O token
  fica apenas na memória da página, sem localStorage, cookies ou persistência
  após recarga. O campo é limpo depois de aplicar. O status informa configuração,
  não validação do token nem identificação do usuário JWT.

A sessão Django e o JWT são independentes. O painel não emite tokens e não
altera as permissões dos endpoints. O interceptor acrescenta o JWT somente às
rotas da API na mesma origem, sem enviá-lo ao endereço do schema.

O administrativo mantém templates/formulários nativos, proteção CSRF, links de
logout por POST, permissões e navegação do Django. Os overrides de identidade
estão em `templates/admin/`; cores, módulos, controles e layout responsivo usam
`core/static/middts/admin.css`. O login herda o formulário original, inclusive
erros e redirecionamento `next`.

## Verificação e publicação

Com as dependências Django e Ninja disponíveis:

```bash
python3 scenarios/test_docs_ui.py
```

Opcionalmente, com Playwright e Chrome/Chromium instalados:

```bash
python3 scenarios/check_docs_browser.py
```

O teste de navegador simula todas as respostas com o cliente de testes do Django
e arquivos estáticos locais. Verifica busca, envio/remoção de JWT, erros JavaScript
e largura no celular; salva capturas no diretório temporário do sistema.

Para disponibilizar a alteração em uma implantação existente, atualize o código,
execute `python manage.py collectstatic --noinput` no ambiente da aplicação e
reinicie os workers. O entrypoint Docker já executa collectstatic ao iniciar uma
imagem atualizada. Estes testes não reiniciam os serviços em execução.

No fluxo Docker, use `make build && make restart`. O alvo `restart` recria
middleware e nginx com as imagens atuais, preservando os bancos e volumes.
`docker compose restart` sozinho apenas reinicia os contêineres existentes e
não aplica uma imagem recém-construída.
