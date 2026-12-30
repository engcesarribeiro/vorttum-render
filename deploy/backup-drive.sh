#!/usr/bin/env bash
# Cópia diária do banco do Vortte Concursos no Google Drive, criptografada (achado N11 da auditoria de 28/12/2026).
#
# Faz pg_dump do PostgreSQL do app, manda para o Google Drive pelo rclone, trancado com uma senha (remote "crypt" do
# rclone sobre o Drive; a senha fica também no droplet, então quem invadir o droplet abre e apaga as cópias),
# confere a cópia que chegou e apaga as antigas: ficam as 30 últimas e a primeira de cada mês por 12 meses.
# Se algo falha, grava no journal e manda e-mail para a equipe pelo próprio app (manage.py avisar_equipe, mesmo endereço dos alertas de erro).
#
# Roda como root no droplet. Passo a passo em deploy/BACKUP-E-LOGS.md.
#
#   vortte-backup-drive instalar              copia este script para /usr/local/sbin e cria o agendamento (desligado)
#   vortte-backup-drive configurar            liga o rclone ao Google Drive e cria a senha da criptografia
#   vortte-backup-drive copiar                faz uma cópia agora (é o que o agendamento roda todo dia)
#   vortte-backup-drive listar                mostra as cópias que estão no Drive
#   vortte-backup-drive testar-restauracao    baixa a última cópia, restaura num banco de teste, compara e apaga o teste
#   vortte-backup-drive baixar [NOME]         baixa uma cópia (a última, sem NOME) para /var/backups/vortte-backup-drive/
#   vortte-backup-drive restaurar ARQUIVO     põe a cópia no lugar do banco no ar, roda o migrate e apaga de novo as contas excluídas
#   vortte-backup-drive reaplicar-exclusoes [LISTA]  apaga de novo as contas excluídas (com a lista que o restaurar guardou)
#   vortte-backup-drive ligar | desligar      liga ou desliga a cópia diária (03:30 de Fortaleza)
#   vortte-backup-drive status                agendamento, última execução e últimas linhas do registro

set -Eeuo pipefail
umask 077

APP="${APP:-vortte-concursos}"
ENV_FILE="${ENV_FILE:-/etc/kit/env/$APP.env}"
APP_DIR="${APP_DIR:-/opt/apps/$APP/current}"
VENV="${VENV:-/opt/apps/$APP/venv}"
USUARIO_APP="${USUARIO_APP:-www-data}"
DRIVE="${DRIVE:-vortte-drive}"                  # remote do Google Drive no rclone
CRIPTO="${CRIPTO:-vortte-cripto}"               # remote crypt (por cima do Drive)
PASTA_DRIVE="${PASTA_DRIVE:-vortte-backup-banco}"  # pasta que aparece no Drive (dentro, nomes embaralhados)
DESTINO="${DESTINO:-$CRIPTO:banco}"
MANTER_DIARIAS="${MANTER_DIARIAS:-30}"
MANTER_MENSAIS="${MANTER_MENSAIS:-12}"
TRABALHO="${TRABALHO:-/var/tmp/vortte-backup-drive}"
ANTES_DIAS="${ANTES_DIAS:-7}"   # dias que a cópia do banco de antes de um restaurar fica no disco (achado V28)
BAIXADAS="${BAIXADAS:-/var/backups/vortte-backup-drive}"   # pasta própria (achado Q56: não mexe na do kit)
MARCA="${MARCA:-/var/lib/vortte-backup/ultima-copia}"     # o worker avisa se ela passar de 48 h (achado Q58)
TRAVA="${TRAVA:-/run/lock/vortte-backup-drive.lock}"
INSTALADO="${INSTALADO:-/usr/local/sbin/vortte-backup-drive}"
UNIDADES="${UNIDADES:-/etc/systemd/system}"
SERVICO="vortte-backup-drive"
HORARIO="${HORARIO:-*-*-* 03:30:00 America/Fortaleza}"
AVISAR="${AVISAR:-1}"     # 0 = não manda e-mail na falha (testes)
# Caminho fixo da configuração do rclone: o systemd pode rodar o serviço sem HOME.
export RCLONE_CONFIG="${RCLONE_CONFIG:-/root/.config/rclone/rclone.conf}"
PREFIXO="$APP-"
# Escopo "drive.file": o rclone só enxerga o que ele mesmo criou no Drive, não o resto dos seus arquivos.
AUTORIZAR_PC='rclone authorize "drive" "eyJzY29wZSI6ImRyaXZlLmZpbGUifQ"'

