"""Copia todos os dados entre o SQLite e o banco configurado (PostgreSQL), tabela por tabela.

Uso na troca de SQLite para PostgreSQL (com PGHOST no ambiente):

    python manage.py copiar_banco --de-sqlite /var/lib/apps/vortte-concursos/db.sqlite3 --checar
    python manage.py copiar_banco --de-sqlite /var/lib/apps/vortte-concursos/db.sqlite3 --copiar
    python manage.py copiar_banco --de-sqlite /var/lib/apps/vortte-concursos/db.sqlite3 --conferir

Para voltar ao SQLite com o que foi gravado no PostgreSQL (arquivo novo, nunca o antigo):

    python manage.py copiar_banco --para-sqlite /var/lib/apps/vortte-concursos/db-volta.sqlite3 --copiar

- --checar não grava nada: confere se as migrações batem e procura dado que o PostgreSQL recusaria
  (texto maior que o limite do campo, caractere nulo).
- --copiar apaga o destino e copia tudo numa transação só: ou vai tudo, ou nada muda.
  Recusa se o destino já tiver usuários, a não ser com --substituir.
  No fim confere linha por linha e desfaz tudo se algo não bater.
- --conferir compara linha por linha, sem gravar.

Os valores passam pelos campos do Django (datas, JSON, verdadeiro/falso, binário),
mas as datas automáticas (criado, atualizado) não são recalculadas: ficam as originais.
"""

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.core.management.color import no_style
from django.db import DEFAULT_DB_ALIAS, connections, models, transaction
from django.db.migrations.recorder import MigrationRecorder

ALIAS_SQLITE = "sqlite_copia"
LOTE = 500


def registrar_sqlite(caminho):
    base = connections.settings[DEFAULT_DB_ALIAS]
    novo = {k: v for k, v in base.items() if k in ("TIME_ZONE", "TEST")}
    novo.update(
        ENGINE="django.db.backends.sqlite3",
        NAME=str(caminho),
        USER="",
        PASSWORD="",
        HOST="",
        PORT="",
        OPTIONS={},
        ATOMIC_REQUESTS=False,
        AUTOCOMMIT=True,
        CONN_MAX_AGE=0,
        CONN_HEALTH_CHECKS=False,
    )
    novo.setdefault("TIME_ZONE", None)
    novo.setdefault("TEST", {"NAME": None, "CHARSET": None, "COLLATION": None, "MIGRATE": True, "MIRROR": None})
    connections.settings[ALIAS_SQLITE] = novo


def modelos():
    """Todas as tabelas que o Django conhece, inclusive as de muitos-para-muitos."""
    for m in apps.get_models(include_auto_created=True):
        if m._meta.proxy or not m._meta.managed:
            continue
        yield m


def campos(m):
    return [f for f in m._meta.concrete_fields]


def linhas(m, alias):
    """Linhas já convertidas para Python, na ordem da chave primária."""
    nomes = [f.attname for f in campos(m)]
    qs = m._base_manager.using(alias).order_by("pk").values_list(*nomes)
    return qs.iterator(chunk_size=LOTE)


def migracoes(alias):
    rec = MigrationRecorder(connections[alias])
    if not rec.has_table():
        return set()
    return {(a, n) for a, n in rec.migration_qs.values_list("app", "name")}


