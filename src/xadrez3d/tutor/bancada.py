"""Bancada de modelos: compara modelos do LLM com casos fixos, sempre os mesmos.

Serve para escolher o modelo do tutor sem achismo: baixou um modelo novo (do Ollama ou
do Hugging Face), roda a bancada e compara com o atual.

Os casos são lances de partidas reais, com os fatos já calculados pelo Stockfish. Cada
modelo passa pelo mesmo `Tutor` e pela mesma validação do jogo, então a bancada mede
exatamente o que o jogador vai ver:
- quantas respostas a validação aceitou (as recusadas viram texto padrão no jogo);
- quantas explicações citaram o melhor lance (o modelo pequeno às vezes esquece);
- o tempo de cada resposta (a primeira inclui carregar o modelo na memória).
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

import chess

from xadrez3d.memory.banco import ErroGuardado, ErroMemorizado, Licao
from xadrez3d.tutor.cliente import ClienteLLM
from xadrez3d.tutor.fatos import FatosLance, autor, fatos_do_lance
from xadrez3d.tutor.tutor import Tutor
from xadrez3d.tutor.validacao import lances_citados, normalizar_lance


@dataclass(frozen=True)
class Caso:
    """Um lance com os fatos do Stockfish. Lances em UCI; notas do ponto de vista de quem jogou."""

    fen: str
    lance: str
    melhor: str
    resposta: str
    nota_antes: int
    nota_depois: int
    perda_cp: int
    categoria: str
    tipo: str
    da_ia: bool = True

    def fatos(self) -> FatosLance:
        return fatos_do_lance(
            self.fen,
            chess.Move.from_uci(self.lance),
            autor=autor(chess.Board(self.fen).turn, self.da_ia),
            perda_cp=self.perda_cp,
            categoria=self.categoria,
            tipo=self.tipo,
            melhor=chess.Move.from_uci(self.melhor),
            resposta=chess.Move.from_uci(self.resposta),
            nota_antes=self.nota_antes,
            nota_depois=self.nota_depois,
        )

    def erro_guardado(self, id_: int) -> ErroGuardado:
        return ErroGuardado(
            id=id_,
            fen=self.fen,
            lance=chess.Move.from_uci(self.lance),
            melhor_lance=chess.Move.from_uci(self.melhor),
            resposta=chess.Move.from_uci(self.resposta),
            perda_cp=self.perda_cp,
            categoria=self.categoria,
            tipo=self.tipo,
            vezes_visto=1,
        )


# Tirados das partidas de teste das Fases 2 e 3; notas e respostas do Stockfish
# (profundidade 16). Um caso por tipo de erro, mais três posicionais (dois do jogador).
CASOS: tuple[Caso, ...] = (
    Caso(
        "r1b1kbnr/p1p1pppp/1pn5/3q4/8/2N3N1/PPPP1PPP/R1BQKB1R b KQkq - 1 5",
        "e8d8", "d5d7", "c3d5", 89, -937, 1026, "erro_grave", "peca_pendurada",
    ),
    Caso(
        "1r1b4/3R4/1k3p1p/2p1rP2/ppR1P3/4PK1P/1PP1N3/8 w - - 20 53",
        "d7d5", "b2b3", "e5d5", 117, -93, 210, "erro", "troca_ruim",
    ),
    Caso(
        "1r6/kp1b1p2/p7/1p1PN2p/1P2P3/P1BK4/1P3qPP/3RR3 b - - 1 36",
        "b8d8", "f2g2", "c3d4", -397, -819, 422, "erro_grave", "garfo_sofrido",
    ),
    Caso(
        "5b2/p2r1ppr/1p2p3/3pP1B1/Pk1P3p/3R3P/1PP2PP1/4R1K1 w - - 3 31",
        "e1a1", "g5d2", "b4a5", 99996, 291, 709, "erro_grave", "mate_nao_visto",
    ),
    Caso(
        "r1bqkbnr/ppp2ppp/2n1p3/3p4/P7/2N4P/1PPPPPP1/R1BQKBNR w KQkq - 0 4",
        "f2f4", "d2d4", "d8h4", -38, -99998, 962, "erro_grave", "mate_permitido",
    ),
    Caso(
        "8/1pp3pp/2n1b3/1Rn4k/5P2/8/2r1N3/5RK1 w - - 0 44",
        "f1b1", "f1f2", "h5h6", -546, -653, 107, "erro", "posicional",
    ),
    Caso(
        "r3kbnr/ppp1p1p1/2nqb2p/3p1p2/5P1P/1PB3PN/P1PPP3/RN1QKB1R b KQkq - 3 7",
        "e8d7", "d5d4", "d2d4", 299, 38, 261, "erro", "posicional", da_ia=False,
    ),
    Caso(
        "r3kbnr/ppp1p1p1/2nq3p/3p4/P4P1P/1PNPP2b/2P5/R2QK2R b KQ - 1 14",
        "c6e5", "h3c8", "c3b5", 1076, 845, 231, "erro", "posicional", da_ia=False,
    ),
)  # fmt: skip

LICAO_EXEMPLO = Licao(
    0,
    "peca_pendurada",
    "Eu costumo deixar peças sem defesa quando saio atacando cedo demais.",
    [],
    "",
)


@dataclass(frozen=True)
class Amostra:
    tarefa: str
    """"explicação 1", "lição", "saudação", "comentário 2"..."""
    texto: str | None
    """O texto aceito pela validação; None se foi recusado ou não veio."""
    segundos: float
    situacao: str
    """"aceita", "recusada: <motivo>" ou "sem resposta: <erro>"."""
    cita_melhor: bool | None = None
    """Só nas explicações: se o texto cita o melhor lance."""

    @property
    def aceita(self) -> bool:
        return self.texto is not None


@dataclass
class ResultadoModelo:
    modelo: str
    amostras: list[Amostra] = field(default_factory=list)
    erro: str | None = None
    """Preenchido quando o modelo nem chegou a rodar (não instalado, sem memória...)."""

    @property
    def aceitas(self) -> int:
        return sum(a.aceita for a in self.amostras)

    @property
    def citou_melhor(self) -> tuple[int, int]:
        explicacoes = [a for a in self.amostras if a.cita_melhor is not None]
        return sum(bool(a.cita_melhor) for a in explicacoes), len(explicacoes)

    @property
    def primeira_s(self) -> float:
        return self.amostras[0].segundos if self.amostras else 0.0

    @property
    def tempo_medio_s(self) -> float:
        """Média sem a primeira resposta, que inclui carregar o modelo."""
        resto = [a.segundos for a in self.amostras[1:]]
        return sum(resto) / len(resto) if resto else self.primeira_s

    def chave_ordem(self) -> tuple[int, int, float]:
        return (-self.aceitas, -self.citou_melhor[0], self.tempo_medio_s)


def _cita(texto: str, san: str | None) -> bool:
    return san is not None and normalizar_lance(san) in lances_citados(texto)


def avaliar_modelo(
    nome: str,
    cliente: ClienteLLM,
    *,
    temperatura: float = 0.3,
    temperatura_personalidade: float = 0.5,
    casos: Sequence[Caso] = CASOS,
    relogio: Callable[[], float] = time.perf_counter,
) -> ResultadoModelo:
    """Passa todos os casos por um modelo: explicações, uma lição, saudação e comentários.

    No fim, tira o modelo da memória (se o cliente sabe fazer isso), para o próximo
    modelo da comparação não falhar por falta de memória."""
    try:
        return _avaliar(nome, cliente, temperatura, temperatura_personalidade, casos, relogio)
    finally:
        descarregar = getattr(cliente, "descarregar", None)
        if descarregar is not None:
            descarregar()


def _avaliar(
    nome: str,
    cliente: ClienteLLM,
    temperatura: float,
    temperatura_personalidade: float,
    casos: Sequence[Caso],
    relogio: Callable[[], float],
) -> ResultadoModelo:
    tutor = Tutor(
        cliente,
        temperatura=temperatura,
        temperatura_personalidade=temperatura_personalidade,
        timeout_personalidade_s=None,  # na bancada, mede o tempo em vez de cortar
    )
    resultado = ResultadoModelo(nome)

    def medir(tarefa: str, gerar: Callable[[], str | None], melhor: str | None = None) -> bool:
        """Roda uma tarefa e guarda a amostra. False se o modelo não está rodando."""
        recusas_antes = tutor.recusadas
        inicio = relogio()
        texto = gerar()
        segundos = relogio() - inicio
        if texto is not None:
            situacao = "aceita"
        elif tutor.recusadas > recusas_antes:
            situacao = f"recusada: {tutor.recusas[-1][0]}"
        else:
            situacao = f"sem resposta: {getattr(cliente, 'ultimo_erro', None) or '?'}"
        cita = None if melhor is None else _cita(texto or "", melhor)
        resultado.amostras.append(Amostra(tarefa, texto, segundos, situacao, cita))
        if getattr(cliente, "fora_do_ar", False):
            resultado.erro = getattr(cliente, "ultimo_erro", None) or "o modelo não respondeu"
            return False
        return True

    for i, caso in enumerate(casos, 1):
        fatos = caso.fatos()

        def explicar(f: FatosLance = fatos) -> str | None:
            exp = tutor.explicar(f)
            return exp.texto if exp.do_llm else None

        if not medir(f"explicação {i}", explicar, fatos.melhor_san):
            return resultado

    posicionais = [c for c in casos if c.tipo == "posicional"]
    if posicionais:
        erros = [c.erro_guardado(i) for i, c in enumerate(posicionais, 1)]
        if not medir("lição", lambda: tutor.escrever_licao("posicional", erros)):
            return resultado

    if not medir("saudação", lambda: tutor.saudacao("nível 2 (iniciante)", LICAO_EXEMPLO)):
        return resultado

    for i, caso in enumerate([c for c in casos if c.da_ia][:2], 1):
        tabuleiro = chess.Board(caso.fen)
        erro = ErroMemorizado(
            lance=chess.Move.from_uci(caso.lance),
            melhor_lance=chess.Move.from_uci(caso.melhor),
            perda_cp=caso.perda_cp,
            categoria=caso.categoria,
            tipo=caso.tipo,
            vezes_visto=1,
            resposta=chess.Move.from_uci(caso.resposta),
        )
        agora = chess.Move.from_uci(caso.melhor)
        if not medir(
            f"comentário {i}",
            lambda t=tabuleiro, e=erro, a=agora: tutor.comentario_erro_evitado(t, a, e),
        ):
            return resultado
    return resultado


def _segundos(s: float) -> str:
    return f"{s:.1f} s".replace(".", ",")


def relatorio(resultados: Sequence[ResultadoModelo]) -> list[str]:
    """Tabela comparando os modelos (o melhor primeiro), exemplos e recusas."""
    ordenados = sorted(resultados, key=lambda r: (r.erro is not None, r.chave_ordem()))
    largura = max([len(r.modelo) for r in ordenados] + [len("Modelo")])
    linhas = [
        f"{'Modelo':<{largura}}  Aceitas  Citou o melhor  Tempo médio  1ª resposta",
    ]
    for r in ordenados:
        if r.erro is not None and not any(a.aceita for a in r.amostras):
            linhas.append(f"{r.modelo:<{largura}}  não rodou: {r.erro}")
            continue
        citou, total = r.citou_melhor
        linhas.append(
            f"{r.modelo:<{largura}}  {f'{r.aceitas}/{len(r.amostras)}':>7}  "
            f"{f'{citou}/{total}':>14}  {_segundos(r.tempo_medio_s):>11}  "
            f"{_segundos(r.primeira_s):>11}"
        )
    linhas.append("")
    linhas.append(
        "Aceitas: respostas que passaram na validação (as recusadas viram texto padrão). "
        "Tempo médio sem a 1ª resposta, que inclui carregar o modelo."
    )
    for r in ordenados:
        if not r.amostras:
            continue
        linhas.append("")
        linhas.append(f"== {r.modelo}")
        for a in r.amostras:
            if a.tarefa in ("explicação 1", "lição", "saudação", "comentário 1") and a.aceita:
                linhas.append(f"  {a.tarefa}: {a.texto}")
        for a in r.amostras:
            if not a.aceita:
                linhas.append(f"  {a.tarefa}: {a.situacao[:160]}")
    return linhas
