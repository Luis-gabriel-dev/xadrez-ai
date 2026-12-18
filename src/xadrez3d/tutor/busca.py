"""Busca nas lições da IA pelo significado do texto (embeddings do Ollama) ou por palavras.

Os vetores das lições ficam no SQLite, um por modelo, e são comparados por cosseno em
Python: com dezenas ou centenas de lições, isso leva milissegundos. Sem o modelo de
embeddings (Ollama fora do ar, modelo não instalado), a busca cai para as palavras em
comum. A busca só devolve lições já gravadas; não gera texto nem lances.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from xadrez3d.memory.banco import Licao, Memoria
from xadrez3d.tutor.fatos import FatosLance


class ClienteEmbeddings(Protocol):
    ultimo_erro: str | None

    def vetores(self, textos: Sequence[str], *, consulta: bool) -> tuple[str, list[list[float]]]:
        """(modelo, vetores), ou ("", []) se não deu."""
        ...


@dataclass(frozen=True)
class Achado:
    licao: Licao
    similaridade: float
    """De 0 a 1: cosseno dos vetores, ou a fração das palavras da busca achadas na lição."""


@dataclass(frozen=True)
class Resultado:
    achados: list[Achado]
    por_significado: bool
    """False quando caiu para a busca por palavras."""
    motivo: str | None = None
    """Por que não buscou pelo significado (só quando `por_significado` é False)."""


def texto_do_erro(fatos: FatosLance) -> str:
    """O erro em palavras, para buscar a lição parecida (sem FEN nem números, que só
    atrapalham a comparação de significado)."""
    return f"{fatos.nome_tipo}: {fatos.descricao_lance}. {fatos.motivo}"


def cosseno(a: Sequence[float], b: Sequence[float]) -> float:
    norma = math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b, strict=True)) / norma if norma else 0.0


def _palavras(texto: str) -> set[str]:
    """Palavras de 3 letras ou mais, sem acento, em minúsculas e sem o "s" do plural
    ("cavalos" e "cavalo" contam como a mesma)."""
    sem_acento = unicodedata.normalize("NFKD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if not unicodedata.combining(c))
    palavras = (p for p in re.findall(r"\w+", sem_acento) if len(p) >= 3)
    return {p[:-1] if len(p) > 3 and p.endswith("s") else p for p in palavras}


def buscar_por_palavras(licoes: Sequence[Licao], texto: str, n: int = 3) -> list[Achado]:
    """As lições com mais palavras da busca, da que tem mais para a que tem menos."""
    procuradas = _palavras(texto)
    if not procuradas:
        return []
    achados = []
    for licao in licoes:
        comuns = procuradas & _palavras(licao.texto)
        if comuns:
            achados.append(Achado(licao, len(comuns) / len(procuradas)))
    achados.sort(key=lambda a: (-a.similaridade, -a.licao.id))
    return achados[:n]


class BuscaLicoes:
    def __init__(self, memoria: Memoria, cliente: ClienteEmbeddings | None) -> None:
        """`cliente=None`: só a busca por palavras."""
        self.memoria = memoria
        self.cliente = cliente

    def _sem_significado(self) -> str:
        if self.cliente is None:
            return "sem modelo de embeddings na configuração"
        return self.cliente.ultimo_erro or "o modelo de embeddings não respondeu"

    def indexar(self, licoes: Sequence[Licao] | None = None, modelo: str | None = None) -> int:
        """Faz os vetores das lições que ainda não têm (com o modelo atual, ou `modelo`).
        Devolve quantos fez; 0 também quando o modelo não respondeu."""
        if self.cliente is None:
            return 0
        licoes = self.memoria.licoes() if licoes is None else licoes
        if modelo is None:
            modelo, _ = self.cliente.vetores(["teste"], consulta=True)
            if not modelo:
                return 0
        prontos = self.memoria.vetores_licoes(modelo)
        faltam = [licao for licao in licoes if licao.id not in prontos]
        if not faltam:
            return 0
        usado, vetores = self.cliente.vetores([x.texto for x in faltam], consulta=False)
        if usado != modelo or len(vetores) != len(faltam):
            return 0  # o modelo mudou no meio (passou para a reserva) ou falhou
        for licao, vetor in zip(faltam, vetores, strict=True):
            self.memoria.guardar_vetor_licao(licao.id, modelo, vetor)
        return len(faltam)

    def buscar(
        self,
        texto: str,
        n: int = 3,
        *,
        minimo: float = 0.0,
        licoes: Sequence[Licao] | None = None,
    ) -> Resultado:
        """As `n` lições mais parecidas com `texto`, com similaridade >= `minimo`.

        `licoes`: onde procurar (padrão: todas). Pelo significado quando o modelo de
        embeddings responde; senão, pelas palavras em comum (e o `minimo` não vale)."""
        licoes = self.memoria.licoes() if licoes is None else licoes
        if not licoes:
            return Resultado([], self.cliente is not None)
        modelo, vetores = ("", [])
        if self.cliente is not None:
            modelo, vetores = self.cliente.vetores([texto], consulta=True)
        if not modelo or not vetores:
            return Resultado(buscar_por_palavras(licoes, texto, n), False, self._sem_significado())
        self.indexar(licoes, modelo)
        guardados = self.memoria.vetores_licoes(modelo)
        achados = [
            Achado(licao, cosseno(vetores[0], guardados[licao.id]))
            for licao in licoes
            if licao.id in guardados
        ]
        achados = [a for a in achados if a.similaridade >= minimo]
        achados.sort(key=lambda a: (-a.similaridade, -a.licao.id))
        return Resultado(achados[:n], True)

    def mais_parecida(
        self, texto: str, minimo: float, licoes: Sequence[Licao] | None = None
    ) -> Achado | None:
        """A lição mais parecida pelo significado, se passar do `minimo`. Sem o modelo de
        embeddings, None: as palavras em comum não bastam para afirmar que é parecida."""
        resultado = self.buscar(texto, 1, minimo=minimo, licoes=licoes)
        if not resultado.por_significado or not resultado.achados:
            return None
        return resultado.achados[0]
