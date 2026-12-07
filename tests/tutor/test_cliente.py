import httpx
import ollama
import pytest

from xadrez3d.tutor.cliente import ClienteOllama


class OllamaFalso:
    """Imita `ollama.Client`: cada chamada devolve ou levanta o próximo item da fila."""

    criados: list[dict] = []

    def __init__(self, fila):
        self.fila = fila
        self.chamadas = []

    def chat(self, **kwargs):
        self.chamadas.append(kwargs)
        item = self.fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return {"message": {"content": item}}


def criar(*fila):
    falso = OllamaFalso(list(fila))
    criados = []

    def fabrica(host, timeout):
        criados.append(timeout)
        return falso

    return ClienteOllama("modelo-x", timeout_s=30, fabrica=fabrica), falso, criados


def gerar(cliente, **extra):
    return cliente.gerar("prompt", sistema="sistema", temperatura=0.3, **extra)


def test_devolve_o_texto_e_manda_modelo_e_opcoes():
    cliente, falso, _ = criar("  Olá!  ")
    assert gerar(cliente, max_tokens=50) == "Olá!"
    [chamada] = falso.chamadas
    assert chamada["model"] == "modelo-x"
    assert chamada["messages"][0] == {"role": "system", "content": "sistema"}
    assert chamada["options"] == {"temperature": 0.3, "num_predict": 50}


def test_resposta_vazia_vira_none():
    cliente, _, _ = criar("   ")
    assert gerar(cliente) is None


@pytest.mark.parametrize(
    "erro",
    [
        ConnectionError("Failed to connect to Ollama"),
        ollama.ResponseError("model 'x' not found", 404),
        ollama.ResponseError("llama-server out of memory", 500),
    ],
)
def test_falha_de_conexao_ou_de_modelo_desliga_o_cliente(erro):
    cliente, falso, _ = criar(erro, "não deveria chegar aqui")
    assert gerar(cliente) is None
    assert cliente.fora_do_ar and cliente.ultimo_erro
    assert gerar(cliente) is None
    assert len(falso.chamadas) == 1  # não tenta de novo


def test_timeout_nao_desliga():
    cliente, falso, _ = criar(httpx.ReadTimeout("demorou"), "agora foi")
    assert gerar(cliente) is None
    assert not cliente.fora_do_ar
    assert gerar(cliente) == "agora foi"


def test_erro_inesperado_nao_quebra_o_jogo():
    cliente, _, _ = criar(RuntimeError("bug"))
    assert gerar(cliente) is None
    assert "RuntimeError" in cliente.ultimo_erro


def test_um_cliente_por_timeout():
    cliente, _, criados = criar("a", "b", "c")
    gerar(cliente)
    gerar(cliente, timeout_s=5)
    gerar(cliente, timeout_s=5)
    assert criados == [30, 5]
