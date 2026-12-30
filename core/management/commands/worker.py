import logging
import os
import time

from django.core.management.base import BaseCommand
from core.conexao import fechar_conexoes_velhas


class Command(BaseCommand):
    help = "Gera explicações guiadas, treinos livres, folhas e teorias do método Vortte, busca editais pedidos e roda o teste de custo do admin com a IA, um de cada vez."

    def add_arguments(self, parser):
        parser.add_argument("--uma-vez", action="store_true", help="Processa a fila e sai")
        parser.add_argument("--vigiar", default="", help="Pasta da versão no ar (ex.: /opt/apps/vortte-concursos/current): "
                            "quando o deploy troca a versão, o worker sai e o systemd o abre de novo com o código novo")

    def log(self, msg):
        self.stdout.write(msg)
        self.stdout.flush()

    def explicacao(self):
        from core.explicacao import gerar, vencer_paradas
        from core.models import ExplicacaoGuiada

        vencer_paradas()
        e = ExplicacaoGuiada.objects.filter(situacao="gerando").order_by("criada").first()
        if not e:
            return False
        from django.utils import timezone

        e.pego_em = timezone.now()  # marca a hora em que o worker pegou: o prazo conta daqui (achados Q16 e V7)
        e.save(update_fields=["pego_em", "atualizada"])
        inicio = time.time()
        e = gerar(e.pk)
        self.log(f"explicação da questão {e.questao_id}: {e.situacao} em {time.time() - inicio:.0f}s {e.erro}".rstrip())
        return True

    def treino(self):
        from core.models import TreinoLivre
        from core.treino_livre import gerar

        from django.utils import timezone

        # Treino excluído pelo aluno não é gerado (achado V19 da quinta auditoria); o DELETE já tira do "gerando".
        t = TreinoLivre.objects.filter(status="gerando", excluido=False).order_by("criado").first()
        if not t:
            return False
        t.pego_em = timezone.now()  # o prazo de 15 min conta daqui (achados Q16 e V7)
        t.save(update_fields=["pego_em", "atualizado"])
        inicio = time.time()
        self.log(f"treino {t.pk}: gerando")  # sem o título digitado pelo aluno (achado Q62)
        try:
            gerar(t.pk)
        except Exception as exc:
            # Nunca deixa um pedido preso em "gerando", senão a fila trava nele.
            TreinoLivre.objects.filter(pk=t.pk, status="gerando").update(
                status="erro", erro=f"Falha interna: {str(exc)[:300]}"
            )
            raise
        finally:
            t.refresh_from_db()
            self.log(f"treino {t.pk}: {t.status} em {time.time() - inicio:.0f}s {t.erro}".rstrip())
        return True

    def folhas(self, so_urgentes=False):
        from core.folhas import passo

        inicio = time.time()
        f = passo(so_urgentes)
        if not f:
            return False
        self.log(f"folha {f.nome()}: {f.situacao} em {time.time() - inicio:.0f}s {f.erro[:300]}".rstrip())
        return True

    def teoria(self):
        from core.teoria import passo

        inicio = time.time()
        t = passo()
        if not t:
            return False
        self.log(f"teoria {t.no} v{t.versao}: {t.situacao} em {time.time() - inicio:.0f}s {t.erro[:300]}".rstrip())
        return True

    def editais(self):
        from core.editais_pedidos import passo

        inicio = time.time()
        p = passo()
        if not p:
            return False
        self.log(f"edital pedido {p.pk}: {p.situacao} em {time.time() - inicio:.0f}s {p.erro[:300]}".rstrip())
        return True

    def teste_custo(self):
        from core.teste_custo import passo

        it = passo()
        if not it:
            return False
        self.log(f"teste de custo {it.teste_id}: {it.no} folha {it.tipo} {it.situacao} em {it.segundos:.0f}s, US$ {it.custo:.4f} {it.erro[:200]}".rstrip())
        return True

    def faxina_diaria(self):
        """Uma vez por dia: sessões vencidas saem do banco (achado Q53 da auditoria de 30/12: ninguém rodava o
        clearsessions) e confere se a cópia diária do banco no Drive está rodando (achado Q58)."""
        from django.core.management import call_command

        try:
            call_command("clearsessions")
        except Exception:  # noqa: BLE001
            logging.getLogger("core.worker").exception("Faxina das sessões falhou")
        try:
            # Exclusões de conta mais velhas que o prazo das cópias do banco (achado V27 da auditoria de 30/12).
            from core.legal import faxina_exclusoes

            faxina_exclusoes()
        except Exception:  # noqa: BLE001
            logging.getLogger("core.worker").exception("Faxina das exclusões falhou")
        marca = os.getenv("BACKUP_MARCA", "/var/lib/vortte-backup/ultima-copia")
        try:
            idade = time.time() - os.stat(marca).st_mtime
        except OSError:
            return  # cópia no Drive não instalada (ou ainda sem a 1ª cópia): nada a avisar
        if idade > 48 * 3600:
            # ERROR vira e-mail de alerta para a equipe (core/alertas.py).
            logging.getLogger("core.worker").error(
                "A cópia diária do banco no Google Drive não roda há %d horas. Confira o timer vortte-backup-drive.",
                idade // 3600)

    def _versao(self, pasta):
        try:
            st = os.stat(pasta)
            return (st.st_dev, st.st_ino)
        except OSError:
            return None

    def handle(self, *args, **opts):
        self.log("vortte-worker iniciado")
        if not opts.get("uma_vez"):
            # Com um worker só, o que estava "gerando" quando ele parou (deploy, reinício) foi interrompido: volta para
            # a fila na hora, sem esperar o prazo de 30 min (achado Q37 da auditoria de 30/12).
            from django.utils import timezone

            from core.models import FolhaGerada

            n = FolhaGerada.objects.filter(situacao="gerando").update(situacao="pendente", atualizada=timezone.now())
            if n:
                self.log(f"{n} folha(s) interrompida(s) voltaram para a fila")
        # Achado N16 da auditoria de 28/12, noite: o kit troca a versão e migra o banco, e o worker só era reiniciado
        # no fim do GitHub Actions (ou nunca, se o Actions falhasse depois). Agora ele vê a troca da pasta e sai.
        pasta = opts.get("vigiar") or ""
        inicio = self._versao(pasta) if pasta else None
        ultima_faxina = 0.0
        while True:
            if not opts.get("uma_vez") and time.time() - ultima_faxina > 24 * 3600:
                ultima_faxina = time.time()
                self.faxina_diaria()
            if inicio and self._versao(pasta) not in (None, inicio):
                self.log("versão nova no ar: o worker sai para abrir de novo com o código novo")
                return
            fechar_conexoes_velhas()
            trabalhou = False
            try:
                # O aluno está esperando na tela: explicação (curta), treino e folha do método, nessa ordem. Depois a
                # teoria que a equipe pediu no admin.
                # Depois, a busca do edital de concurso fora da base (ninguém espera na tela por ela) e,
                # por último, o teste de custo da IA do admin (só quando os alunos não têm nada na fila).
                # Folha que um aluno espera na tela agora vem antes do treino livre (achado Q17 da auditoria de 30/12).
                trabalhou = (self.explicacao() or self.folhas(so_urgentes=True) or self.treino() or self.folhas()
                             or self.teoria() or self.editais() or self.teste_custo())
            except Exception:
                # Vai para o journal e manda o alerta por e-mail para a equipe (core/alertas.py). Espera um pouco antes
                # da volta seguinte: um erro que se repete não pode virar um laço sem pausa (achado Q3, 30/12).
                logging.getLogger("core.worker").exception("Erro no worker")
                trabalhou = True
                if not opts["uma_vez"]:
                    time.sleep(10)
            if not trabalhou:
                if opts["uma_vez"]:
                    return
                time.sleep(3)
