from django.db import close_old_connections, connection


def fechar_conexoes_velhas():
    """Fecha conexões velhas ou quebradas com o banco, como o Django faz no fim de cada requisição.

    Dentro de uma transação não fecha nada: no PostgreSQL, fechar ali derruba a transação
    inteira (é o que acontece nos testes, que rodam cada um dentro de uma transação).
    """
    if connection.in_atomic_block:
        return
    close_old_connections()