ETAPA=inicio
NOME=""

# A cópia do banco de antes de um restaurar (antes-de-restaurar-*.dump) está sem criptografia: fica no máximo
# ANTES_DIAS dias e sai na cópia diária ou no próximo restaurar (achado V28 da auditoria de 30/12).
faxina_antes() {
  if [ -d "$TRABALHO" ]; then
    find "$TRABALHO" -maxdepth 1 -type f \( -name 'antes-de-restaurar-*.dump' -o -name 'exclusoes-*.json' \) \
      -mmin "+$((ANTES_DIAS * 24 * 60))" -print -delete \
      | while IFS= read -r velho; do log "apagado, com mais de $ANTES_DIAS dias: $velho"; done
  fi
}

# manage.py do app no ar, como o usuário do app e com o .env dele.
app_manage() {
  (cd "$APP_DIR" && com_env runuser -u "$USUARIO_APP" -- "$VENV/bin/python" manage.py "$@")
}

log() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*"; }
erro() { echo "ERRO: $*" >&2; exit 1; }
raiz() { [ "$(id -u)" = 0 ] || erro "rode como root (sudo)."; }
tem_rclone() { command -v rclone >/dev/null || erro "rclone não instalado. Rode: apt install -y rclone"; }
tem_remote() { rclone listremotes 2>/dev/null | grep -qx "$1:"; }
configurado() { tem_remote "$DRIVE" && tem_remote "$CRIPTO"; }
exige_config() { configurado || erro "rclone ainda não configurado. Rode: $(basename "$0") configurar"; }

