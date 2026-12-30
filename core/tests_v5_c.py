"""Quinta auditoria (30/12/2026), grupo C: V8, V9, V10, V13 e V14."""

import json
import re
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.contrib.auth.models import Permission, User
from django.contrib.sessions.models import Session
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone

SENHA = "Senha-boa-123!x"


def _perm(u, *codenames):
    for c in codenames:
        app, cod = c.split(".")
        u.user_permissions.add(Permission.objects.get(content_type__app_label=app, codename=cod))
    return User.objects.get(pk=u.pk)  # limpa o cache de permissões


def _entrou(c):
    return "_auth_user_id" in c.session


@override_settings(EXIGIR_ACEITE=False)
class V10EntrarPeloEmail(TestCase):
    def setUp(self):
        self.ana = User.objects.create_user("ana@exemplo.com", "ana@exemplo.com", SENHA, first_name="Ana")

    def _entrar(self, usuario, senha=SENHA, url="/entrar/"):
        c = Client()
        r = c.post(url, dict(username=usuario, password=senha))
        return r.status_code == 302 and _entrou(c)

    def _trocar_email(self, novo):
        c = Client()
        c.force_login(self.ana)
        r = c.post("/perfil/", dict(nome="Ana", email=novo, whatsapp="", cidade="", senha=SENHA),
                   content_type="application/json")
        self.assertEqual(r.status_code, 200)
        corpo = next(m.body for m in mail.outbox if m.to == [novo])
        link = re.search(r"/perfil/email/[^/\s]+/", corpo).group(0)
        self.assertEqual(Client().get(link).status_code, 200)
        self.ana.refresh_from_db()

    def test_entra_com_o_email_novo_depois_de_confirmar(self):
        self._trocar_email("ana.nova@exemplo.com")
        self.assertEqual(self.ana.email, "ana.nova@exemplo.com")
        self.assertTrue(self._entrar("ana.nova@exemplo.com"))
        self.assertTrue(self._entrar("Ana.Nova@Exemplo.com"))
        # O Perfil mostra como acesso o e-mail que vale, não o antigo.
        c = Client()
        c.force_login(self.ana)
        self.assertEqual(c.get("/perfil/").json()["usuario"], "ana.nova@exemplo.com")

    def test_email_de_nova_senha_mostra_o_email_da_conta(self):
        self._trocar_email("ana.nova@exemplo.com")
        mail.outbox.clear()
        Client().post("/esqueci-senha/", dict(email="ana.nova@exemplo.com"))
        corpo = mail.outbox[-1]
        self.assertIn("Para entrar, use o e-mail: ana.nova@exemplo.com", corpo.body)
        self.assertNotIn("ana@exemplo.com", corpo.body)
        self.assertIn("ana.nova@exemplo.com</b>", corpo.alternatives[0][0])

    def test_email_com_maiuscula_entra(self):
        self.assertTrue(self._entrar("Ana@Exemplo.COM"))
        self.assertTrue(self._entrar("  ana@exemplo.com "))

    def test_grafia_com_senha_certa_nao_gasta_o_limite(self):
        for _ in range(11):
            self.assertTrue(self._entrar("Ana@exemplo.com"))
        self.assertTrue(self._entrar("ana@exemplo.com"))

    def test_limite_continua_por_conta_em_qualquer_grafia(self):
        from core.limites import chave_da_conta

        self._trocar_email("ana.nova@exemplo.com")
        chave = f"u{self.ana.pk}"
        for t in ("ana.nova@exemplo.com", "ANA.NOVA@exemplo.com", "ana@exemplo.com", "ANA@EXEMPLO.COM"):
            self.assertEqual(chave_da_conta(t), chave)
        self.assertEqual(chave_da_conta(self.ana), chave)
        for i in range(10):
            self.assertFalse(self._entrar(["ANA.NOVA@exemplo.com", "ana@exemplo.com"][i % 2], senha="errada"))
        r = Client().post("/entrar/", dict(username="ana.nova@exemplo.com", password=SENHA))
        self.assertContains(r, "Muitas tentativas de entrar")

    def test_equipe_sem_email_entra_pelo_usuario(self):
        User.objects.create_user("Chefe", "", SENHA, is_staff=True)
        self.assertTrue(self._entrar("Chefe"))
        self.assertTrue(self._entrar("chefe"))
        self.assertTrue(self._entrar("chefe", url="/painel/login/?next=/painel/"))

    def test_painel_aceita_o_email(self):
        User.objects.create_superuser("cesar", "cesar@vortte.com.br", SENHA)
        self.assertTrue(self._entrar("Cesar@Vortte.com.br", url="/painel/login/?next=/painel/"))

    def test_senha_errada_e_conta_inativa_nao_entram(self):
        self.assertFalse(self._entrar("ana@exemplo.com", senha="outra"))
        self.assertFalse(self._entrar("ninguem@exemplo.com"))
        User.objects.filter(pk=self.ana.pk).update(is_active=False)
        self.assertFalse(self._entrar("ana@exemplo.com"))

    def test_email_repetido_em_duas_contas_nao_vale_sozinho(self):
        # O painel deixa duas contas com o mesmo e-mail: pelo e-mail não dá para saber qual é; pelo usuário, dá.
        User.objects.create_user("outra", "ANA@exemplo.com", "Outra-senha-987!")
        self.assertFalse(self._entrar("Ana@exemplo.com", senha="Outra-senha-987!"))
        self.assertTrue(self._entrar("outra", senha="Outra-senha-987!"))
        self.assertTrue(self._entrar("ana@exemplo.com"))  # o usuário exato da Ana continua

    def test_email_novo_igual_ao_usuario_antigo_de_outra_conta(self):
        # Bia confirma como e-mail o endereço que ainda é o usuário da Ana: cada uma entra com a própria senha.
        self._trocar_email("ana.nova@exemplo.com")
        bia = User.objects.create_user("bia@exemplo.com", "ana@exemplo.com", "Senha-da-bia-555!")
        self.assertTrue(self._entrar("ana@exemplo.com", senha="Senha-da-bia-555!"))
        self.assertTrue(self._entrar("ana@exemplo.com"))
        c = Client()
        c.post("/entrar/", dict(username="ana@exemplo.com", password="Senha-da-bia-555!"))
        self.assertEqual(c.session["_auth_user_id"], str(bia.pk))

    def test_conferir_senha_no_perfil_continua(self):
        self._trocar_email("ana.nova@exemplo.com")
        c = Client()
        c.force_login(self.ana)
        r = c.post("/perfil/senha/", json.dumps(dict(atual=SENHA, nova="Nova-senha-forte-321", confirmar="Nova-senha-forte-321")),
                   content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(self._entrar("ana.nova@exemplo.com", senha="Nova-senha-forte-321"))


@override_settings(EXIGIR_ACEITE=False)
class V9EquipeNaoMexeNaEquipe(TestCase):
    def setUp(self):
        self.atendente = _perm(
            User.objects.create_user("atendente", "at@exemplo.com", SENHA, is_staff=True),
            "auth.change_user", "auth.view_user", "auth.delete_user", "core.view_questao",
        )
        self.colega = _perm(User.objects.create_user("colega", "colega@exemplo.com", SENHA, is_staff=True),
                            "core.view_questao")
        self.aluno = User.objects.create_user("aluno@exemplo.com", "aluno@exemplo.com", SENHA)
        self.c = Client()
        self.c.force_login(self.atendente)

    def test_nao_troca_a_senha_da_colega(self):
        url = f"/painel/auth/user/{self.colega.pk}/password/"
        self.assertEqual(self.c.get(url).status_code, 403)
        r = self.c.post(url, {"password1": "Outra-senha-987!", "password2": "Outra-senha-987!", "usable_password": "true"})
        self.assertEqual(r.status_code, 403)
        self.colega.refresh_from_db()
        self.assertTrue(self.colega.check_password(SENHA))

    def test_ficha_da_colega_so_leitura(self):
        url = f"/painel/auth/user/{self.colega.pk}/change/"
        r = self.c.get(url)
        self.assertEqual(r.status_code, 200)  # vê (tem auth.view_user), sem campo para mudar
        self.assertNotContains(r, 'name="email"')
        self.c.post(url, dict(username="colega", email="meu@exemplo.com"))
        self.colega.refresh_from_db()
        self.assertEqual(self.colega.email, "colega@exemplo.com")

    def test_nao_apaga_a_colega(self):
        self.assertEqual(self.c.get(f"/painel/auth/user/{self.colega.pk}/delete/").status_code, 403)
        self.c.post("/painel/auth/user/", {"action": "delete_selected", "_selected_action": [self.colega.pk, self.aluno.pk],
                                           "post": "yes"})
        self.assertTrue(User.objects.filter(pk=self.colega.pk).exists())

    def test_delete_queryset_poupa_a_equipe(self):
        from django.contrib import admin
        from django.test import RequestFactory

        req = RequestFactory().post("/")
        req.user = self.atendente
        admin.site._registry[User].delete_queryset(req, User.objects.filter(pk__in=[self.colega.pk, self.aluno.pk]))
        self.assertTrue(User.objects.filter(pk=self.colega.pk).exists())
        self.assertFalse(User.objects.filter(pk=self.aluno.pk).exists())

    def test_aluno_e_a_propria_conta_continuam(self):
        url = f"/painel/auth/user/{self.aluno.pk}/password/"
        r = self.c.post(url, {"password1": "Outra-senha-987!", "password2": "Outra-senha-987!", "usable_password": "true"})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(self.c.get(f"/painel/auth/user/{self.atendente.pk}/change/").status_code, 200)
        self.assertContains(self.c.get(f"/painel/auth/user/{self.atendente.pk}/change/"), 'name="email"')

    def test_admin_do_app_nao_ativa_desativa_nem_manda_acesso_para_a_equipe(self):
        for acao in ("desativar", "ativar", "acesso"):
            r = self.c.post(f"/gestao/alunos/{self.colega.pk}/", dict(acao=acao), content_type="application/json")
            self.assertEqual(r.status_code, 403, acao)
        self.colega.refresh_from_db()
        self.assertTrue(self.colega.is_active)
        self.assertEqual(len(mail.outbox), 0)
        r = self.c.post(f"/gestao/alunos/{self.aluno.pk}/", dict(acao="desativar"), content_type="application/json")
        self.assertEqual(r.status_code, 200)

    def test_superusuario_continua_podendo(self):
        chefe = User.objects.create_superuser("chefe", "chefe@exemplo.com", SENHA)
        c = Client()
        c.force_login(chefe)
        r = c.post(f"/gestao/alunos/{self.colega.pk}/", dict(acao="desativar"), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get(f"/painel/auth/user/{self.colega.pk}/password/").status_code, 200)


@override_settings(EXIGIR_ACEITE=False)
class V14TituloDoLote(TestCase):
    def setUp(self):
        from core.models import Lote, Pedido
        from core.perfil import simulado

        aluno = User.objects.create_user("bia@exemplo.com", "bia@exemplo.com", SENHA)
        p = Pedido.objects.create(aluno=aluno, perfil=dict(prova="Banco do Brasil", cargo="Escriturário", tema="Juros"))
        self.lote = Lote.objects.create(pedido=p, modelo="Vortte IA • BB 01", material=simulado())

    def _ver(self, *perms):
        u = _perm(User.objects.create_user(f"eq{len(perms)}", "", SENHA, is_staff=True), "core.view_questao", *perms)
        c = Client()
        c.force_login(u)
        item = c.get("/gestao/lotes/?situacao=todos").json()["itens"][0]
        detalhe = c.get(f"/gestao/lotes/{item['id']}/").json()["lote"]
        return item, detalhe

    def test_revisor_nao_ve_email_nem_concurso(self):
        item, detalhe = self._ver()
        for d in (item, detalhe):
            self.assertNotIn("bia@exemplo.com", d["titulo"])
            self.assertNotIn("Banco do Brasil", d["titulo"])
            self.assertEqual(d["titulo"], "Pedido do aluno · Vortte IA • BB 01")

    def test_quem_ve_alunos_ve_o_titulo_inteiro(self):
        item, detalhe = self._ver("auth.view_user")
        self.assertIn("bia@exemplo.com", item["titulo"])
        self.assertIn("Banco do Brasil", detalhe["titulo"])


@override_settings(EXIGIR_ACEITE=False)
class V13SessaoDaEquipe(TestCase):
    def test_superusuario_no_painel_fica_12_horas(self):
        User.objects.create_superuser("chefe", "chefe@exemplo.com", SENHA)
        c = Client()
        r = c.post("/painel/login/?next=/painel/", dict(username="chefe", password=SENHA))
        self.assertEqual(r.status_code, 302)
        self.assertLessEqual(c.session.get_expiry_age(), 12 * 3600)
        self.assertLessEqual(c.cookies[settings.SESSION_COOKIE_NAME]["max-age"], 12 * 3600)
        self.assertGreater(c.session.get_expiry_age(), 11 * 3600)

    def test_equipe_pelo_app_nao_renova(self):
        from core.seguranca import EQUIPE_ATE

        u = User.objects.create_user("eq", "eq@exemplo.com", SENHA, is_staff=True)
        c = Client()
        c.post("/entrar/", dict(username="eq@exemplo.com", password=SENHA))
        ate = c.session[EQUIPE_ATE]
        expira = Session.objects.get(session_key=c.session.session_key).expire_date
        self.assertLessEqual(expira, timezone.now() + timedelta(hours=12))
        depois = timezone.now() + timedelta(hours=5)
        with mock.patch("django.utils.timezone.now", return_value=depois):
            self.assertEqual(c.get("/perfil/").status_code, 200)
        self.assertEqual(c.session[EQUIPE_ATE], ate)
        self.assertEqual(Session.objects.get(session_key=c.session.session_key).expire_date, expira)
        # Passadas 12 h, sai.
        with mock.patch("django.utils.timezone.now", return_value=timezone.now() + timedelta(hours=13)):
            self.assertEqual(c.get("/perfil/").status_code, 302)
        self.assertFalse(_entrou(c))
        self.assertTrue(u.is_staff)

    def test_prazo_vencido_na_sessao_sai(self):
        from core.seguranca import EQUIPE_ATE

        u = User.objects.create_user("eq", "eq@exemplo.com", SENHA, is_staff=True)
        c = Client()
        c.force_login(u)
        c.get("/perfil/")
        s = c.session
        s[EQUIPE_ATE] = (timezone.now() - timedelta(minutes=1)).isoformat()
        s.save()
        self.assertEqual(c.get("/perfil/").status_code, 302)
        self.assertFalse(_entrou(c))

    def test_sessao_antiga_da_equipe_ganha_o_prazo(self):
        from core.seguranca import EQUIPE_ATE

        u = User.objects.create_user("eq", "eq@exemplo.com", SENHA, is_staff=True)
        c = Client()
        c.force_login(u)  # como uma sessão aberta antes da regra: sem prazo marcado
        self.assertNotIn(EQUIPE_ATE, c.session)
        c.get("/perfil/")
        self.assertIn(EQUIPE_ATE, c.session)
        self.assertLessEqual(c.session.get_expiry_age(), 12 * 3600)

    def test_aluno_continua_90_dias_que_renovam(self):
        from core.seguranca import EQUIPE_ATE

        User.objects.create_user("ana@exemplo.com", "ana@exemplo.com", SENHA)
        c = Client()
        c.post("/entrar/", dict(username="ana@exemplo.com", password=SENHA))
        self.assertNotIn(EQUIPE_ATE, c.session)
        self.assertEqual(c.session.get_expiry_age(), 90 * 24 * 3600)
        amanha = timezone.now() + timedelta(days=1)
        with mock.patch("django.utils.timezone.now", return_value=amanha):
            c.get("/perfil/")
        expira = Session.objects.get(session_key=c.session.session_key).expire_date
        self.assertGreater(expira, amanha + timedelta(days=89))


@override_settings(EXIGIR_ACEITE=False)
class V8VoltarDoAlunoTeste(TestCase):
    def setUp(self):
        from core.models import Lote

        material = json.loads((settings.BASE_DIR / "example.json").read_text(encoding="utf-8"))
        Lote.objects.create(trilha="plano", etapa=1, modelo="Exemplo", material=material, aprovado=True)
        self.adm = User.objects.create_superuser("adm", "adm@vortte.com.br", "senha-antiga-123")
        self.emprestado = Client()
        self.emprestado.post("/entrar/", dict(username="adm@vortte.com.br", password="senha-antiga-123"))
        with mock.patch("core.ia.gerar_material"):
            r = self.emprestado.post("/gestao/aluno-teste/", dict(acao="entrar"), content_type="application/json")
        self.assertEqual(r.status_code, 200)

    def _voltar(self):
        r = self.emprestado.post("/aluno-teste/voltar/", content_type="application/json")
        return r.json()["url"] if r.status_code == 200 else r.status_code

    def test_volta_normal(self):
        from core.aluno_teste import SESSAO_DESDE, SESSAO_HASH
        from core.seguranca import EQUIPE_ATE

        s = self.emprestado.session
        self.assertTrue(s[SESSAO_HASH] and s[SESSAO_DESDE])
        self.assertLessEqual(s.get_expiry_age(), 12 * 3600)  # a sessão do aluno de teste também acaba em 12 h
        ate = s[EQUIPE_ATE]
        self.assertEqual(self._voltar(), "/#admin")
        self.assertEqual(self.emprestado.session["_auth_user_id"], str(self.adm.pk))
        self.assertEqual(self.emprestado.session[EQUIPE_ATE], ate)  # sem ganhar mais 12 h
        self.assertEqual(self.emprestado.get("/gestao/resumo/").status_code, 200)

    def test_senha_trocada_em_qualquer_lugar_nao_volta(self):
        self.adm.set_password("Outra-senha-forte-987")  # como no /painel/, sem passar pelo Perfil
        self.adm.save()
        self.assertEqual(self._voltar(), "/entrar/?next=/%23admin")
        self.assertFalse(_entrou(self.emprestado))

    def test_entrada_com_mais_de_12_horas_nao_volta(self):
        from core.aluno_teste import SESSAO_DESDE

        s = self.emprestado.session
        s[SESSAO_DESDE] = (timezone.now() - timedelta(hours=12, minutes=1)).isoformat()
        s.save()
        self.assertEqual(self._voltar(), "/entrar/?next=/%23admin")
        self.assertFalse(_entrou(self.emprestado))

    def test_sessao_sem_hash_nao_volta(self):
        from core.aluno_teste import SESSAO_HASH

        s = self.emprestado.session
        del s[SESSAO_HASH]
        s.save()
        self.assertEqual(self._voltar(), "/entrar/?next=/%23admin")

    def test_troca_de_senha_no_perfil_apaga_a_sessao_que_voltaria(self):
        meu = Client()
        meu.force_login(self.adm)
        r = meu.post("/perfil/senha/", json.dumps(dict(atual="senha-antiga-123", nova="Outra-senha-forte-987",
                                                        confirmar="Outra-senha-forte-987")), content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertFalse(Session.objects.filter(session_key=self.emprestado.session.session_key).exists())
        self.assertNotEqual(self._voltar(), "/#admin")
        self.assertEqual(meu.get("/perfil/").status_code, 200)  # quem trocou continua dentro

    def test_sair_dos_outros_apaga_a_sessao_que_voltaria(self):
        meu = Client()
        meu.force_login(self.adm)
        r = meu.post("/perfil/sair-dos-outros/")
        self.assertEqual(r.json()["saiu"], 1)
        self.assertNotEqual(self._voltar(), "/#admin")
        self.assertFalse(_entrou(self.emprestado))

    def test_redefinir_a_senha_pelo_link_apaga_a_sessao_que_voltaria(self):
        Client().post("/esqueci-senha/", dict(email="adm@vortte.com.br"))
        link = re.search(r"/redefinir/[^/\s]+/[^/\s]+/", mail.outbox[-1].body).group(0)
        c = Client()
        r = c.get(link)  # o Django troca o token da URL pela sessão e redireciona
        r = c.post(r["Location"], dict(new_password1="Outra-senha-forte-987", new_password2="Outra-senha-forte-987"))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "/redefinir/pronto/")
        self.assertFalse(Session.objects.filter(session_key=self.emprestado.session.session_key).exists())
        self.assertNotEqual(self._voltar(), "/#admin")
