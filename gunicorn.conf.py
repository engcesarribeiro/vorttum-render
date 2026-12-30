"""Configuração do Gunicorn, lida sozinha: o serviço do kit roda o gunicorn na pasta do código
(WorkingDirectory = current/) sem `-c`, e o Gunicorn carrega ./gunicorn.conf.py. O que vem na linha
de comando do kit (--workers 2 e --bind) vale mais que este arquivo.

Achado B7 da auditoria (27/12): a conversa com a IA espera a resposta dentro da requisição (até
IA_CONVERSA_TIMEOUT, 25 s). Com o worker padrão (sync), cada pergunta prendia um dos 2 processos e
poucas perguntas ao mesmo tempo deixavam o site lento para todos. Com threads, cada processo atende
várias requisições ao mesmo tempo e a espera pela IA não trava as outras. Cada aluno faz uma pergunta
por vez (core/conversa.py), e o PostgreSQL tem conexões de sobra para 2 x 8 linhas.
"""

worker_class = "gthread"
threads = 8
