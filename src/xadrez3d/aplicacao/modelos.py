"""Escolha do modelo do tutor pela linha de comando: listar os instalados e comparar.

O modelo nunca fica preso no código: vem da configuração (`[ollama] modelo` e
`reservas`) ou de `--modelo` numa execução. A comparação usa a bancada de `tutor/`.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from xadrez3d.config import Config
from xadrez3d.tutor.bancada import avaliar_modelo, relatorio
from xadrez3d.tutor.cliente import ClienteOllama

TIMEOUT_BANCADA_S = 180
"""Na bancada, a primeira resposta inclui carregar o modelo, que pode demorar."""

CriarCliente = Callable[[Sequence[str], float], ClienteOllama]


def _criar(modelos: Sequence[str], timeout_s: float, host: str | None) -> ClienteOllama:
    return ClienteOllama(modelos, timeout_s=timeout_s, host=host)


def cliente_da_config(config: Config, modelo: str | None = None) -> ClienteOllama:
    """Cliente com o principal e as reservas da configuração; `modelo` vai na frente."""
    ol = config.ollama
    modelos = tuple(dict.fromkeys((modelo, *ol.modelos))) if modelo else ol.modelos
    return _criar(modelos, ol.timeout_s, ol.host)


def embeddings_da_config(config: Config) -> ClienteOllama | None:
    """Cliente dos vetores de texto (busca nas lições), ou None se a busca por significado
    está desligada (`[ollama] embeddings = ""`). Criar não conecta: só a primeira busca."""
    ol = config.ollama
    return _criar(ol.modelos_embeddings, ol.timeout_s, ol.host) if ol.modelos_embeddings else None


def linhas_modelos(config: Config, cliente: ClienteOllama | None = None) -> list[str]:
    """Os modelos instalados no Ollama, marcando o principal e as reservas."""
    cliente = cliente or cliente_da_config(config)
    instalados = cliente.modelos_instalados()
    if instalados is None:
        return [f"Não consegui listar os modelos: {cliente.ultimo_erro}."]
    ol = config.ollama
    papeis = {ol.modelo: "principal"} | {
        m: f"reserva {i}" for i, m in enumerate(ol.reservas, 1) if m != ol.modelo
    }
    embeddings = {
        m: "busca nas lições" if i == 0 else f"busca nas lições, reserva {i}"
        for i, m in enumerate(ol.modelos_embeddings)
    }
    linhas = ["Modelos instalados no Ollama:"]
    for nome in instalados:
        papel = (
            papeis.get(nome) or embeddings.get(nome) or embeddings.get(nome.removesuffix(":latest"))
        )
        linhas.append(f"  {nome}  <- {papel}" if papel else f"  {nome}")
    faltando = [m for m in ol.modelos if m not in instalados]
    for nome in faltando:
        linhas.append(f"  (falta instalar {nome}, {papeis[nome]}: ollama pull {nome})")
    for nome, papel in embeddings.items():
        if nome not in instalados and f"{nome}:latest" not in instalados:
            linhas.append(f"  (falta instalar {nome}, {papel}: ollama pull {nome})")
    linhas += [
        "",
        "Para usar outro modelo só agora: xadrez --modelo NOME",
        'Para trocar de vez: [ollama] modelo = "NOME" no config.local.toml',
        "Para comparar: xadrez --testar-modelos NOME1 NOME2 ...",
        "Modelos de embedding (bge, nomic-embed...) e de visão não servem para o tutor; os "
        "de embedding servem à busca nas lições ([ollama] embeddings).",
    ]
    return linhas


def linhas_bancada(
    config: Config,
    nomes: Sequence[str],
    *,
    criar_cliente: CriarCliente | None = None,
    avisar: Callable[[str], None] = print,
) -> list[str]:
    """Roda a bancada em cada modelo (sem reservas, para medir só ele) e monta o relatório.

    Sem nomes, compara o principal e as reservas da configuração."""
    ol = config.ollama
    criar = criar_cliente or (lambda ms, t: _criar(ms, t, ol.host))
    resultados = []
    for nome in dict.fromkeys(nomes or ol.modelos):
        avisar(f"Testando {nome}...")
        resultados.append(
            avaliar_modelo(
                nome,
                criar([nome], TIMEOUT_BANCADA_S),
                temperatura=ol.temperatura,
                temperatura_personalidade=config.tutor.temperatura_personalidade,
            )
        )
    return relatorio(resultados)
