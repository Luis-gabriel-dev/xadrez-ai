import threading

import pytest

from xadrez3d.aplicacao.tarefas import Tarefas


@pytest.fixture
def tarefas():
    t = Tarefas()
    yield t
    t.fechar()


def test_resultado_volta_na_thread_que_processa(tarefas):
    principal = threading.get_ident()
    threads, resultados = [], []

    def trabalho():
        threads.append(threading.get_ident())
        return 42

    def pronto(valor):
        threads.append(threading.get_ident())
        resultados.append(valor)

    tarefas.enviar(trabalho, pronto)
    assert tarefas.ocupado
    tarefas.esperar()
    assert resultados == [42]
    assert threads[0] != principal  # o trabalho rodou fora
    assert threads[1] == principal  # o retorno rodou aqui
    assert not tarefas.ocupado


def test_nada_volta_sem_processar(tarefas):
    evento = threading.Event()
    resultados = []
    tarefas.enviar(evento.set, resultados.append)
    evento.wait(5)
    assert resultados == []  # a tela só muda quando ela mesma processa a fila
    tarefas.esperar()
    assert resultados == [None]


def test_uma_tarefa_por_vez_e_em_ordem(tarefas):
    ordem, rodando, maximo = [], [0], [0]
    trava = threading.Lock()

    def trabalho(i):
        with trava:
            rodando[0] += 1
            maximo[0] = max(maximo[0], rodando[0])
        ordem.append(i)
        with trava:
            rodando[0] -= 1
        return i

    for i in range(10):
        tarefas.enviar(lambda i=i: trabalho(i), lambda _: None)
    tarefas.esperar()
    assert ordem == list(range(10))
    assert maximo[0] == 1


def test_falha_vai_para_ao_falhar(tarefas):
    erros = []

    def quebra():
        raise ValueError("ruim")

    tarefas.enviar(quebra, lambda _: None, erros.append)
    tarefas.esperar()
    assert isinstance(erros[0], ValueError)
    tarefas.enviar(quebra, lambda _: None)  # sem ao_falhar: só registra no log
    tarefas.esperar()


def test_nao_segura_a_saida_do_programa():
    # Thread "daemon": fechar a janela não espera o LLM terminar de responder.
    t = Tarefas()
    assert t._thread.daemon
    t.fechar()


def test_fechar_descarta_o_que_nao_comecou():
    t = Tarefas()
    liberar, rodou = threading.Event(), []
    t.enviar(lambda: liberar.wait(5), lambda _: None)
    t.enviar(lambda: rodou.append(1), lambda _: None)
    t.fechar()
    liberar.set()
    t._thread.join(5)
    assert rodou == []
    t.enviar(lambda: rodou.append(2), lambda _: None)  # depois de fechar, nada entra
    assert rodou == [] and not t._thread.is_alive()
