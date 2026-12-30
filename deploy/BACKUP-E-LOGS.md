# Cópia do banco fora do droplet e registros de acesso por 6 meses

Achados N11 e N12 da auditoria de 28/12/2026 (noite). Os dois são no servidor, fora do código do app: quem roda
os comandos é o César.

## N11 · Cópia do banco fora do droplet (Google Drive, de graça)

O kit guarda um `pg_dump` antes de cada deploy em `/var/backups/kit/vortte-concursos/` (os 20 últimos), no
próprio droplet. Se o droplet quebrar ou for apagado, essas cópias vão junto. Por isso o droplet também manda,
todo dia às 03:30 de Fortaleza, uma cópia do banco para o Google Drive do César, trancada com uma senha. Não custa nada: cada cópia tem uns 500 KB e ficam umas 42 (as 30 últimas e a primeira de cada mês por
12 meses), bem dentro dos 15 GB grátis do Google. O backup pago da DigitalOcean fica para quando houver aluno
pagando (decisão do César em 29/12/2026).

**O que esta cópia não cobre (achado Q24 da auditoria de 30/12):** o droplet precisa da senha e do acesso ao Drive
para mandar a cópia, então os dois ficam gravados nele (`/root/.config/rclone/rclone.conf`; a senha fica
embaralhada, mas dá para desembaralhar). Quem invadir o droplet como root consegue abrir as cópias e apagá-las
junto com o banco. A cópia protege contra droplet quebrado ou apagado, não contra invasão. Um destino em que o
droplet só escreve e não apaga (por exemplo, um bucket com regra de retenção) fica para quando houver aluno pagando
(decisão do César em 30/12/2026). Enquanto isso, baixar de vez em quando uma cópia para o computador dá essa proteção.

Quem faz o trabalho é o `deploy/backup-drive.sh`, instalado no droplet como `vortte-backup-drive`:

- `pg_dump` do banco, com os dados de acesso do `.env` do app (igual ao kit);
- envia pelo `rclone` para a pasta `vortte-backup-banco` do Drive, criptografado (conteúdo e nomes);
- confere a cópia que chegou (`rclone cryptcheck`) e apaga as antigas (vão para a lixeira do Drive);
- se algo falha, grava no journal e manda e-mail para a equipe (o mesmo endereço dos alertas de erro do app).

O rclone recebe só a permissão `drive.file`: ele enxerga só a pasta que ele mesmo criou, não o resto do Drive.

### Ligar (uma vez, uns 15 minutos)

Tudo como root no console do droplet, menos o passo 3, que é no seu computador. A versão do app com o script
precisa estar no ar.

1. Instalar o rclone:
   ```bash
   apt install -y rclone
   ```
2. Instalar o script e o agendamento (fica desligado até o passo 7):
   ```bash
   bash /opt/apps/vortte-concursos/current/deploy/backup-drive.sh instalar
   ```