# Lê o .env do app num subshell do jeito do systemd (CHAVE=valor por linha, aspas em volta saem, sem trocar $ nem
# rodar nada), para PGHOST, PGDATABASE, PGUSER, PGPASSWORD etc. e o resto que o manage.py usa. Achado Q59 da
# auditoria de 30/12: ler o .env como shell (". arquivo") mudava senha com $, aspas ou espaço.
com_env() {
  (
    while IFS= read -r linha || [ -n "$linha" ]; do
      linha="${linha%$'\r'}"
      linha="${linha#"${linha%%[![:space:]]*}"}"
      case "$linha" in ''|'#'*|';'*) continue ;; esac
      linha="${linha#export }"
      chave="${linha%%=*}"; valor="${linha#*=}"
      [ "$chave" != "$linha" ] || continue
      chave="${chave%"${chave##*[![:space:]]}"}"
      [[ "$chave" =~ ^[A-Za-z_][A-Za-z0-9_]*$ ]] || continue
      valor="${valor#"${valor%%[![:space:]]*}"}"
      if [[ ${#valor} -ge 2 && ( ( "${valor:0:1}" == '"' && "${valor: -1}" == '"' ) || ( "${valor:0:1}" == "'" && "${valor: -1}" == "'" ) ) ]]; then
        valor="${valor:1:${#valor}-2}"
      fi
      export "$chave=$valor"
    done < "$ENV_FILE"
    "$@"
  )
}

avisar() {
  # $1 assunto, $2 texto. Manda pelo app, como o usuário do app; falha no aviso só fica no journal.
  [ "$AVISAR" = 1 ] || { log "(aviso desligado) $1"; return 0; }
  if [ -x "$VENV/bin/python" ] && [ -f "$APP_DIR/manage.py" ]; then
    local como=()
    if [ "$(id -u)" = 0 ] && id "$USUARIO_APP" >/dev/null 2>&1; then como=(runuser -u "$USUARIO_APP" --); fi
    if (cd "$APP_DIR" && com_env "${como[@]}" "$VENV/bin/python" manage.py avisar_equipe "$1" "$2"); then
      return 0
    fi
  fi
  log "não consegui mandar o e-mail de aviso: $1"
}

ao_falhar() {
  local codigo=$?
  # Com set -E o trap vale também dentro dos subshells (com_env): lá só sai, quem avisa é o script principal.
  [ "$BASHPID" = "$$" ] || exit "$codigo"
  trap - ERR
  log "FALHOU na etapa: $ETAPA (código $codigo)"
  avisar "Cópia do banco no Drive falhou ($ETAPA)" "A cópia diária do banco do $APP para o Google Drive falhou.

Etapa: $ETAPA
Servidor: $(hostname)
Quando: $(date -u '+%d/%m/%Y %H:%M UTC')
${NOME:+Arquivo: $NOME
}
Para ver o que aconteceu, no droplet:
  journalctl -u $SERVICO -n 80 --no-pager

Para tentar de novo agora:
  vortte-backup-drive copiar

As cópias que já estavam no Drive continuam lá. A próxima tentativa é amanhã de madrugada."
  exit "$codigo"
}

# Nomes do jeito vortte-concursos-AAAA-MM-DD_HHMMSS.dump, em ordem do mais antigo para o mais novo.
listar_nomes() {
  rclone lsf --files-only "$DESTINO" 2>/dev/null \
    | grep -E "^${PREFIXO}[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.dump$" | sort || true
}

# Quais apagar: tudo menos as MANTER_DIARIAS mais novas e a primeira de cada um dos MANTER_MENSAIS meses mais novos.
escolher_velhas() {
  local nomes total
  nomes=$(cat)
  [ -n "$nomes" ] || return 0
  total=$(printf '%s\n' "$nomes" | wc -l)
  [ "$total" -gt "$MANTER_DIARIAS" ] || return 0
  local manter
  manter=$( {
    printf '%s\n' "$nomes" | tail -n "$MANTER_DIARIAS"
    # primeira cópia de cada mês (a lista já está em ordem), dos meses mais novos
    printf '%s\n' "$nomes" | awk -v p="$PREFIXO" '{ m = substr($0, length(p) + 1, 7); if (!(m in visto)) { visto[m] = 1; print } }' \
      | tail -n "$MANTER_MENSAIS"
  } | sort -u)
  printf '%s\n' "$nomes" | grep -vxF -f <(printf '%s\n' "$manter") || true
}

copiar() {
  raiz
  exec 9>"$TRAVA"
  flock -n 9 || erro "já tem uma cópia rodando."
  # Daqui em diante, qualquer falha manda o e-mail de aviso (inclusive configuração que sumiu).
  trap ao_falhar ERR
  ETAPA="apagar a cópia velha de antes de um restaurar"
  faxina_antes
  ETAPA="conferir a configuração"
  command -v rclone >/dev/null || { log "rclone não instalado (apt install -y rclone)"; false; }
  configurado || { log "rclone sem os remotes $DRIVE e $CRIPTO (vortte-backup-drive configurar)"; false; }
  [ -f "$ENV_FILE" ] || { log "não achei $ENV_FILE"; false; }
  com_env bash -c '[ -n "${PGHOST:-}" ]' || { log "o $ENV_FILE não tem PGHOST: o app não está no PostgreSQL"; false; }

  mkdir -p "$TRABALHO"; chmod 700 "$TRABALHO"
  find "$TRABALHO" -maxdepth 1 -name "${PREFIXO}*.dump" -mmin +60 -delete
  NOME="${PREFIXO}$(date +%Y-%m-%d_%H%M%S).dump"
  local arquivo="$TRABALHO/$NOME"
  # O banco sem criptografia nunca fica no disco depois que o comando acaba, dando certo ou não (achado Q57).
  trap 'rm -f -- "$TRABALHO/$NOME"' EXIT

  ETAPA="pg_dump"
  log "gerando $NOME"
  com_env pg_dump --format=custom --compress=9 --no-owner --file="$arquivo"
  ETAPA="conferir o pg_dump"
  [ -s "$arquivo" ] || { log "arquivo vazio"; false; }
  local itens
  itens=$(pg_restore --list "$arquivo" | grep -c ' TABLE DATA ' || true)
  [ "$itens" -gt 0 ] || { log "o pg_dump não tem dados de nenhuma tabela"; false; }
  log "pg_dump ok: $(du -h "$arquivo" | cut -f1), $itens tabelas com dados"

  ETAPA="enviar para o Drive"
  rclone copyto "$arquivo" "$DESTINO/$NOME" --retries 5 --low-level-retries 20 --stats 0
  ETAPA="conferir a cópia no Drive"
  # cryptcheck criptografa o arquivo local com o mesmo nonce e compara o hash com o que está no Drive
  rclone cryptcheck "$TRABALHO" "$DESTINO" --one-way --include "$NOME" 2>&1 | sed 's/^/  /'
  log "enviado e conferido: $DESTINO/$NOME"

  ETAPA="apagar cópias antigas"
  local velhas
  velhas=$(listar_nomes | escolher_velhas)
  if [ -n "$velhas" ]; then
    while IFS= read -r v; do
      [ "$v" = "$NOME" ] && continue
      rclone deletefile "$DESTINO/$v"
      log "apagada do Drive (vai para a lixeira): $v"
    done <<<"$velhas"
  fi
  rm -f -- "$arquivo"
  trap - ERR
  mkdir -p "$(dirname "$MARCA")"; chmod 755 "$(dirname "$MARCA")"
  touch "$MARCA"; chmod 644 "$MARCA"
  log "pronto. Cópias no Drive: $(listar_nomes | wc -l)"
}

configurar() {
  raiz; tem_rclone
  if configurado; then
    echo "Já está configurado ($DRIVE e $CRIPTO no rclone). Para refazer do zero:"
    echo "  rclone config delete $CRIPTO && rclone config delete $DRIVE"
    echo "Cuidado: com outra senha, as cópias antigas não abrem mais."
    exit 1
  fi
  tem_remote "$DRIVE" && erro "já existe o remote $DRIVE sem o $CRIPTO. Apague com: rclone config delete $DRIVE"
  tem_remote "$CRIPTO" && erro "já existe o remote $CRIPTO sem o $DRIVE. Apague com: rclone config delete $CRIPTO"

  cat <<EOF

1) Client ID próprio do Google (o do rclone é dividido com todo mundo e o Google costuma barrar com
   "rate_limit_exceeded"). Cole o Client ID e o Client secret do "App para computador" que você criou no
   Google Cloud. Para usar o do rclone, só aperte Enter no Client ID.

EOF
  local client_id client_secret=""
  read -r -p "Client ID: " client_id
  client_id=$(printf '%s' "$client_id" | tr -d '[:space:]')
  if [ -n "$client_id" ]; then
    case "$client_id" in
      *.apps.googleusercontent.com) ;;
      *) erro "o Client ID termina em .apps.googleusercontent.com. Nada foi gravado." ;;
    esac
    read -rs -p "Client secret (não aparece na tela): " client_secret; echo
    client_secret=$(printf '%s' "$client_secret" | tr -d '[:space:]')
    [ -n "$client_secret" ] || erro "faltou o Client secret. Nada foi gravado."
    AUTORIZAR_PC="rclone authorize \"drive\" --drive-scope drive.file --drive-client-id $client_id --drive-client-secret SEU_CLIENT_SECRET"
  fi

  cat <<EOF

2) No seu computador (que tem navegador), com o rclone instalado, rode (se ainda não rodou):

   $AUTORIZAR_PC

   (no Windows, rclone.exe no lugar de rclone). O navegador abre: entre na conta Google onde quer guardar
   as cópias e clique em Permitir. No terminal do computador aparece um texto entre
   "Paste the following into your remote machine --->" e "<---End paste".
   Copie a linha inteira que começa com { e termina com }.

