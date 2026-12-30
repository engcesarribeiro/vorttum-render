# Vortte Concursos | piloto 0.6

Em uma máquina com Python 3.12, a partir da pasta do projeto, execute em Bash:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(64))")
export DEBUG=1
python manage.py migrate
python manage.py test
python manage.py createsuperuser
python manage.py runserver
```

Para habilitar a geração de materiais no painel, instale a dependência e defina
a chave somente no ambiente do servidor:

```bash
export OPENAI_API_KEY=sk-...
export OPENAI_MODEL=gpt-4o-mini
pip install -r requirements.txt
```

Como alternativa de baixo custo para testes, o OpenRouter oferece modelos
gratuitos com endpoint compatível. Nesse caso, use uma chave do OpenRouter:

```bash
export OPENAI_API_KEY=sk-or-...
export OPENAI_BASE_URL=https://openrouter.ai/api/v1
export OPENAI_MODEL=openrouter/free
```

Modelos gratuitos têm limites de uso e a disponibilidade pode variar. Não envie
dados pessoais do aluno nos prompts.

No droplet, o app roda pelo kit com Gunicorn, Nginx, HTTPS e PostgreSQL (desde
26/12/2026; o SQLite fica só para desenvolvimento e testes). Cópia diária do banco
e restauração em `deploy/BACKUP-E-LOGS.md`.

O "Gerar lote de questões com OpenAI" do painel e do admin saiu em 30/12/2026 (a trilha saiu do app em 26/12).
As questões do Método são geradas pelo worker (`manage.py worker`). A chave da IA nunca é enviada ao navegador nem
salva no banco.

## Operação do piloto

1. Em http://127.0.0.1:8000/painel/ crie um usuário comum sem permissões administrativas. O banco inicia com 320 referências bancárias.
2. Entre como aluno em http://127.0.0.1:8000/ em outro perfil do navegador. Envie a preparação. O piloto usa 25 min por bloco e 5 min de intervalo.
3. No painel, em Pedidos, abra o pedido do aluno e copie o texto de produção para a IA escolhida. Confira o edital separadamente. Não inclua dados pessoais nos campos de objetivo.
4. Em Lotes, adicione um lote para o pedido, informe o modelo e cole o JSON gerado no campo Material. Para testar, use example.json. Salve como rascunho. O formato aceita de 1 a 50 listas por lote, figuras em barras e gabaritos indexados de 0 a 4.
5. Confira manualmente os conteúdos, enunciados, gráficos, alternativas e resoluções. O validador verifica formato, sem atestar a matemática. Após conferir, abra o lote, marque Aprovado e salve. A publicação é imutável nesta versão. Cada importação gera novos registros, sem deduplicação automática.
6. No perfil do aluno, atualize a página. A lista agora estará disponível. Após a entrega, o painel oferece o histórico recente no pedido para orientar a geração do próximo lote. O plano mais recente substitui o texto anterior e as listas vão se acumulando.
7. A demonstração estática é independente do servidor. Guarda a sessão no navegador e usa uma lista fictícia de exemplo, sem adaptação automática. No Django as tentativas finalizadas ficam no banco e rascunhos no navegador. Use perfis de navegador individuais.

## Servidor

SQLite é usado apenas para desenvolvimento. Para PostgreSQL defina PGHOST, PGDATABASE, PGUSER, PGPASSWORD e PGPORT antes de migrar. PGSSLMODE usa prefer quando o banco está na mesma máquina (localhost ou socket) e require nos outros casos. Para copiar um SQLite existente use python manage.py copiar_banco (passo a passo em deploy/MIGRAR-POSTGRES.md). Em homologação use chave persistente em segredo, DEBUG=0, HOSTS com domínios separados por vírgulas, HTTPS, python manage.py collectstatic --noinput e gunicorn wsgi:application atrás de proxy configurado para HTTPS. Não sirva a pasta do projeto diretamente. Verifique python manage.py check --deploy, limites de requisição, proteção de acesso, backups e restauração antes de abrir a alunos reais.

Não há cobrança, integração com fornecedores de questões, API de IA, leitura de manuscritos, áudio, sincronização de rascunhos ou aplicação automática de regras de domínio. A marca em SVG é provisória. Os simulados de exemplo são autorais.

As seções 0.2 a 0.6 contam como o piloto começou. A régua de dificuldade (nível de 0 a 10,
notas e justificativa) saiu do app em 26/12/2026 e a trilha também; o que a régua gravou no
acervo fica no banco, sem uso, e nenhuma tela, filtro ou pedido à IA usa mais.

## 0.2 · Ficha de questões

Em Django, abra /#admin ou clique em Admin no cabeçalho. O superusuário já possui acesso. Para delegar somente o catálogo, habilite membro da equipe e atribua core.view_questao ao usuário. O painel também oferece o link Abrir ficha em cada linha de questões. A consulta /acervo/ exige a mesma autorização. Mostra dados do material e métricas agregadas de tentativas entregues, incluindo repetições e respostas em branco. Níveis são estimativas informadas na produção do material. A tela é de leitura. Para editar, revise o rascunho do lote antes de aprovar.

Na prévia estática, #admin apenas alterna telas para demonstrar o catálogo local. Não use essa prévia para armazenar dados privados ou aplicar avaliações reais.

## 0.3 · Indicadores de dificuldade (régua extinta em 26/12/2026)

Aplique python manage.py migrate após fazer backup do banco. O JSON continua usando nivel para a estimativa, com nivel_solicitado opcional entre 0 e 10. Lotes antigos preservam o nível estimado, sem inventar a meta. A geração manual solicita uma estimativa após a resolução. Não há classificador calibrado integrado.

A dificuldade empírica é calculada nas respostas registradas, sem aceitar valores de taxa enviados pelo produtor. Para cada ID de questão e aluno considera-se a primeira resposta entregue (inclusive em branco). A taxa de erro em percentual depende da população. Uma nova importação cria outros IDs, sem combinar amostras de itens semelhantes. Sem entregas, a taxa permanece indisponível. Na demonstração, a única amostra possível é a do navegador, a partir da versão 0.3. As metas do exemplo são ilustrativas.

## 0.4 · Banco do Brasil

O repositório não leva banco de dados (o db.sqlite3 de desenvolvimento saiu em 27/12/2026, achado M1 da auditoria). Para instalação nova, crie a base com python manage.py migrate. Em uma instalação existente, preserve o banco e a SECRET_KEY, faça backup e execute python manage.py migrate. A migração 0004 é de sentido único. Para voltar à versão anterior, restaure o backup.

- Em Admin, escolha Históricas, uma disciplina ou um caderno. A referência tem um UUID permanente. O ID numérico da questão é local da instalação. Os enunciados foram reescritos e os dados de figuras foram convertidos em texto. As resoluções são da Vortte. Confira o original e o gabarito pelos links da ficha. Estimativas de dificuldade e classificações são editoriais. A anulada permanece sem resposta correta e sem nível.
- Ao escolher Banco do Brasil e Agente Comercial, o pedido de produção inclui automaticamente as estatísticas recalculadas e as habilidades com resolução conferida. A amostra pesa cada item igualmente. A produção continua manual com IA externa, sem chamada de API. Sempre confira o edital e a matemática antes de aprovar.
- Para testar no Django, em Pedidos selecione a preparação e a ação Preparar simulado BB. Revise o rascunho em Lotes e marque Aprovado. O simulado de 10 itens é autoral e fixo. Ele nunca entra nos cálculos históricos.
- Na prévia estática privada, Admin mostra uma cópia dos dados, com pedido para copiar em Perfil usado pela IA. Inicie uma preparação BB com Agente Comercial para testar o simulado. A prévia não tem autenticação própria. Não publique dist como site aberto. A distribuição Django exclui previa-bb.json dos estáticos. exportar_previa.py é apenas para exportação a partir de instalação limpa.

## 0.5 · Figuras e seleção de provas

No Admin, abra Ver exemplos de figuras e expressões. O filtro Com figura mostra oito fichas históricas adaptadas com recursos visuais. A matriz, o sistema, as tabelas e os desenhos são construídos com dados estruturados. O simulado autoral criado nesta versão inclui visuais nas questões 3, 5 e 10. Materiais antigos publicados permanecem imutáveis. O modelo aceita um recurso por questão e não interpreta LaTeX, SVG arbitrário ou fotografias. Veja os formatos aceitos em core/visuais.py.

## 0.6 · Histórico bancário de exatas

O seletor Histórico de provas no Admin separa BB (195 itens), Caixa (68) e Banco do Nordeste (57). Os 28 cadernos têm 24 datas de aplicação. A cobertura considera o nível médio bancário geral, sem TI. Há um modelo por aplicação antiga e seis cadernos do BB de 2021 e 2023. A prova de 2018 do BB tem perfil distinto e serve para estudo histórico. Maio e setembro de 2024 da Caixa correspondem a aplicações diferentes da mesma seleção.

As migrações 0006 a 0008 acrescentam o histórico a uma base existente com python manage.py migrate. Faça backup antes. A migração é de sentido único. A base distribuída já contém as migrações e não inclui usuários. Mantenha o SQLite demonstrativo fora de produção.

Cada ficha traz adaptação em português, localização no PDF, gabarito do caderno, resolução e análise. Algumas versões são abertas, com os distratores apenas no original. Em 2011 os gabaritos do BB são preliminares. Em março de 2011 as cópias indexadas do IESDE não permitiram verificação de hash e podem exigir outra fonte. A expressão da questão 39 tem fonte adicional. Pontos sem comprovação ficam nulos. A banca não atribuiu os níveis de dificuldade.

A classificação considera o par questão e resolução. O nível é uma estimativa editorial de 0 a 10. A assinatura registra enunciado, recurso visual, resolução, conteúdo, nível e justificativa. Uma alteração no par requer nova análise. A verificação técnica não substitui a revisão matemática. O perfil exige solução, gabarito compatível, classificação, assinatura e ausência de anulação ou pendência. Há três pendências (BB 2011 fevereiro Q35, BB 2018 Q25 e BNB 2010 Q25) e três anulações (BNB 2010 Q28 e Q36, BB 2023 C Q30). Os 314 itens restantes têm pesos iguais no perfil histórico. Os percentis usam interpolação linear. A letra do gabarito segue o original, inclusive nas adaptações abertas.

Para simular, o pedido prioriza BB 2021/2023, Caixa 2024 e BNB 2024. O histórico mais antigo dá variações de treino. O pedido para IA continua manual, sujeito a revisão. Antes de publicar, confira o edital e as fontes. Cursos de TI e de nível superior não fazem parte deste recorte.

## Deploy pelo GitHub Actions

No droplet, o site roda pelo kit: serviço `kit-vortte-concursos` (porta 8100),
código em `/opt/apps/vortte-concursos/current`, configuração em
`/etc/kit/env/vortte-concursos.env` e banco PostgreSQL no próprio droplet (dados de acesso no `.env`).
O webhook do kit publica o código, migra o banco e reinicia o site a cada push.

O workflow `.github/workflows/deploy.yml` roda os testes, espera o kit terminar de
publicar (confere arquivo por arquivo com este commit), reinstala e reinicia o
`vortte-worker` (gera treinos livres e folhas do método com IA) e confere o site no ar.
O arquivo `deploy/vortte-worker.service` é a única configuração de servidor
mantida neste repositório; o resto (site, nginx, HTTPS) é do kit.

Log do gerador: `sudo journalctl -u vortte-worker -f`

Secrets do repositório (Settings › Secrets and variables › Actions):

- `DROPLET_HOST`: IP do droplet
- `DROPLET_USER`: usuário SSH com sudo sem senha (ex.: `root`)
- `DROPLET_SSH_KEY`: chave privada que entra nesse usuário

Para criar a chave, no droplet:

```bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/github_deploy -C github-actions
cat ~/.ssh/github_deploy.pub >> ~/.ssh/authorized_keys
cat ~/.ssh/github_deploy   # copie tudo para o secret DROPLET_SSH_KEY
```

## Fórmulas em LaTeX

Enunciados, alternativas, resoluções e teorias usam LaTeX: `\(...\)` na linha e
`\[...\]` em destaque. O cifrão não serve de delimitador porque `R$` aparece em
quase toda questão. O KaTeX fica em `dist/` (sem CDN) e o `dist/formulas.js`
renderiza tudo que entra na tela. O acervo antigo foi convertido por
`core/latex.py`, e a migração `0011_latex` converte o que já está no banco.

> Espelho temporário (30/12/2026 a ~01/01/2027) só para rodar os testes e o deploy no GitHub Actions. O repositório de verdade é privado.
