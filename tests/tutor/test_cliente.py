import httpx
import ollama
import pytest

from xadrez3d.tutor.cliente import ClienteOllama


class OllamaFalso:
    """Imita `ollama.Client`: cada chamada devolve ou levanta o próximo item da fila."""

    criados: list[dict] = []

    def __init__(self, fila, instalados=None):
        self.fila = fila
        self.chamadas = []
        self.instalados = instalados

    def generate(self, **kwargs):
        self.chamadas.append(kwargs)
        item = self.fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return {"response": ""}

    def list(self):
        if isinstance(self.instalados, BaseException):
            raise self.instalados
        return {"models": [{"model": m} for m in self.instalados or []]}

    def embed(self, **kwargs):
        self.chamadas.append(kwargs)
        item = self.fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return {"embeddings": item}

    def chat(self, **kwargs):
        self.chamadas.append(kwargs)
        item = self.fila.pop(0)
        if isinstance(item, BaseException):
            raise item
        return {"message": {"content": item}}


def criar(*fila, modelos="modelo-x", instalados=None):
    falso = OllamaFalso(list(fila), instalados)
    criados = []

    def fabrica(host, timeout):
        criados.append(timeout)
        return falso

    return ClienteOllama(modelos, timeout_s=30, fabrica=fabrica), falso, criados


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


def test_pede_sem_modo_de_pensar():
    cliente, falso, _ = criar("oi")
    gerar(cliente)
    assert falso.chamadas[0]["think"] is False


def test_modelo_que_recusa_o_parametro_think_tenta_de_novo_sem_ele():
    erro = ollama.ResponseError('"modelo-x" does not support thinking', 400)
    cliente, falso, _ = criar(erro, "sem pensar", "de novo")
    assert gerar(cliente) == "sem pensar"
    assert "think" in falso.chamadas[0] and "think" not in falso.chamadas[1]
    assert gerar(cliente) == "de novo"
    assert "think" not in falso.chamadas[2]  # lembra
    assert not cliente.fora_do_ar


@pytest.mark.parametrize(
    "erro",
    [
        ollama.ResponseError("model 'a' not found", 404),
        ollama.ResponseError("llama-server out of memory", 500),
    ],
)
def test_modelo_que_nao_roda_passa_para_a_reserva(erro):
    cliente, falso, _ = criar(erro, "da reserva", "de novo", modelos=["a", "b"])
    assert cliente.modelo == "a"
    assert gerar(cliente) == "da reserva"  # na mesma chamada
    assert [c["model"] for c in falso.chamadas] == ["a", "b"]
    assert cliente.modelo == "b" and len(cliente.pulados) == 1
    assert not cliente.fora_do_ar
    gerar(cliente)
    assert falso.chamadas[-1]["model"] == "b"  # não volta para o que falhou


def test_sem_reservas_que_rodem_desliga():
    nao_ha = ollama.ResponseError("not found", 404)
    cliente, falso, _ = criar(nao_ha, nao_ha, modelos=["a", "b"])
    assert gerar(cliente) is None
    assert cliente.fora_do_ar and len(cliente.pulados) == 2
    assert cliente.modelo == "b"


def test_ollama_fora_do_ar_nao_tenta_as_reservas():
    cliente, falso, _ = criar(ConnectionError("recusou"), modelos=["a", "b"])
    assert gerar(cliente) is None
    assert cliente.fora_do_ar and len(falso.chamadas) == 1


def test_precisa_de_pelo_menos_um_modelo():
    with pytest.raises(ValueError):
        ClienteOllama([])


def test_modelos_instalados():
    cliente, _, _ = criar(instalados=["qwen3:4b", "gemma4:12b"])
    assert cliente.modelos_instalados() == ["gemma4:12b", "qwen3:4b"]
    cliente, _, _ = criar(instalados=ConnectionError("fora"))
    assert cliente.modelos_instalados() is None
    assert "fora" in cliente.ultimo_erro


def test_aquecer_carrega_o_modelo_sem_gerar_texto():
    cliente, falso, criados = criar("ok")
    assert cliente.aquecer()
    [chamada] = falso.chamadas
    assert chamada["model"] == "modelo-x" and chamada["prompt"] == ""
    assert chamada["keep_alive"] and criados[-1] > 30  # timeout longo para carregar


def test_aquecer_ja_passa_para_a_reserva():
    sem_memoria = ollama.ResponseError("out of memory", 500)
    cliente, falso, _ = criar(sem_memoria, "ok", modelos=["grande", "pequeno"])
    assert cliente.aquecer()
    assert cliente.modelo == "pequeno"


def test_aquecer_com_ollama_fora_do_ar():
    cliente, _, _ = criar(ConnectionError("fora"))
    assert not cliente.aquecer()
    assert cliente.fora_do_ar


def test_duas_threads_falhando_no_mesmo_modelo_pulam_so_uma_vez():
    cliente, _, _ = criar(modelos=["a", "b", "c"])
    cliente._pular("a", "não roda")
    cliente._pular("a", "não roda")  # a outra thread também viu "a" falhar
    assert cliente.modelo == "b" and len(cliente.pulados) == 1


def test_descarregar_pede_keep_alive_zero_e_nunca_quebra():
    cliente, falso, _ = criar("ok", ConnectionError("fora"))
    cliente.descarregar()
    assert falso.chamadas[0]["keep_alive"] == 0
    cliente.descarregar()  # o erro fica só registrado
    assert "fora" in cliente.ultimo_erro


def test_vetores_com_prefixo_do_embeddinggemma_e_reserva():
    cliente, falso, _ = criar(
        ollama.ResponseError("model 'bge-m3' not found", 404),
        [[0.1, 0.2], [0.3, 0.4]],
        [[1.0, 0.0]],
        modelos=["bge-m3", "embeddinggemma:latest"],
    )
    modelo, vetores = cliente.vetores(["um", "dois"], consulta=False)
    assert modelo == "embeddinggemma:latest" and vetores == [[0.1, 0.2], [0.3, 0.4]]
    assert falso.chamadas[0]["input"] == ["um", "dois"]  # o bge-m3 não usa prefixo
    assert falso.chamadas[1]["input"][0] == "title: none | text: um"
    cliente.vetores(["busca"], consulta=True)
    assert falso.chamadas[2]["input"] == ["task: search result | query: busca"]


def test_vetores_sem_ollama_ou_sem_texto():
    cliente, _, _ = criar(ConnectionError("recusada"), modelos="bge-m3")
    assert cliente.vetores([], consulta=True) == ("", [])
    assert cliente.vetores(["x"], consulta=True) == ("", [])
    assert cliente.fora_do_ar