3) Cole aqui embaixo e aperte Enter (o texto não aparece na tela).

EOF
  local token
  read -rs -p "Token do Google: " token; echo
  token=$(printf '%s' "$token" | tr -d '\r\n')
  case "$token" in
    \{*refresh_token*\}) ;;
    *) erro "isso não parece o token (precisa começar com { e ter refresh_token). Nada foi gravado." ;;
  esac

  cat <<EOF

4) Agora crie a senha que tranca as cópias. Guarde no seu gerenciador de senhas ANTES de continuar:
   sem ela ninguém abre as cópias, nem você. Ela fica só neste servidor (embaralhada) e com você.
   Use pelo menos 16 caracteres.

EOF
  local senha senha2
  read -rs -p "Senha das cópias: " senha; echo
  read -rs -p "Repita a senha: " senha2; echo
  [ "$senha" = "$senha2" ] || erro "as senhas não batem. Nada foi gravado."
  [ "${#senha}" -ge 16 ] || erro "a senha precisa ter pelo menos 16 caracteres. Nada foi gravado."
  local obscura
  obscura=$(printf '%s' "$senha" | rclone obscure -)
  unset senha senha2

  local conf
  conf=$(rclone config file | tail -n 1)
  mkdir -p "$(dirname "$conf")"; chmod 700 "$(dirname "$conf")"
  touch "$conf"; chmod 600 "$conf"
  # Escreve direto no arquivo (e não por "rclone config create"), para o token e a senha não passarem pela linha de comando.
  {
    echo
    echo "[$DRIVE]"
    echo "type = drive"
    echo "scope = drive.file"
    if [ -n "$client_id" ]; then
      echo "client_id = $client_id"
      echo "client_secret = $client_secret"
    fi
    echo "token = $token"
    echo
    echo "[$CRIPTO]"
    echo "type = crypt"
    echo "remote = $DRIVE:$PASTA_DRIVE"
    echo "filename_encryption = standard"
    echo "directory_name_encryption = true"
    echo "password = $obscura"
  } >>"$conf"
  unset token obscura client_secret

  echo
  echo "Conferindo o acesso ao Drive..."
  if ! rclone mkdir "$DESTINO" || ! rclone lsf "$DESTINO" >/dev/null; then
    rclone config delete "$CRIPTO"; rclone config delete "$DRIVE"
    echo
    echo "Não consegui falar com o Drive com esse token, então apaguei a configuração."
    echo "Gere o token de novo no computador e rode: vortte-backup-drive configurar"
    exit 1
  fi
  echo "Pronto: o servidor fala com o seu Drive (pasta $PASTA_DRIVE)."
  echo "Próximo passo: vortte-backup-drive copiar"
}

