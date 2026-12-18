"""O tutor: transforma fatos já calculados em texto. Nunca escolhe nem sugere lances.

Cada texto tem uma versão padrão, montada só com os fatos, para quando o LLM não
responde ou a resposta é recusada pela validação. Lições e comentários da
personalidade não têm versão padrão: sem LLM, eles simplesmente não aparecem.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass

import chess

from xadrez3d.memory.banco import (
    ErroGuardado,
    ErroMemorizado,
    EstatisticaPartida,
    LanceDaPartida,
    Licao,
    Memoria,
)
from xadrez3d.tutor import prompts
from xadrez3d.tutor.cliente import ClienteLLM
from xadrez3d.tutor.fatos import (
    NOME_TIPO,
    FatosLance,
    autor,
    fatos_do_lance,
    perda_em_texto,
)
from xadrez3d.tutor.validacao import (
    FALA_DE_MATERIAL,
    casas_citadas,
    lances_citados,
    limpar,
    melhor_lance_trocado,
    palavras_fora_dos_fatos,
    problema,
    validar,
)

TIPOS_MATERIAL = {"peca_pendurada", "troca_ruim", "garfo_sofrido"}


@dataclass(frozen=True)
class Explicacao:
    fatos: FatosLance
    texto: str
    do_llm: bool
    """False quando o texto é o padrão, montado sem o LLM."""


def momentos_decisivos(lances: list[LanceDaPartida], n: int = 3) -> list[LanceDaPartida]:
    """Os `n` lances que mais perderam (de qualquer cor), em ordem na partida."""
    maiores = sorted(lances, key=lambda x: (-x.perda_cp, x.meio_lance))[:n]
    return sorted(maiores, key=lambda x: x.meio_lance)


def _fatos_da_partida(x: LanceDaPartida) -> FatosLance:
    return fatos_do_lance(
        x.fen,
        x.lance,
        autor=autor(x.cor, x.da_ia),
        perda_cp=x.perda_cp,
        categoria=x.categoria,
        tipo=x.tipo,
        melhor=x.melhor_lance,
        resposta=x.resposta,
        nota_antes=x.nota_antes,
        nota_depois=x.nota_depois,
    )


def _fatos_do_erro(e: ErroGuardado) -> FatosLance:
    cor = chess.Board(e.fen).turn
    return fatos_do_lance(
        e.fen,
        e.lance,
        autor=autor(cor, da_ia=True),
        perda_cp=e.perda_cp,
        categoria=e.categoria,
        tipo=e.tipo,
        melhor=e.melhor_lance,
        resposta=e.resposta,
    )


def _frase_resultado(info: EstatisticaPartida) -> str:
    ia_brancas = info.cor_ia == "brancas"
    if info.resultado == "1/2-1/2":
        return "Empate."
    if info.resultado in ("1-0", "0-1"):
        brancas_venceram = info.resultado == "1-0"
        return "A IA venceu." if brancas_venceram == ia_brancas else "Você venceu!"
    return "Partida interrompida."


class Tutor:
    def __init__(
        self,
        cliente: ClienteLLM | None,
        *,
        temperatura: float = 0.3,
        temperatura_personalidade: float = 0.5,
        timeout_personalidade_s: float | None = 10,
    ) -> None:
        """`cliente=None`: sem LLM; só os textos padrão."""
        self.cliente = cliente
        self.temperatura = temperatura
        self.temperatura_personalidade = temperatura_personalidade
        self.timeout_personalidade_s = timeout_personalidade_s
        self.recusas: list[tuple[str, str]] = []
        """(motivo, resposta) das últimas respostas descartadas, para depurar os prompts."""

    # ------------------------------------------------------------------ base

    def _gerar(
        self,
        prompt: str,
        *,
        sistema: str,
        lances: set[str],
        casas: set[str],
        max_frases: int,
        max_caracteres: int,
        temperatura: float | None = None,
        timeout_s: float | None = None,
        proibidas: tuple[str, ...] = (),
    ) -> str | None:
        if self.cliente is None:
            return None
        bruto = self.cliente.gerar(
            prompt,
            sistema=prompts.carregar(sistema),
            temperatura=self.temperatura if temperatura is None else temperatura,
            max_tokens=60 * max_frases + 40,
            timeout_s=timeout_s,
        )
        texto = validar(
            bruto,
            lances=lances,
            casas=casas,
            max_frases=max_frases,
            max_caracteres=max_caracteres,
            proibidas=proibidas,
        )
        if bruto is not None and texto is None:
            motivo = problema(limpar(bruto), lances, casas, proibidas) or "?"
            self.recusas = [*self.recusas, (motivo, bruto)][-20:]
        return texto

    @property
    def recusadas(self) -> int:
        return len(self.recusas)

    # ------------------------------------------------------------------ explicar um lance

    def explicar(self, fatos: FatosLance) -> Explicacao:
        """2 ou 3 frases sobre o lance. Sem LLM, ou se a resposta for recusada, o texto padrão."""
        texto = self._gerar(
            prompts.montar(
                "explicar_lance", fatos=fatos.em_texto(), fen=fatos.fen, sujeito=fatos.sujeito
            ),
            sistema="sistema_professor",
            lances=fatos.lances,
            casas=fatos.casas,
            max_frases=3,
            max_caracteres=450,
            proibidas=(
                *(() if fatos.tipo in TIPOS_MATERIAL else (FALA_DE_MATERIAL,)),
                *palavras_fora_dos_fatos(fatos.em_texto()),
                *((melhor_lance_trocado(fatos.melhor_san),) if fatos.melhor_san else ()),
            ),
        )
        if texto is None:
            return Explicacao(fatos, fatos.texto_padrao(), do_llm=False)
        return Explicacao(fatos, texto, do_llm=True)

    def comentar_fatos(
        self,
        fatos: str,
        *,
        pedido: str,
        tamanho: str = "1 ou 2 frases",
        max_frases: int = 2,
        timeout_s: float | None = None,
    ) -> str | None:
        """Texto curto sobre `fatos` (modo iniciante: dica, tática, lance da IA).

        Só valem os lances, casas, peças e cores que aparecem nos próprios fatos. None sem
        LLM ou com a resposta recusada: quem chama mostra o texto padrão."""
        return self._gerar(
            prompts.montar("explicar_fatos", pedido=pedido, fatos=fatos, tamanho=tamanho),
            sistema="sistema_professor",
            lances=set(lances_citados(fatos)),
            casas=set(casas_citadas(fatos)),
            max_frases=max_frases,
            max_caracteres=160 * max_frases,
            timeout_s=timeout_s,
            proibidas=palavras_fora_dos_fatos(fatos),
        )

    # ------------------------------------------------------------------ resumo pós-partida

    def resumo(
        self,
        info: EstatisticaPartida,
        lances: list[LanceDaPartida],
        n: int = 3,
        *,
        lembrar: Callable[[FatosLance], Licao | None] | None = None,
    ) -> list[str]:
        """Linhas do resumo: resultado e os `n` momentos decisivos, explicados.

        `lembrar(fatos)`: a lição antiga parecida com um erro da IA, se houver. Ela entra
        como foi gravada (já validada quando foi escrita), sem passar pelo LLM de novo."""
        linhas = [
            f"Resumo da partida {info.partida_id} ({info.data[:10]}, IA de {info.cor_ia}, "
            f"nível {info.nivel}): {info.resultado}. {_frase_resultado(info)}"
        ]
        momentos = momentos_decisivos(lances, n)
        if not momentos:
            linhas.append("Nenhum erro encontrado pela análise. Partida limpa dos dois lados!")
            return linhas
        da_ia = sum(m.da_ia for m in momentos)
        linhas.append(
            f"Momentos decisivos ({len(momentos)}): {da_ia} da IA e {len(momentos) - da_ia} seus."
        )
        for i, m in enumerate(momentos, 1):
            exp = self.explicar(_fatos_da_partida(m))
            f = exp.fatos
            quem = "IA" if m.da_ia else "Você"
            linhas.append("")
            linhas.append(
                f"{i}. Lance {f.numero} {f.lance_san} ({quem}): perdeu "
                f"{perda_em_texto(f.perda_cp)}, {f.nome_categoria} ({f.nome_tipo})."
            )
            linhas.append(f"   {exp.texto}")
            licao = lembrar(f) if lembrar is not None and m.da_ia else None
            if licao is not None:
                tipo = NOME_TIPO.get(licao.tipo, licao.tipo)
                linhas.append(
                    f"   A IA já tinha uma lição parecida ({tipo}, de {licao.criada_em[:10]}): "
                    f'"{licao.texto}"'
                )
        return linhas

    # ------------------------------------------------------------------ lições

    def escrever_licoes(self, memoria: Memoria, minimo: int = 3) -> list[Licao]:
        """Para cada tipo com `minimo` erros da IA ainda sem lição, escreve e grava uma.

        Sem LLM (ou com resposta recusada) nada é gravado: os erros continuam sem lição
        e a tentativa se repete depois da próxima partida.
        """
        if self.cliente is None:
            return []
        grupos: dict[str, list[ErroGuardado]] = defaultdict(list)
        for erro in memoria.erros_sem_licao():
            grupos[erro.tipo].append(erro)

        novas: list[Licao] = []
        for tipo, erros in sorted(grupos.items()):
            if len(erros) < minimo:
                continue
            texto = self.escrever_licao(tipo, erros)
            if texto is None:
                continue
            ids = [e.id for e in erros]
            licao_id = memoria.registrar_licao(tipo=tipo, texto=texto, erro_ids=ids)
            novas.append(Licao(licao_id, tipo, texto, sorted(ids), ""))
        return novas

    def escrever_licao(self, tipo: str, erros: list[ErroGuardado]) -> str | None:
        """O texto de uma lição sobre `erros` (todos do mesmo `tipo`), sem gravar nada."""
        if self.cliente is None:
            return None
        exemplos = [_fatos_do_erro(e) for e in sorted(erros, key=lambda e: -e.perda_cp)[:3]]
        return self._gerar(
            prompts.montar(
                "licao",
                tipo=NOME_TIPO.get(tipo, tipo),
                quantidade=len(erros),
                exemplos="\n\n".join(f.em_texto() for f in exemplos),
            ),
            sistema="sistema_ia",
            lances=set().union(*(f.lances for f in exemplos)),
            casas=set().union(*(f.casas for f in exemplos)),
            max_frases=2,
            max_caracteres=300,
        )

    # ------------------------------------------------------------------ personalidade

    def saudacao(self, nivel: str, licao: Licao | None) -> str | None:
        """Uma frase de boas-vindas que cita a lição mais recente. Sem lição, nada."""
        if licao is None:
            return None
        return self._gerar(
            prompts.montar("saudacao", nivel=nivel, licao=licao.texto),
            sistema="sistema_ia",
            lances=set(lances_citados(licao.texto)),  # a lição já foi validada
            casas=set(casas_citadas(licao.texto)),
            max_frases=2,
            max_caracteres=220,
            temperatura=self.temperatura_personalidade,
            timeout_s=self.timeout_personalidade_s,
        )

    def comentario_erro_evitado(
        self, tabuleiro: chess.Board, lance: chess.Move, erro: ErroMemorizado
    ) -> str | None:
        """A IA comenta que lembrou de um erro antigo nesta posição e jogou outro lance."""
        fatos = fatos_do_lance(
            tabuleiro.fen(),
            erro.lance,
            autor="a IA",
            perda_cp=erro.perda_cp,
            categoria=erro.categoria,
            tipo=erro.tipo,
            resposta=erro.resposta,
        )
        lance_agora = tabuleiro.san(lance)
        return self._gerar(
            prompts.montar(
                "comentario",
                lance_antes=fatos.lance_san,
                categoria=fatos.nome_categoria,
                tipo=fatos.nome_tipo,
                motivo=fatos.motivo,
                lance_agora=lance_agora,
            ),
            sistema="sistema_ia",
            lances=fatos.lances | {lance_agora},
            casas=fatos.casas | {chess.square_name(lance.to_square)},
            max_frases=2,
            max_caracteres=220,
            temperatura=self.temperatura_personalidade,
            timeout_s=self.timeout_personalidade_s,
        )