3. **No seu computador**, crie o seu próprio acesso do Google (Client ID). O do rclone é dividido com todo mundo
   e o Google barra com "Erro 403: rate_limit_exceeded" (aconteceu em 29/12/2026). Grátis, uns 5 minutos, logado
   na mesma conta Google das cópias:
   1. https://console.cloud.google.com/ > seletor de projeto no topo > Novo projeto > nome `vortte-backup` > Criar.
      Deixe esse projeto selecionado.
   2. Menu > APIs e serviços > Biblioteca > procure "Google Drive API" > Ativar.
   3. Menu > Google Auth Platform (antiga "Tela de consentimento OAuth") > Começar: nome do app `vortte-backup`,
      seu e-mail de suporte, público **Externo**, seu e-mail de contato, aceite a política e Criar.
      Depois, em Público-alvo, clique em **Publicar app** e confirme. Sem isso o Google deixa o app "em teste"
      e o acesso cai sozinho em 7 dias.
   4. Clientes > Criar cliente > tipo **App para computador** > nome `rclone` > Criar. Copie o Client ID
      (termina em `.apps.googleusercontent.com`) e o Client secret. Os dois ficam só com você e no droplet.

   Depois, ainda no computador, instale o rclone:
   - Windows: baixe em https://rclone.org/downloads/ (Windows, Intel/AMD 64 bits) e descompacte.
     Abra a pasta descompactada, clique na barra de endereço do Explorer, digite `cmd` e aperte Enter.
   - Mac: `brew install rclone` no Terminal.

   Rode, trocando SEU_CLIENT_ID e SEU_CLIENT_SECRET:
   ```
   rclone authorize "drive" --drive-scope drive.file --drive-client-id SEU_CLIENT_ID --drive-client-secret SEU_CLIENT_SECRET
   ```
   (no Windows, `rclone.exe` no lugar de `rclone`). O navegador abre: entre na conta Google das cópias e
   permita. Se o Google avisar que o app não foi verificado, é o seu próprio app: Avançado > Acessar.
   O `--drive-scope drive.file` faz o rclone enxergar só a pasta que ele mesmo criar. No terminal aparece um
   bloco entre `Paste the following into your remote machine --->` e `<---End paste`. Copie a linha inteira,
   que começa com `{` e termina com `}`. Esse texto é a chave do Drive: não mande para ninguém, nem no chat.
4. **Antes do próximo passo, crie a senha das cópias** no seu gerenciador de senhas (16 caracteres ou mais).
   Sem ela ninguém abre as cópias, nem você. Ela fica no droplet (embaralhada) e com você.
5. Configurar (pede o Client ID, o Client secret, o texto do passo 3 e a senha duas vezes; o secret, o texto e
   a senha não aparecem na tela enquanto você cola ou digita):
   ```bash
   vortte-backup-drive configurar
   ```
   Termina em "Pronto: o servidor fala com o seu Drive". Se o token não servir, o comando apaga o que gravou e
   é só gerar outro no passo 3.
6. Testar uma cópia e a volta dela:
   ```bash
   vortte-backup-drive copiar
   vortte-backup-drive testar-restauracao
   ```
   O primeiro termina em "pronto. Cópias no Drive: 1". O segundo baixa a cópia, restaura num banco de teste,
   mostra usuários, alunos, questões e migrações lado a lado com o banco no ar e apaga o teste.
   No Drive aparece a pasta `vortte-backup-banco` com nomes embaralhados: é a criptografia.
7. Ligar a cópia diária:
   ```bash
   vortte-backup-drive ligar
   ```

### No dia a dia

- `vortte-backup-drive status`: quando roda de novo, como foi a última e as últimas linhas do registro.
- `vortte-backup-drive listar`: as cópias que estão no Drive.
- Falhou: chega e-mail "[Vortte] Cópia do banco no Drive falhou (etapa)". Ver o motivo com
  `journalctl -u vortte-backup-drive -n 80 --no-pager` e tentar de novo com `vortte-backup-drive copiar`.
- Se o Google cortar o acesso (senha da conta trocada, acesso removido em myaccount.google.com), refaça o
  passo 3 e: `rclone config delete vortte-drive`, depois `rclone config delete vortte-cripto` e o passo 5
  com **a mesma senha das cópias**.
- Script novo no repositório: rode de novo o passo 2 (o agendamento continua como estava).

### Restaurar de verdade

Apaga o banco no ar e põe a cópia no lugar. Só em caso de perda.

```bash
vortte-backup-drive listar
vortte-backup-drive baixar                      # a mais nova; ou: vortte-backup-drive baixar NOME
vortte-backup-drive restaurar /var/backups/vortte-backup-drive/drive-vortte-concursos-AAAA-MM-DD_HHMMSS.dump   # o caminho que o baixar mostrou
```

O `restaurar` pede para digitar RESTAURAR, para o site e o worker, guarda a lista de contas excluídas e uma cópia
do banco atual em `/var/tmp/vortte-backup-drive/`, limpa o banco, restaura a cópia inteira numa transação só, roda o
`migrate` com o código no ar (a cópia pode ser de antes da última versão), apaga de novo as contas excluídas e sobe o
site. Se a restauração falhar, ele volta o banco de antes.

