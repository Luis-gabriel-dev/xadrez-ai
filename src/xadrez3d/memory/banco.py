"""Memória da IA em SQLite: partidas, erros, estatísticas, lições e progressão.

Todas as consultas são parametrizadas. Lances circulam como `chess.Move` e viram UCI
só na hora de gravar. Use `Memoria(":memory:")` nos testes.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from array import array
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import chess

CATEGORIAS = ("imprecisao", "erro", "erro_grave")

# Cada item é uma migração; a posição na lista (a partir de 1) é a versão do banco.
_MIGRACOES = [
    """
    CREATE TABLE partidas (
        id INTEGER PRIMARY KEY,
        data TEXT NOT NULL,
        pgn TEXT NOT NULL,
        resultado TEXT NOT NULL,
        nivel INTEGER NOT NULL,
        modo TEXT NOT NULL,          -- 'fixo' ou 'aprende'
        cor_ia TEXT NOT NULL         -- 'brancas' ou 'pretas'
    );
    CREATE TABLE erros (
        id INTEGER PRIMARY KEY,
        partida_id INTEGER NOT NULL REFERENCES partidas(id),  -- primeira vez que apareceu
        chave_posicao TEXT NOT NULL,
        fen TEXT NOT NULL,
        lance_jogado TEXT NOT NULL,
        melhor_lance TEXT,
        perda_cp INTEGER NOT NULL,
        categoria TEXT NOT NULL,
        tipo TEXT NOT NULL,
        vezes_visto INTEGER NOT NULL DEFAULT 1,
        UNIQUE (chave_posicao, lance_jogado)
    );
    CREATE INDEX idx_erros_chave ON erros(chave_posicao);
    CREATE TABLE ocorrencias (
        erro_id INTEGER NOT NULL REFERENCES erros(id),
        partida_id INTEGER NOT NULL REFERENCES partidas(id),
        perda_cp INTEGER NOT NULL,
        categoria TEXT NOT NULL,
        tipo TEXT NOT NULL
    );
    CREATE INDEX idx_ocorrencias_partida ON ocorrencias(partida_id);
    CREATE TABLE licoes (
        id INTEGER PRIMARY KEY,
        tipo TEXT NOT NULL,
        texto TEXT NOT NULL,
        exemplos TEXT NOT NULL,      -- JSON com ids de erros
        criada_em TEXT NOT NULL
    );
    CREATE TABLE estatisticas (
        partida_id INTEGER PRIMARY KEY REFERENCES partidas(id),
        lances_ia INTEGER NOT NULL,
        erros_graves INTEGER NOT NULL,
        erros_graves_repetidos INTEGER NOT NULL,
        perda_media_cp REAL NOT NULL
    );
    CREATE TABLE progressao (
        id INTEGER PRIMARY KEY,
        criada_em TEXT NOT NULL,
        partida_id INTEGER REFERENCES partidas(id),  -- última partida considerada
        nivel INTEGER NOT NULL,
        ajustes TEXT NOT NULL,       -- JSON
        motivo TEXT NOT NULL
    );
    """,
    # 2: resposta do adversário nos erros e os erros das duas cores de cada partida (resumo).
    """
    ALTER TABLE erros ADD COLUMN resposta TEXT;
    CREATE TABLE lances_partida (
        partida_id INTEGER NOT NULL REFERENCES partidas(id),
        meio_lance INTEGER NOT NULL,
        cor TEXT NOT NULL,           -- 'brancas' ou 'pretas'
        da_ia INTEGER NOT NULL,      -- 1 se o lance foi da IA
        fen TEXT NOT NULL,
        lance TEXT NOT NULL,
        melhor_lance TEXT,
        resposta TEXT,               -- melhor resposta do adversário depois do lance
        nota_antes INTEGER NOT NULL, -- do ponto de vista de quem jogou
        nota_depois INTEGER NOT NULL,
        perda_cp INTEGER NOT NULL,
        categoria TEXT NOT NULL,
        tipo TEXT NOT NULL,
        PRIMARY KEY (partida_id, meio_lance)
    );
    """,
    # 3: dicas pedidas no modo iniciante (a partida é ligada no fim, quando é gravada).
    """
    CREATE TABLE dicas_usadas (
        id INTEGER PRIMARY KEY,
        criada_em TEXT NOT NULL,
        partida_id INTEGER REFERENCES partidas(id),
        fen TEXT NOT NULL,
        nivel INTEGER NOT NULL,      -- 1: a peça; 2: a ideia; 3: o lance exato
        lance TEXT NOT NULL          -- o melhor lance (Stockfish ou motor) por trás da dica
    );
    CREATE INDEX idx_dicas_partida ON dicas_usadas(partida_id);
    """,
    # 4: vetores de texto das lições (busca pelo significado), um por modelo de embeddings.
    """
    CREATE TABLE vetores_licoes (
        licao_id INTEGER NOT NULL REFERENCES licoes(id),
        modelo TEXT NOT NULL,
        vetor BLOB NOT NULL,         -- float32 little-endian
        PRIMARY KEY (licao_id, modelo)
    );
    """,
    # 5: partidas favoritas (a estrela da lista de replays).
    """
    ALTER TABLE partidas ADD COLUMN favorita INTEGER NOT NULL DEFAULT 0;
    """,
]


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _cor_texto(cor: chess.Color) -> str:
    return "brancas" if cor == chess.WHITE else "pretas"


def _partida_gravada(r: sqlite3.Row) -> PartidaGravada:
    return PartidaGravada(
        id=r["id"],
        data=r["data"],
        resultado=r["resultado"],
        nivel=r["nivel"],
        modo=r["modo"],
        cor_ia=chess.WHITE if r["cor_ia"] == "brancas" else chess.BLACK,
        pgn=r["pgn"],
        favorita=bool(r["favorita"]),
    )


def _uci(lance: chess.Move | None) -> str | None:
    return lance.uci() if lance else None


def _lance(uci: str | None) -> chess.Move | None:
    return chess.Move.from_uci(uci) if uci else None


@dataclass(frozen=True)
class RegistroErro:
    """Um erro encontrado pela análise, pronto para ser gravado."""

    chave_posicao: str
    fen: str
    lance_jogado: chess.Move
    melhor_lance: chess.Move | None
    perda_cp: int
    categoria: str
    tipo: str
    resposta: chess.Move | None = None
    """Melhor resposta do adversário depois do erro."""


@dataclass(frozen=True)
class ErroMemorizado:
    """Um erro guardado, como o motor o consulta."""

    lance: chess.Move
    melhor_lance: chess.Move | None
    perda_cp: int
    categoria: str
    tipo: str
    vezes_visto: int
    resposta: chess.Move | None = None

    @property
    def grave(self) -> bool:
        return self.categoria == "erro_grave"


@dataclass(frozen=True)
class ErroGuardado:
    """Um erro da IA com tudo o que está guardado sobre ele (usado pelas lições)."""

    id: int
    fen: str
    lance: chess.Move
    melhor_lance: chess.Move | None
    resposta: chess.Move | None
    perda_cp: int
    categoria: str
    tipo: str
    vezes_visto: int


@dataclass(frozen=True)
class Licao:
    id: int
    tipo: str
    texto: str
    erro_ids: list[int]
    criada_em: str


@dataclass(frozen=True)
class LanceDaPartida:
    """Um erro (de qualquer cor) de uma partida analisada. Alimenta o resumo pós-partida."""

    meio_lance: int
    cor: chess.Color
    da_ia: bool
    fen: str
    lance: chess.Move
    melhor_lance: chess.Move | None
    resposta: chess.Move | None
    nota_antes: int
    nota_depois: int
    perda_cp: int
    categoria: str
    tipo: str


@dataclass(frozen=True)
class PartidaGravada:
    id: int
    data: str
    resultado: str
    nivel: int
    modo: str
    cor_ia: chess.Color
    pgn: str
    favorita: bool = False
    """Marcada com a estrela na lista de replays."""


@dataclass(frozen=True)
class EstatisticaPartida:
    partida_id: int
    data: str
    nivel: int
    modo: str
    cor_ia: str
    resultado: str
    lances_ia: int
    erros_graves: int
    erros_graves_repetidos: int
    perda_media_cp: float


@dataclass(frozen=True)
class EstadoProgressao:
    nivel: int
    ajustes: dict[str, Any] = field(default_factory=dict)
    partida_id: int | None = None
    motivo: str = ""
    criada_em: str = ""


@dataclass(frozen=True)
class ErrosDaPartida:
    partida_id: int
    erros: list[tuple[str, str]]  # (tipo, categoria) de cada ocorrência
    lances_ia: int = 0

    @property
    def graves(self) -> int:
        return sum(cat == "erro_grave" for _, cat in self.erros)


class Memoria:
    def __init__(self, caminho: str | Path) -> None:
        if str(caminho) != ":memory:":
            Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        # A interface 3D usa o banco numa thread de trabalho (uma só, que serializa tudo),
        # criada depois da conexão; a thread da tela nunca toca no banco.
        self._con = sqlite3.connect(str(caminho), check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.execute("PRAGMA foreign_keys = ON")
        self.migrar()

    # ------------------------------------------------------------------ ciclo de vida

    def migrar(self) -> None:
        versao = self._con.execute("PRAGMA user_version").fetchone()[0]
        for numero, sql in enumerate(_MIGRACOES[versao:], start=versao + 1):
            with self._con:
                self._con.executescript(sql)
                self._con.execute(f"PRAGMA user_version = {numero}")  # inteiro nosso

    @property
    def versao(self) -> int:
        return self._con.execute("PRAGMA user_version").fetchone()[0]

    def fechar(self) -> None:
        self._con.close()

    def __enter__(self) -> Memoria:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()

    # ------------------------------------------------------------------ partidas

    def registrar_partida(
        self,
        *,
        pgn: str,
        resultado: str,
        nivel: int,
        modo: str,
        cor_ia: chess.Color,
        data: str | None = None,
    ) -> int:
        with self._con:
            cur = self._con.execute(
                "INSERT INTO partidas (data, pgn, resultado, nivel, modo, cor_ia)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (data or _agora(), pgn, resultado, nivel, modo, _cor_texto(cor_ia)),
            )
        return int(cur.lastrowid)

    def total_partidas(self) -> int:
        return self._con.execute("SELECT COUNT(*) FROM partidas").fetchone()[0]

    def partidas(self) -> list[PartidaGravada]:
        """Todas as partidas gravadas, da mais antiga para a mais nova."""
        linhas = self._con.execute(
            "SELECT id, data, resultado, nivel, modo, cor_ia, pgn, favorita FROM partidas"
            " ORDER BY id"
        ).fetchall()
        return [_partida_gravada(r) for r in linhas]

    def partida(self, partida_id: int) -> PartidaGravada | None:
        r = self._con.execute(
            "SELECT id, data, resultado, nivel, modo, cor_ia, pgn, favorita FROM partidas"
            " WHERE id = ?",
            (partida_id,),
        ).fetchone()
        return _partida_gravada(r) if r else None

    def marcar_favorita(self, partida_id: int, favorita: bool) -> bool:
        """Põe ou tira a estrela da partida. Devolve False se ela não existe."""
        with self._con:
            cur = self._con.execute(
                "UPDATE partidas SET favorita = ? WHERE id = ?", (int(favorita), partida_id)
            )
        return cur.rowcount > 0

    # ------------------------------------------------------------------ erros

    def registrar_erro(self, partida_id: int, erro: RegistroErro) -> bool:
        """Grava o erro. Devolve True se é novo, False se a mesma posição + lance já existia.

        Se já existia, soma 1 em `vezes_visto` e guarda a maior perda vista.
        """
        if erro.categoria not in CATEGORIAS:
            raise ValueError(f"categoria inválida: {erro.categoria}")
        lance = erro.lance_jogado.uci()
        melhor, resposta = _uci(erro.melhor_lance), _uci(erro.resposta)
        with self._con:
            linha = self._con.execute(
                "SELECT id, perda_cp FROM erros WHERE chave_posicao = ? AND lance_jogado = ?",
                (erro.chave_posicao, lance),
            ).fetchone()
            if linha is None:
                cur = self._con.execute(
                    "INSERT INTO erros (partida_id, chave_posicao, fen, lance_jogado,"
                    " melhor_lance, resposta, perda_cp, categoria, tipo)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        partida_id,
                        erro.chave_posicao,
                        erro.fen,
                        lance,
                        melhor,
                        resposta,
                        erro.perda_cp,
                        erro.categoria,
                        erro.tipo,
                    ),
                )
                erro_id, novo = cur.lastrowid, True
            else:
                erro_id, novo = linha["id"], False
                self._con.execute(
                    "UPDATE erros SET vezes_visto = vezes_visto + 1 WHERE id = ?", (erro_id,)
                )
                if erro.perda_cp > linha["perda_cp"]:
                    self._con.execute(
                        "UPDATE erros SET perda_cp = ?, categoria = ?, tipo = ?, melhor_lance = ?,"
                        " resposta = ? WHERE id = ?",
                        (erro.perda_cp, erro.categoria, erro.tipo, melhor, resposta, erro_id),
                    )
            self._con.execute(
                "INSERT INTO ocorrencias (erro_id, partida_id, perda_cp, categoria, tipo)"
                " VALUES (?, ?, ?, ?, ?)",
                (erro_id, partida_id, erro.perda_cp, erro.categoria, erro.tipo),
            )
        return novo

    def erros_na_posicao(self, chave: str) -> list[ErroMemorizado]:
        linhas = self._con.execute(
            "SELECT lance_jogado, melhor_lance, perda_cp, categoria, tipo, vezes_visto, resposta"
            " FROM erros WHERE chave_posicao = ? ORDER BY perda_cp DESC",
            (chave,),
        ).fetchall()
        return [
            ErroMemorizado(
                lance=chess.Move.from_uci(r["lance_jogado"]),
                melhor_lance=chess.Move.from_uci(r["melhor_lance"]) if r["melhor_lance"] else None,
                perda_cp=r["perda_cp"],
                categoria=r["categoria"],
                tipo=r["tipo"],
                vezes_visto=r["vezes_visto"],
                resposta=_lance(r["resposta"]),
            )
            for r in linhas
        ]

    def total_erros(self) -> int:
        return self._con.execute("SELECT COUNT(*) FROM erros").fetchone()[0]

    def total_ocorrencias(self, partida_id: int) -> int:
        """Quantos erros da IA a análise achou nessa partida."""
        return self._con.execute(
            "SELECT COUNT(*) FROM ocorrencias WHERE partida_id = ?", (partida_id,)
        ).fetchone()[0]

    def erros_sem_licao(
        self, categorias: tuple[str, ...] = ("erro", "erro_grave")
    ) -> list[ErroGuardado]:
        """Erros das `categorias` que ainda não aparecem em nenhuma lição, do mais antigo."""
        cobertos = {i for licao in self.licoes() for i in licao.erro_ids}
        marcas = ", ".join("?" for _ in categorias)
        linhas = self._con.execute(
            "SELECT id, fen, lance_jogado, melhor_lance, resposta, perda_cp, categoria, tipo,"
            f" vezes_visto FROM erros WHERE categoria IN ({marcas}) ORDER BY id",  # só marcas
            categorias,
        ).fetchall()
        return [
            ErroGuardado(
                id=r["id"],
                fen=r["fen"],
                lance=chess.Move.from_uci(r["lance_jogado"]),
                melhor_lance=_lance(r["melhor_lance"]),
                resposta=_lance(r["resposta"]),
                perda_cp=r["perda_cp"],
                categoria=r["categoria"],
                tipo=r["tipo"],
                vezes_visto=r["vezes_visto"],
            )
            for r in linhas
            if r["id"] not in cobertos
        ]

    # ------------------------------------------------------------------ lições

    def registrar_licao(self, *, tipo: str, texto: str, erro_ids: list[int]) -> int:
        with self._con:
            cur = self._con.execute(
                "INSERT INTO licoes (tipo, texto, exemplos, criada_em) VALUES (?, ?, ?, ?)",
                (tipo, texto, json.dumps(sorted(erro_ids)), _agora()),
            )
        return int(cur.lastrowid)

    def licoes(self) -> list[Licao]:
        linhas = self._con.execute(
            "SELECT id, tipo, texto, exemplos, criada_em FROM licoes ORDER BY id"
        ).fetchall()
        return [
            Licao(r["id"], r["tipo"], r["texto"], json.loads(r["exemplos"]), r["criada_em"])
            for r in linhas
        ]

    def guardar_vetor_licao(self, licao_id: int, modelo: str, vetor: list[float]) -> None:
        dados = array("f", vetor)
        if sys.byteorder == "big":
            dados.byteswap()
        with self._con:
            self._con.execute(
                "INSERT OR REPLACE INTO vetores_licoes (licao_id, modelo, vetor) VALUES (?, ?, ?)",
                (licao_id, modelo, dados.tobytes()),
            )

    def vetores_licoes(self, modelo: str) -> dict[int, list[float]]:
        """{id da lição: vetor} feitos com `modelo`."""
        linhas = self._con.execute(
            "SELECT licao_id, vetor FROM vetores_licoes WHERE modelo = ?", (modelo,)
        ).fetchall()
        vetores = {}
        for r in linhas:
            dados = array("f")
            dados.frombytes(r["vetor"])
            if sys.byteorder == "big":
                dados.byteswap()
            vetores[r["licao_id"]] = dados.tolist()
        return vetores

    # ------------------------------------------------------------------ lances da partida

    def registrar_lances_partida(self, partida_id: int, lances: list[LanceDaPartida]) -> None:
        with self._con:
            self._con.executemany(
                "INSERT OR REPLACE INTO lances_partida (partida_id, meio_lance, cor, da_ia, fen,"
                " lance, melhor_lance, resposta, nota_antes, nota_depois, perda_cp, categoria,"
                " tipo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    (
                        partida_id,
                        x.meio_lance,
                        _cor_texto(x.cor),
                        int(x.da_ia),
                        x.fen,
                        x.lance.uci(),
                        _uci(x.melhor_lance),
                        _uci(x.resposta),
                        x.nota_antes,
                        x.nota_depois,
                        x.perda_cp,
                        x.categoria,
                        x.tipo,
                    )
                    for x in lances
                ],
            )

    def lances_da_partida(self, partida_id: int) -> list[LanceDaPartida]:
        linhas = self._con.execute(
            "SELECT * FROM lances_partida WHERE partida_id = ? ORDER BY meio_lance",
            (partida_id,),
        ).fetchall()
        return [
            LanceDaPartida(
                meio_lance=r["meio_lance"],
                cor=chess.WHITE if r["cor"] == "brancas" else chess.BLACK,
                da_ia=bool(r["da_ia"]),
                fen=r["fen"],
                lance=chess.Move.from_uci(r["lance"]),
                melhor_lance=_lance(r["melhor_lance"]),
                resposta=_lance(r["resposta"]),
                nota_antes=r["nota_antes"],
                nota_depois=r["nota_depois"],
                perda_cp=r["perda_cp"],
                categoria=r["categoria"],
                tipo=r["tipo"],
            )
            for r in linhas
        ]

    def erros_por_partida(self, *, modo: str, depois_de: int = 0) -> list[ErrosDaPartida]:
        """Para cada partida do `modo` com id > `depois_de` (e já analisada), seus erros."""
        partidas = self._con.execute(
            "SELECT p.id, e.lances_ia FROM partidas p JOIN estatisticas e ON e.partida_id = p.id"
            " WHERE p.modo = ? AND p.id > ? ORDER BY p.id",
            (modo, depois_de),
        ).fetchall()
        resultado = []
        for pid, lances_ia in partidas:
            erros = self._con.execute(
                "SELECT tipo, categoria FROM ocorrencias WHERE partida_id = ?", (pid,)
            ).fetchall()
            resultado.append(
                ErrosDaPartida(pid, [(r["tipo"], r["categoria"]) for r in erros], lances_ia)
            )
        return resultado

    # ------------------------------------------------------------------ estatísticas

    def registrar_estatisticas(
        self,
        partida_id: int,
        *,
        lances_ia: int,
        erros_graves: int,
        erros_graves_repetidos: int,
        perda_media_cp: float,
    ) -> None:
        with self._con:
            self._con.execute(
                "INSERT OR REPLACE INTO estatisticas (partida_id, lances_ia, erros_graves,"
                " erros_graves_repetidos, perda_media_cp) VALUES (?, ?, ?, ?, ?)",
                (partida_id, lances_ia, erros_graves, erros_graves_repetidos, perda_media_cp),
            )

    def estatisticas(self, partida_id: int | None = None) -> list[EstatisticaPartida]:
        """Partidas analisadas, em ordem. Com `partida_id`, só essa (lista vazia se não há)."""
        sql = (
            "SELECT p.id, p.data, p.nivel, p.modo, p.cor_ia, p.resultado, e.lances_ia,"
            " e.erros_graves, e.erros_graves_repetidos, e.perda_media_cp"
            " FROM partidas p JOIN estatisticas e ON e.partida_id = p.id"
        )
        if partida_id is None:
            linhas = self._con.execute(sql + " ORDER BY p.id").fetchall()
        else:
            linhas = self._con.execute(sql + " WHERE p.id = ?", (partida_id,)).fetchall()
        return [EstatisticaPartida(*tuple(r)) for r in linhas]

    # ------------------------------------------------------------------ progressão

    def progressao_atual(self) -> EstadoProgressao | None:
        r = self._con.execute(
            "SELECT nivel, ajustes, partida_id, motivo, criada_em FROM progressao"
            " ORDER BY id DESC LIMIT 1"
        ).fetchone()
        if r is None:
            return None
        return EstadoProgressao(
            nivel=r["nivel"],
            ajustes=json.loads(r["ajustes"]),
            partida_id=r["partida_id"],
            motivo=r["motivo"],
            criada_em=r["criada_em"],
        )

    def registrar_progressao(
        self, *, nivel: int, ajustes: dict[str, Any], motivo: str, partida_id: int | None
    ) -> None:
        with self._con:
            self._con.execute(
                "INSERT INTO progressao (criada_em, partida_id, nivel, ajustes, motivo)"
                " VALUES (?, ?, ?, ?, ?)",
                (_agora(), partida_id, nivel, json.dumps(ajustes, sort_keys=True), motivo),
            )

    # ------------------------------------------------------------------ dicas (modo iniciante)

    def registrar_dica(self, *, fen: str, nivel: int, lance: chess.Move) -> int:
        """Grava uma dica pedida durante a partida (ainda sem partida ligada)."""
        with self._con:
            cur = self._con.execute(
                "INSERT INTO dicas_usadas (criada_em, fen, nivel, lance) VALUES (?, ?, ?, ?)",
                (_agora(), fen, nivel, lance.uci()),
            )
        return int(cur.lastrowid)

    def ligar_dicas(self, dica_ids: list[int], partida_id: int) -> None:
        """Liga as dicas pedidas numa partida à partida, quando ela é gravada."""
        with self._con:
            self._con.executemany(
                "UPDATE dicas_usadas SET partida_id = ? WHERE id = ?",
                [(partida_id, i) for i in dica_ids],
            )

    def dicas_por_nivel(self, partida_id: int | None = None) -> dict[int, int]:
        """Quantas dicas de cada nível foram pedidas (numa partida, ou em todas)."""
        sql = "SELECT nivel, COUNT(*) FROM dicas_usadas"
        args: tuple = ()
        if partida_id is not None:
            sql += " WHERE partida_id = ?"
            args = (partida_id,)
        linhas = self._con.execute(sql + " GROUP BY nivel", args).fetchall()
        return {int(nivel): int(n) for nivel, n in linhas}

    def historico_progressao(self) -> list[EstadoProgressao]:
        linhas = self._con.execute(
            "SELECT nivel, ajustes, partida_id, motivo, criada_em FROM progressao ORDER BY id"
        ).fetchall()
        return [
            EstadoProgressao(
                nivel=r["nivel"],
                ajustes=json.loads(r["ajustes"]),
                partida_id=r["partida_id"],
                motivo=r["motivo"],
                criada_em=r["criada_em"],
            )
            for r in linhas
        ]
