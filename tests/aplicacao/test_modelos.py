from dataclasses import replace

from xadrez3d.aplicacao.modelos import (
    cliente_da_config,
    embeddings_da_config,
    linhas_bancada,
    linhas_modelos,
)
from xadrez3d.config import carregar_config

from ..tutor.cliente_falso import ClienteFalso


def config_com(modelo="principal", reservas=("reserva",)):
    config = carregar_config()
    return replace(config, ollama=replace(config.ollama, modelo=modelo, reservas=reservas))


def test_cliente_da_config_usa_principal_e_reservas():
    config = config_com()
    assert cliente_da_config(config).modelos == ("principal", "reserva")
    assert cliente_da_config(config, "outro").modelos == ("outro", "principal", "reserva")
    assert cliente_da_config(config, "reserva").modelos == ("reserva", "principal")


class ListaFalsa:
    def __init__(self, instalados):
        self.instalados = instalados
        self.ultimo_erro = "Ollama fora do ar"

    def modelos_instalados(self):
        return self.instalados


def test_lista_os_modelos_e_marca_principal_e_reservas():
    config = config_com(reservas=("reserva", "faltando"))
    linhas = linhas_modelos(config, ListaFalsa(["outro", "principal", "reserva"]))
    assert "  principal  <- principal" in linhas
    assert "  reserva  <- reserva 1" in linhas
    assert "  outro" in linhas
    assert any("falta instalar faltando" in linha for linha in linhas)


def test_lista_sem_ollama():
    linhas = linhas_modelos(config_com(), ListaFalsa(None))
    assert linhas == ["Não consegui listar os modelos: Ollama fora do ar."]


def test_bancada_testa_cada_modelo_sem_reservas():
    pedidos, avisos = [], []

    def criar(modelos, timeout_s):
        pedidos.append(tuple(modelos))
        return ClienteFalso(padrao="Foi um lance ruim.")

    linhas = linhas_bancada(config_com(), [], criar_cliente=criar, avisar=avisos.append)
    assert pedidos == [("principal",), ("reserva",)]  # sem nomes: os da configuração
    assert avisos == ["Testando principal...", "Testando reserva..."]
    assert linhas[0].startswith("Modelo")
    assert any(linha.startswith("principal") and "12/12" in linha for linha in linhas)

    pedidos.clear()
    linhas_bancada(config_com(), ["x", "x", "y"], criar_cliente=criar, avisar=avisos.append)
    assert pedidos == [("x",), ("y",)]


def test_embeddings_na_config_e_na_lista():
    config = config_com()
    config = replace(
        config,
        ollama=replace(config.ollama, embeddings="bge-m3", reservas_embeddings=("eg", "falta")),
    )
    assert embeddings_da_config(config).modelos == ("bge-m3", "eg", "falta")
    linhas = linhas_modelos(config, ListaFalsa(["bge-m3:latest", "eg", "principal", "reserva"]))
    assert "  bge-m3:latest  <- busca nas lições" in linhas
    assert "  eg  <- busca nas lições, reserva 1" in linhas
    assert any("falta instalar falta, busca nas lições, reserva 2" in linha for linha in linhas)
    sem = replace(config, ollama=replace(config.ollama, embeddings=""))
    assert embeddings_da_config(sem) is None