listar() {
  tem_rclone; exige_config
  local nomes
  nomes=$(listar_nomes)
  [ -n "$nomes" ] || { echo "Nenhuma cópia no Drive ainda."; return 0; }
  rclone lsl "$DESTINO" | sort -k4 | awk '{ printf "%10.1f KB  %s\n", $1/1024, $4 }'
  echo "$(printf '%s\n' "$nomes" | wc -l) cópias. A mais nova: $(printf '%s\n' "$nomes" | tail -n 1)"
}

baixar_para() {
  # $1 nome (vazio = a mais nova), $2 pasta. Imprime o caminho do arquivo baixado.
  local nome="$1" pasta="$2"
  [ -n "$nome" ] || nome=$(listar_nomes | tail -n 1)
  [ -n "$nome" ] || erro "nenhuma cópia no Drive."
  listar_nomes | grep -qxF "$nome" || erro "não achei $nome no Drive (veja: vortte-backup-drive listar)."
  mkdir -p "$pasta"; chmod 700 "$pasta"
  rclone copyto "$DESTINO/$nome" "$pasta/drive-$nome" --stats 0 >&2
  echo "$pasta/drive-$nome"
}

baixar() {
  raiz; tem_rclone; exige_config
  local arquivo
  arquivo=$(baixar_para "${1:-}" "$BAIXADAS")
  pg_restore --list "$arquivo" >/dev/null || erro "o arquivo baixado não abre no pg_restore."
  echo "Baixada e aberta: $arquivo"
  echo "Para pôr no ar no lugar do banco atual (apaga o que está lá): vortte-backup-drive restaurar $arquivo"
  echo "O arquivo está sem criptografia: depois de usar, apague com  rm $arquivo  (o restaurar apaga sozinho)."
}

testar_restauracao() {
  raiz; tem_rclone; exige_config
  TESTE_DB="${APP//-/_}_restauro_teste"
  TESTE_PASTA=$(mktemp -d "$TRABALHO-teste.XXXX")
  # Na saída, dando certo ou não, apaga o banco de teste e o arquivo baixado.
  trap 'rm -rf -- "$TESTE_PASTA"; runuser -u postgres -- dropdb --if-exists "$TESTE_DB" >/dev/null 2>&1 || true' EXIT
  local teste="$TESTE_DB" arquivo
  arquivo=$(baixar_para "${1:-}" "$TESTE_PASTA")
  # O usuário postgres precisa ler: a pasta e o arquivo passam a ser dele, sem abrir para os outros (achado Q57).
  chown -R postgres: "$TESTE_PASTA"; chmod 700 "$TESTE_PASTA"; chmod 600 "$arquivo"
  echo "Baixada: $(basename "$arquivo") ($(du -h "$arquivo" | cut -f1))"
  runuser -u postgres -- dropdb --if-exists "$teste" 2>/dev/null
  runuser -u postgres -- createdb "$teste"
  runuser -u postgres -- pg_restore --no-owner --no-privileges --exit-on-error -d "$teste" "$arquivo"
  echo "Restaurada no banco de teste $teste. Comparando com o banco no ar:"
  local sql="select 'usuarios', count(*) from auth_user
    union all select 'alunos', count(*) from core_aluno
    union all select 'questoes', count(*) from core_questao
    union all select 'migracoes', count(*) from django_migrations"
  local na_copia no_ar
  na_copia=$(runuser -u postgres -- psql -d "$teste" -tAF ' ' -c "$sql")
  no_ar=$(com_env psql -tAF ' ' -c "$sql")
  printf '%-12s %12s %12s\n' "" "na cópia" "no ar"
  join <(sort <<<"$na_copia") <(sort <<<"$no_ar") | awk '{ printf "%-12s %12s %12s\n", $1, $2, $3 }'
  echo "(Números diferentes são normais se alguém usou o app depois da cópia.)"
  echo "Banco de teste apagado. A cópia abre e tem os dados."
}