Contas excluídas (achado V27 da auditoria de 30/12): a cópia restaurada traz de volta quem excluiu a conta depois da
data dela. Por isso o app guarda um registro mínimo de cada exclusão (tabela `ContaExcluida`: id antigo, SHA-256 do
e-mail com o sal do servidor e a data, sem ligação com a conta), pelo prazo das cópias (13 meses; a faxina diária do
worker apaga os mais velhos). O `restaurar` lê essa lista do banco de agora antes de trocar o banco
(`manage.py reaplicar_exclusoes --exportar`) e, depois do `migrate`, junta com a da cópia e apaga de novo as contas
que estão nela (`manage.py reaplicar_exclusoes --de -`), do mesmo jeito do "Excluir minha conta". Conta criada depois
da exclusão (mesmo e-mail ou id reaproveitado) não entra, e conta da equipe nunca é apagada. Se o `migrate` ou esse
passo falhar, o comando mostra o que rodar depois: `vortte-backup-drive reaplicar-exclusoes /var/tmp/vortte-backup-drive/exclusoes-....json`.
O sal é a `SECRET_KEY` do `.env` (ou `EXCLUSOES_SAL`, se existir); num droplet novo com outra chave, o e-mail não
bate mais, mas o id antigo continua valendo. Limite: com o droplet perdido, a lista vem só da cópia restaurada, então
uma conta excluída entre a última cópia e a perda (no máximo um dia) volta e precisa ser apagada à mão.

A cópia do banco de antes (`antes-de-restaurar-*.dump`, sem criptografia) e a lista de exclusões ficam no máximo
7 dias: a cópia diária (`copiar`) e o próximo `restaurar` apagam as mais velhas (achado V28 da auditoria de 30/12).
Para apagar já: `rm /var/tmp/vortte-backup-drive/antes-de-restaurar-*.dump`.
Antes (achado Q22 da auditoria de 30/12) o comando era um `pg_restore --clean` por cima do banco no ar, que com cópia
mais velha que o código deixava o banco meio restaurado, o site parado e o migrate seguinte quebrado.

O `baixar` guarda a cópia em `/var/backups/vortte-backup-drive/` (pasta própria; antes usava a do kit e mudava a
permissão dela). O arquivo baixado está sem criptografia: o `restaurar` apaga quando termina bem; sem restaurar,
apague à mão. O `copiar` nunca deixa o banco sem criptografia no disco, mesmo quando falha, e grava a hora da última
cópia em `/var/lib/vortte-backup/ultima-copia`: se ela passar de 48 horas, o worker do app manda um e-mail de alerta
(achados Q56, Q57 e Q58 da auditoria de 30/12). O `.env` é lido do jeito do systemd, sem trocar `$` (achado Q59).
A criptografia usa o sal padrão do rclone; trocar só numa instalação nova (as cópias antigas deixariam de abrir).

Droplet perdido: num droplet novo com o kit, o app e o PostgreSQL (`kit-postgres`), faça os passos 1, 2, 3 e 5
com **a mesma senha das cópias**, depois `vortte-backup-drive baixar` e `vortte-backup-drive restaurar ARQUIVO`.

## N12 · Registros de acesso por 6 meses (feito pelo César em 29/12/2026)

A política de privacidade diz que os registros de acesso (IP, data e hora) ficam 6 meses, como pede o Marco
Civil (art. 15). O app não grava isso no banco: quem grava é o nginx, e o padrão do Ubuntu guarda 14 dias.

1. Ver como está: `cat /etc/logrotate.d/nginx` e `ls -l /var/log/nginx/`.
2. Guardar 183 dias, um arquivo por dia, comprimido:
   `sudo sed -i -e 's/^\(\s*\)rotate [0-9]*/\1rotate 183/' -e 's/^\(\s*\)weekly/\1daily/' /etc/logrotate.d/nginx`
3. Conferir: `grep -E 'daily|rotate|compress' /etc/logrotate.d/nginx` (deve mostrar daily, rotate 183 e compress).
