"""Perfis de jogador: cada pessoa tem a própria pasta de dados.

Na pasta de um perfil ficam o banco (`xadrez.db`: memória de erros, nível da IA que
aprende, lições, dicas) e os PGNs. Assim a IA aprende os padrões de cada pessoa sem
misturar com os de outra, e o banco não muda.

O perfil "principal" é a pasta de dados de sempre (`data/`); os outros ficam em
`data/perfis/<chave>/`, com o nome escrito pela pessoa em `nome.txt`.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, replace
from pathlib import Path

from xadrez3d.config import Config
from xadrez3d.engine import aprendizado
from xadrez3d.engine.niveis import NOMES_NIVEIS
from xadrez3d.memory.banco import Memoria

PRINCIPAL = "principal"
TAMANHO_MAXIMO = 30
_ARQUIVO_NOME = "nome.txt"


@dataclass(frozen=True)
class Perfil:
    chave: str
    """Nome da pasta, sem acentos nem espaços ("maria-clara"); "principal" para o padrão."""
    nome: str
    """Como a pessoa escreveu ("Maria Clara")."""
    pasta: Path

    @property
    def principal(self) -> bool:
        return self.chave == PRINCIPAL

    @property
    def nome_no_pgn(self) -> str:
        return "Jogador" if self.principal else self.nome


def chave_do_nome(nome: str) -> str:
    """ "Maria Clara" -> "maria-clara". Levanta `ValueError` se não sobrar nada ou se o
    nome for comprido demais."""
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    chave = re.sub(r"[^a-z0-9]+", "-", sem_acento.lower()).strip("-")
    if not chave:
        raise ValueError("o nome do perfil precisa ter pelo menos uma letra ou número")
    if len(nome.strip()) > TAMANHO_MAXIMO:
        raise ValueError(f"o nome do perfil pode ter até {TAMANHO_MAXIMO} letras")
    return chave


def _pasta_dos_perfis(config: Config) -> Path:
    return config.pasta_dados / "perfis"


def perfil(config: Config, nome: str) -> Perfil:
    """O perfil com esse nome (sem criar nada). `config` é a configuração base."""
    chave = chave_do_nome(nome)
    if chave == PRINCIPAL:
        return Perfil(PRINCIPAL, "Principal", config.pasta_dados)
    pasta = _pasta_dos_perfis(config) / chave
    arquivo = pasta / _ARQUIVO_NOME
    escrito = arquivo.read_text(encoding="utf-8").strip() if arquivo.exists() else ""
    return Perfil(chave, escrito or nome.strip(), pasta)


def existe(config: Config, nome: str) -> bool:
    p = perfil(config, nome)
    return p.principal or p.pasta.is_dir()


def criar_perfil(config: Config, nome: str) -> Perfil:
    """Cria a pasta do perfil (se ainda não existe) e devolve o perfil."""
    p = perfil(config, nome)
    if not p.principal:
        p.pasta.mkdir(parents=True, exist_ok=True)
        arquivo = p.pasta / _ARQUIVO_NOME
        if not arquivo.exists():
            arquivo.write_text(p.nome + "\n", encoding="utf-8")
    return p


def listar_perfis(config: Config) -> list[Perfil]:
    """O principal primeiro, depois os outros em ordem alfabética."""
    pasta = _pasta_dos_perfis(config)
    outros = []
    if pasta.is_dir():
        for sub in pasta.iterdir():
            if sub.is_dir():
                try:
                    outros.append(perfil(config, sub.name))
                except ValueError:  # pasta com nome estranho, criada à mão
                    continue
    outros = [p for p in outros if not p.principal]
    return [perfil(config, PRINCIPAL), *sorted(outros, key=lambda p: p.nome.casefold())]


def config_do_perfil(config: Config, p: Perfil) -> Config:
    """A configuração com a pasta de dados do perfil (banco e PGNs dele)."""
    return replace(config, pasta_dados=p.pasta)


def linhas_perfis(config: Config) -> list[str]:
    """Os perfis, com quantas partidas cada um tem e o nível da IA que aprende."""
    linhas = ["Perfis:"]
    for p in listar_perfis(config):
        banco = config_do_perfil(config, p).caminho_banco
        if banco.exists():
            with Memoria(banco) as m:
                partidas = m.total_partidas()
                nivel = aprendizado.estado_atual(m).nivel
            info = f"{partidas} partida(s), IA que aprende no nível {nivel} ({NOMES_NIVEIS[nivel]})"
        else:
            info = "nenhuma partida ainda"
        linhas.append(f"  {p.nome}: {info}")
    linhas.append("Para jogar com um perfil (ou criar um novo): --perfil NOME")
    return linhas