class Command(BaseCommand):
    help = "Copia todos os dados entre um arquivo SQLite e o banco configurado (PostgreSQL) e confere linha por linha."

    def add_arguments(self, parser):
        lado = parser.add_mutually_exclusive_group(required=True)
        lado.add_argument("--de-sqlite", metavar="ARQUIVO", help="Origem: arquivo SQLite. Destino: banco configurado.")
        lado.add_argument("--para-sqlite", metavar="ARQUIVO", help="Origem: banco configurado. Destino: arquivo SQLite novo.")
        acao = parser.add_mutually_exclusive_group(required=True)
        acao.add_argument("--checar", action="store_true", help="Só confere, não grava nada.")
        acao.add_argument("--copiar", action="store_true", help="Apaga o destino e copia tudo.")
        acao.add_argument("--conferir", action="store_true", help="Compara origem e destino linha por linha.")
        parser.add_argument("--substituir", action="store_true", help="Deixa copiar por cima de um destino que já tem usuários.")

    def log(self, msg):
        self.stdout.write(msg)
        self.stdout.flush()

    def handle(self, *args, **o):
        if connections[DEFAULT_DB_ALIAS].vendor != "postgresql":
            raise CommandError("O banco configurado não é PostgreSQL. Defina PGHOST e as outras variáveis PG* antes.")
        caminho = o["de_sqlite"] or o["para_sqlite"]
        registrar_sqlite(caminho)
        if o["de_sqlite"]:
            self.origem, self.destino = ALIAS_SQLITE, DEFAULT_DB_ALIAS
            from pathlib import Path

            if not Path(caminho).is_file():
                raise CommandError(f"Arquivo não encontrado: {caminho}")
        else:
            self.origem, self.destino = DEFAULT_DB_ALIAS, ALIAS_SQLITE
            if o["copiar"]:
                # Arquivo novo com as mesmas tabelas do código atual.
                call_command("migrate", database=ALIAS_SQLITE, verbosity=0, interactive=False)

        try:
            self.executar(o)
        finally:
            connections[ALIAS_SQLITE].close()

    def executar(self, o):
        self.log(f"origem: {connections[self.origem].vendor}  ·  destino: {connections[self.destino].vendor}")
        self.checar_migracoes()
        if o["checar"]:
            problemas = self.procurar_problemas()
            self.contar()
            if problemas:
                raise CommandError(f"{problemas} problema(s) acima. Nada foi gravado.")
            self.log("Tudo certo para copiar. Nada foi gravado.")
        elif o["copiar"]:
            if self.procurar_problemas():
                raise CommandError("Corrija os problemas acima antes de copiar. Nada foi gravado.")
            self.copiar(o["substituir"])
        else:
            diferencas = self.conferir()
            if diferencas:
                raise CommandError(f"{diferencas} diferença(s) entre origem e destino.")
            self.log("Origem e destino iguais, linha por linha.")

    # ---------- checagens ----------
    def checar_migracoes(self):
        a, b = migracoes(self.origem), migracoes(self.destino)
        if not a:
            raise CommandError("A origem não tem tabela de migrações: não parece um banco deste app.")
        if a != b:
            so_origem = sorted(a - b)[:10]
            so_destino = sorted(b - a)[:10]
            raise CommandError(
                "As migrações da origem e do destino não batem. Rode o migrate nos dois com o mesmo código.\n"
                f"Só na origem: {so_origem}\nSó no destino: {so_destino}"
            )
        self.log(f"migrações iguais nos dois lados ({len(a)})")

    def procurar_problemas(self):
        """Dado que o SQLite aceita e o PostgreSQL recusa."""
        total = 0
        for m in modelos():
            textos = [
                (i, f)
                for i, f in enumerate(campos(m))
                if isinstance(f, (models.CharField, models.TextField))
            ]
            if not textos:
                continue
            for row in linhas(m, self.origem):
                for i, f in textos:
                    v = row[i]
                    if not isinstance(v, str):
                        continue
                    if f.max_length and isinstance(f, models.CharField) and len(v) > f.max_length:
                        total += 1
                        self.log(f"  {m._meta.db_table}.{f.column} (id {row[0]}): {len(v)} caracteres, limite {f.max_length}")
                    if "\x00" in v:
                        total += 1
                        self.log(f"  {m._meta.db_table}.{f.column} (id {row[0]}): tem caractere nulo")
        if total == 0:
            self.log("nenhum texto acima do limite ou com caractere nulo")
        return total

    def contar(self):
        for m in modelos():
            a = m._base_manager.using(self.origem).count()
            b = m._base_manager.using(self.destino).count()
            if a or b:
                self.log(f"  {m._meta.db_table}: origem {a}, destino {b}")

    # ---------- cópia ----------
    def copiar(self, substituir):
        from django.contrib.auth.models import User

        if not substituir and User.objects.using(self.destino).exists():
            raise CommandError(
                "O destino já tem usuários. Para não apagar dados de produção por engano, a cópia parou. "
                "Use --substituir só se tiver certeza."
            )
        dst = connections[self.destino]
        lista = list(modelos())
        with dst.constraint_checks_disabled():
            with transaction.atomic(using=self.destino):
                self.apagar(dst, lista)
                for m in lista:
                    n = self.copiar_tabela(dst, m)
                    if n:
                        self.log(f"  {m._meta.db_table}: {n}")
                with dst.cursor() as c:
                    for sql in dst.ops.sequence_reset_sql(no_style(), lista):
                        c.execute(sql)
                if dst.vendor == "postgresql":
                    with dst.cursor() as c:
                        c.execute("SET CONSTRAINTS ALL IMMEDIATE")  # confere as chaves estrangeiras agora
                diferencas = self.conferir()
                if diferencas:
                    raise CommandError(f"{diferencas} diferença(s) depois da cópia. Nada foi gravado.")
        if dst.vendor == "sqlite":
            dst.check_constraints()
        self.log("Cópia concluída e conferida linha por linha.")

    def apagar(self, dst, lista):
        qn = dst.ops.quote_name
        tabelas = [m._meta.db_table for m in lista]
        with dst.cursor() as c:
            if dst.vendor == "postgresql":
                c.execute("TRUNCATE " + ", ".join(qn(t) for t in tabelas) + " RESTART IDENTITY CASCADE")
            else:
                for t in tabelas:
                    c.execute(f"DELETE FROM {qn(t)}")

    def copiar_tabela(self, dst, m):
        qn = dst.ops.quote_name
        fs = campos(m)
        sql = "INSERT INTO {} ({}) VALUES ({})".format(
            qn(m._meta.db_table), ", ".join(qn(f.column) for f in fs), ", ".join(["%s"] * len(fs))
        )
        total, lote = 0, []
        with dst.cursor() as c:
            for row in linhas(m, self.origem):
                lote.append([f.get_db_prep_save(v, connection=dst) for f, v in zip(fs, row)])
                if len(lote) >= LOTE:
                    c.executemany(sql, lote)
                    total += len(lote)
                    lote = []
            if lote:
                c.executemany(sql, lote)
                total += len(lote)
        return total

    # ---------- conferência ----------
    def conferir(self):
        diferencas = 0
        for m in modelos():
            a = m._base_manager.using(self.origem).count()
            b = m._base_manager.using(self.destino).count()
            if a != b:
                diferencas += 1
                self.log(f"  {m._meta.db_table}: {a} linhas na origem, {b} no destino")
                continue
            nomes = [f.attname for f in campos(m)]
            if isinstance(m._meta.pk, models.IntegerField):
                pares = zip(linhas(m, self.origem), linhas(m, self.destino))
            else:
                # Chave de texto: cada banco ordena texto de um jeito, então compara pela chave.
                i = [f.attname for f in campos(m)].index(m._meta.pk.attname)
                da = {r[i]: r for r in linhas(m, self.origem)}
                db = {r[i]: r for r in linhas(m, self.destino)}
                pares = ((da[k], db.get(k)) for k in sorted(da, key=str))
            for ra, rb in pares:
                if rb is None:
                    diferencas += 1
                    self.log(f"  {m._meta.db_table} id {ra[0]}: falta no destino")
                    break
                if ra != rb:
                    diferencas += 1
                    col = next(n for n, x, y in zip(nomes, ra, rb) if x != y)
                    self.log(f"  {m._meta.db_table} id {ra[0]}: coluna {col} diferente")
                    break
        return diferencas