restaurar() {
  # Achado Q22 da auditoria de 30/12: o pg_restore --clean por cima do banco no ar falhava com cópia mais velha que o
  # código (tabela nova segurando o auth_user) e deixava o banco meio restaurado, o site parado e o migrate quebrado.
  # Aqui: guarda o banco atual, limpa o schema, restaura tudo numa transação só, roda o migrate com o código no ar e
  # só então sobe o site. Se a restauração falhar, volta o banco de antes.
  raiz
  local arquivo="${1:-}"
  [ -n "$arquivo" ] && [ -f "$arquivo" ] || erro "diga o arquivo: vortte-backup-drive restaurar /caminho/da/copia.dump"
  pg_restore --list "$arquivo" >/dev/null || erro "o arquivo não abre no pg_restore."
  [ -f "$ENV_FILE" ] || erro "não achei $ENV_FILE"
  local banco dono
  banco=$(com_env bash -c 'printf %s "${PGDATABASE:-}"'); dono=$(com_env bash -c 'printf %s "${PGUSER:-}"')
  [ -n "$banco" ] && [ -n "$dono" ] || erro "o $ENV_FILE não tem PGDATABASE e PGUSER."
  echo "Isto APAGA o banco $banco no ar e põe no lugar: $(basename "$arquivo")"
  echo "Antes, uma cópia do banco atual fica guardada em $TRABALHO por $ANTES_DIAS dias."
  local resposta
  read -r -p "Para seguir, digite RESTAURAR: " resposta
  [ "$resposta" = RESTAURAR ] || erro "nada foi feito."
  mkdir -p "$TRABALHO"; chmod 700 "$TRABALHO"
  faxina_antes
  local antes="$TRABALHO/antes-de-restaurar-$(date -u '+%Y-%m-%d_%H%M%S').dump"
  local exclusoes="$TRABALHO/exclusoes-$(date -u '+%Y-%m-%d_%H%M%S').json"
  systemctl stop vortte-worker "kit-$APP"
  # Lista das contas excluídas que está no banco de agora (achado V27): a cópia restaurada não tem as exclusões
  # feitas depois dela. Só id antigo, e-mail embaralhado e data.
  if ! app_manage reaplicar_exclusoes --exportar >"$exclusoes"; then
    systemctl start "kit-$APP" vortte-worker
    rm -f -- "$exclusoes"
    erro "não consegui ler a lista de contas excluídas do banco atual; nada foi mudado."
  fi
  com_env pg_dump -Fc -f "$antes" || { systemctl start "kit-$APP" vortte-worker; rm -f -- "$exclusoes"; erro "não consegui guardar o banco atual; nada foi mudado."; }
  local limpar="DROP SCHEMA public CASCADE; CREATE SCHEMA public AUTHORIZATION \"$dono\";"
  limpa() { runuser -u postgres -- psql -v ON_ERROR_STOP=1 -q -d "$banco" -c "$limpar"; }
  if limpa && com_env pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d "$banco" "$arquivo"; then
    echo "Cópia restaurada. Rodando o migrate com o código no ar..."
    if app_manage migrate --noinput; then
      echo "Apagando de novo as contas excluídas depois da data da cópia..."
      if app_manage reaplicar_exclusoes --de - <"$exclusoes"; then
        rm -f -- "$exclusoes"
      else
        echo "ATENÇÃO: não consegui apagar de novo as contas excluídas. Rode: vortte-backup-drive reaplicar-exclusoes $exclusoes"
      fi
    else
      echo "ATENÇÃO: o migrate falhou. O site sobe mesmo assim; veja o erro acima."
      echo "Depois de acertar o migrate (em até $ANTES_DIAS dias), rode: vortte-backup-drive reaplicar-exclusoes $exclusoes"
    fi
    if [[ "$(readlink -f "$arquivo")" == "$(readlink -f "$BAIXADAS")"/* ]]; then
      rm -f -- "$arquivo"   # a cópia baixada estava sem criptografia (achado Q56)
      echo "Arquivo baixado apagado: $arquivo"
    fi
  else
    echo "A restauração falhou. Voltando o banco de antes ($antes)..."
    limpa && com_env pg_restore --no-owner --no-privileges --exit-on-error --single-transaction -d "$banco" "$antes" \
      && { echo "Banco de antes de volta."; rm -f -- "$exclusoes"; } \
      || echo "ATENÇÃO: não consegui voltar o banco de antes. A cópia dele está em $antes."
  fi
  systemctl start "kit-$APP" vortte-worker
  echo "Site e worker no ar de novo. A cópia do banco de antes continua em $antes por $ANTES_DIAS dias"
  echo "(a cópia diária apaga depois; para apagar já: rm $antes)."
}

reaplicar_exclusoes() {
  # $1 = lista guardada pelo restaurar (vazio = só a lista que está no banco).
  raiz
  if [ -n "${1:-}" ]; then
    [ -f "$1" ] || erro "não achei a lista $1."
    app_manage reaplicar_exclusoes --de - <"$1"
    rm -f -- "$1"
  else
    app_manage reaplicar_exclusoes
  fi
}

instalar() {
  raiz
  local origem
  origem=$(readlink -f "$0")
  if [ "$origem" != "$(readlink -f "$INSTALADO" 2>/dev/null || true)" ]; then
    install -m 700 -o root -g root "$origem" "$INSTALADO"
  fi
  cat >"$UNIDADES/$SERVICO.service" <<EOF
[Unit]
Description=Vortte Concursos - cópia do banco no Google Drive (criptografada)
After=network-online.target postgresql.service
Wants=network-online.target

[Service]
Type=oneshot
Environment=HOME=/root
ExecStart=$INSTALADO copiar
Nice=10
IOSchedulingClass=idle
PrivateTmp=true
ProtectSystem=full
NoNewPrivileges=true
EOF
  cat >"$UNIDADES/$SERVICO.timer" <<EOF
[Unit]
Description=Cópia diária do banco do Vortte Concursos no Google Drive

[Timer]
OnCalendar=$HORARIO
RandomizedDelaySec=15min
Persistent=true

[Install]
WantedBy=timers.target
EOF
  chmod 644 "$UNIDADES/$SERVICO.service" "$UNIDADES/$SERVICO.timer"
  systemctl daemon-reload
  echo "Instalado: $INSTALADO e o agendamento $SERVICO.timer (ainda desligado)."
  command -v rclone >/dev/null || echo "Falta o rclone: apt install -y rclone"
  configurado || echo "Próximo passo: vortte-backup-drive configurar"
}

ligar() {
  raiz; exige_config
  systemctl enable --now "$SERVICO.timer"
  echo "Cópia diária ligada. Próxima:"
  systemctl list-timers "$SERVICO.timer" --no-pager | sed -n 2p
}

desligar() {
  raiz
  systemctl disable --now "$SERVICO.timer"
  echo "Cópia diária desligada. As cópias no Drive continuam lá."
}

status() {
  systemctl list-timers "$SERVICO.timer" --all --no-pager || true
  echo
  systemctl status "$SERVICO.service" --no-pager -n 0 2>/dev/null | sed -n '1,4p' || true
  echo
  journalctl -u "$SERVICO" -n 15 --no-pager 2>/dev/null || true
}

case "${1:-}" in
  copiar) copiar ;;
  configurar) configurar ;;
  listar) listar ;;
  baixar) baixar "${2:-}" ;;
  testar-restauracao) testar_restauracao "${2:-}" ;;
  restaurar) restaurar "${2:-}" ;;
  reaplicar-exclusoes) reaplicar_exclusoes "${2:-}" ;;
  instalar) instalar ;;
  ligar) ligar ;;
  desligar) desligar ;;
  status) status ;;
  _escolher_velhas) escolher_velhas ;;   # só para os testes
  *)
    sed -n '/^#   vortte-backup-drive/s/^#   //p' "$0"
    [ -n "${1:-}" ] && exit 1 || exit 0
    ;;
esac
