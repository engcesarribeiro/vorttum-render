# Troca do SQLite para o PostgreSQL (produção)

Quem roda é o César, como root, no console do droplet. Tudo está no comando `kit-postgres` do kit
(repo `skills`); precisa do kit atualizado (`kit-atualizar`) e desta versão do app no ar.

## 1. Preparar e checar (site continua no ar)

```bash
kit-postgres vortte-concursos
```

Instala o PostgreSQL se faltar, cria o banco e a senha (guardada em `/etc/kit/env/vortte-concursos-pg.env`,
não aparece na tela), cria as tabelas e confere se os dados do SQLite passam inteiros.
Tem que terminar em "Tudo pronto e o site continua no SQLite". Pode rodar de novo sem estragar nada.

Opcional antes do passo 2: snapshot do droplet no painel da DigitalOcean.

## 2. Trocar (site fora do ar uns minutos)

Num horário de pouco uso, sem push durante a troca:

```bash
kit-postgres vortte-concursos --trocar
```

Pede para digitar SIM. Depois para o site e o worker, guarda cópia do SQLite e do `.env` em
`/var/backups/kit/vortte-concursos/`, copia tudo para o PostgreSQL, confere linha por linha,
liga o app no PostgreSQL e mostra o banco em uso, o número de usuários e se o site responde.
Se qualquer passo falhar, volta sozinho para o SQLite como estava e avisa.
O arquivo SQLite não é alterado. Não apague por pelo menos 30 dias.

## Como voltar atrás

- Logo depois da troca (o que foi gravado no PostgreSQL fica só lá):
  ```bash
  kit-postgres vortte-concursos --voltar
  ```
- Dias depois, levando o que foi gravado no PostgreSQL para um SQLite novo:
  ```bash
  kit-postgres vortte-concursos --voltar-com-dados
  ```
- Banco PostgreSQL estragado por uma migração: o kit guarda um `pg_dump` antes de cada deploy
  em `/var/backups/kit/vortte-concursos/pg-*.dump` (os 20 últimos). Restaurar o último:
  ```bash
  vortte-backup-drive restaurar "$(ls -1t /var/backups/kit/vortte-concursos/pg-*.dump | head -1)"
  ```
  (O `restaurar` restaura num banco limpo e roda o migrate depois; ver deploy/BACKUP-E-LOGS.md. O comando antigo,
  `pg_restore --clean` por cima do banco no ar, quebrava com cópia mais velha que o código: achado Q22.)
