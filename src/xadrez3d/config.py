"""Leitura da configuração do projeto (config.toml + config.local.toml opcional).

É o único lugar que lê esses arquivos. Os outros módulos recebem um `Config`
por parâmetro, sem ler a configuração por conta própria.
"""

from __future__ import annotations

import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def raiz_do_projeto() -> Path:
    """Onde ficam `config.toml`, `assets/`, `data/` e `tools/`: a raiz do repositório, ou,
    no executável do PyInstaller, a pasta do `.exe`."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


RAIZ_PROJETO = raiz_do_projeto()


@dataclass(frozen=True)
class ConfigStockfish:
    caminho: Path
    profundidade: int


@dataclass(frozen=True)
class ConfigOllama:
    modelo: str
    temperatura: float
    timeout_s: float
    host: str | None = None
    """None = endereço padrão do Ollama."""
    reservas: tuple[str, ...] = ()
    """Modelos tentados em ordem quando o principal não está instalado ou não carrega."""
    embeddings: str = ""
    """Modelo de vetores de texto da busca nas lições ("" = sem busca por significado)."""
    reservas_embeddings: tuple[str, ...] = ()

    @property
    def modelos(self) -> tuple[str, ...]:
        """O principal e as reservas, sem repetir, na ordem de tentativa."""
        return tuple(dict.fromkeys((self.modelo, *self.reservas)))

    @property
    def modelos_embeddings(self) -> tuple[str, ...]:
        """O modelo de embeddings e as reservas, sem repetir; vazio se não há busca."""
        if not self.embeddings:
            return ()
        return tuple(dict.fromkeys((self.embeddings, *self.reservas_embeddings)))


@dataclass(frozen=True)
class ConfigTutor:
    personalidade: bool = True
    temperatura_personalidade: float = 0.5
    timeout_personalidade_s: float = 10
    max_comentarios: int = 3
    erros_por_licao: int = 3
    momentos_resumo: int = 3
    similaridade_licao: float = 0.55
    """Similaridade mínima (cosseno, 0 a 1) para o resumo lembrar uma lição antiga."""


@dataclass(frozen=True)
class ConfigIniciante:
    ligado: bool = False
    """Liga tudo do modo iniciante de uma vez (também: `xadrez --iniciante`)."""
    avisos: bool = True
    """Pergunta "Tem certeza?" antes de um lance que entrega peça ou permite mate."""
    taticas: bool = True
    """Aponta garfos, cravadas, espetos e ataques descobertos durante a partida."""
    profundidade: int = 12
    """Profundidade do Stockfish durante a partida (avisos, dicas, explicações)."""
    limiar_aviso_cp: int = 200
    """Perda mínima, em centipeões, para o Stockfish avisar de um lance ruim."""


@dataclass(frozen=True)
class ConfigAnalise:
    """Perda mínima (centipeões) para cada categoria de erro."""

    imprecisao: int = 50
    erro: int = 100
    erro_grave: int = 300


@dataclass(frozen=True)
class ConfigAprendizado:
    usar_memoria: bool = True
    """Se o motor consulta a memória de erros (em qualquer nível)."""
    partidas_para_subir: int = 3
    """Quantas partidas recentes entram na taxa de erros graves que decide a subida."""
    max_graves_por_100: float = 3.0
    """Taxa máxima de erros graves por 100 lances da IA para ela subir de nível."""
    subir_ao_esgotar: bool = True
    """Sobe de nível quando os erros pedem ajuste e os ajustes do nível já estão no máximo."""
    limiar_padrao: int = 3
    """Quantos erros do mesmo padrão disparam um ajuste de parâmetros."""


@dataclass(frozen=True)
class ConfigSons:
    ligado: bool = True
    volume: float = 0.7
    """De 0 a 1."""


@dataclass(frozen=True)
class ConfigGodot:
    executavel: Path
    """O executável da Godot que abre a tela (`xadrez-godot`)."""
    projeto: Path
    """A pasta do projeto Godot (a que tem o project.godot)."""
    tela: Path | None = None
    """A tela exportada (no executável, ao lado do xadrez-godot.exe). Se o arquivo existe,
    ela abre no lugar da Godot com o projeto."""


@dataclass(frozen=True)
class Config:
    stockfish: ConfigStockfish
    ollama: ConfigOllama
    pasta_dados: Path
    analise: ConfigAnalise = ConfigAnalise()
    aprendizado: ConfigAprendizado = ConfigAprendizado()
    tutor: ConfigTutor = ConfigTutor()
    iniciante: ConfigIniciante = ConfigIniciante()
    sons: ConfigSons = ConfigSons()
    godot: ConfigGodot | None = None
    """None só em configurações montadas à mão (testes); carregar_config sempre preenche."""

    @property
    def caminho_banco(self) -> Path:
        return self.pasta_dados / "xadrez.db"

    @property
    def pasta_partidas(self) -> Path:
        return self.pasta_dados / "partidas"


def _mesclar(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Junta dois dicionários. Os valores de `extra` ganham, inclusive dentro das seções."""
    resultado = dict(base)
    for chave, valor in extra.items():
        if isinstance(valor, dict) and isinstance(resultado.get(chave), dict):
            resultado[chave] = _mesclar(resultado[chave], valor)
        else:
            resultado[chave] = valor
    return resultado


def _resolver(raiz: Path, caminho: str) -> Path:
    p = Path(caminho)
    return p if p.is_absolute() else raiz / p


def carregar_config(raiz: Path | None = None) -> Config:
    """Lê `config.toml` da raiz e aplica `config.local.toml` por cima, se ele existir."""
    raiz = raiz or RAIZ_PROJETO
    with open(raiz / "config.toml", "rb") as f:
        dados = tomllib.load(f)

    local = raiz / "config.local.toml"
    if local.exists():
        with open(local, "rb") as f:
            dados = _mesclar(dados, tomllib.load(f))

    sf, ol = dados["stockfish"], dados["ollama"]
    an, ap = dados.get("analise", {}), dados.get("aprendizado", {})
    tu = dados.get("tutor", {})
    ini = dados.get("iniciante", {})
    so = dados.get("sons", {})
    go = dados.get("godot", {})
    return Config(
        stockfish=ConfigStockfish(
            caminho=_resolver(raiz, sf["caminho"]),
            profundidade=int(sf["profundidade"]),
        ),
        ollama=ConfigOllama(
            modelo=str(ol["modelo"]),
            temperatura=float(ol["temperatura"]),
            timeout_s=float(ol["timeout_s"]),
            host=str(ol.get("host") or "") or None,
            reservas=tuple(str(m) for m in ol.get("reservas", [])),
            embeddings=str(ol.get("embeddings", "")),
            reservas_embeddings=tuple(str(m) for m in ol.get("reservas_embeddings", [])),
        ),
        pasta_dados=_resolver(raiz, dados["dados"]["pasta"]),
        analise=ConfigAnalise(**{k: int(v) for k, v in an.items()}),
        aprendizado=ConfigAprendizado(
            usar_memoria=bool(ap.get("usar_memoria", True)),
            partidas_para_subir=int(ap.get("partidas_para_subir", 3)),
            max_graves_por_100=float(ap.get("max_graves_por_100", 3.0)),
            subir_ao_esgotar=bool(ap.get("subir_ao_esgotar", True)),
            limiar_padrao=int(ap.get("limiar_padrao", 3)),
        ),
        tutor=ConfigTutor(
            personalidade=bool(tu.get("personalidade", True)),
            temperatura_personalidade=float(tu.get("temperatura_personalidade", 0.5)),
            timeout_personalidade_s=float(tu.get("timeout_personalidade_s", 10)),
            max_comentarios=int(tu.get("max_comentarios", 3)),
            erros_por_licao=int(tu.get("erros_por_licao", 3)),
            momentos_resumo=int(tu.get("momentos_resumo", 3)),
            similaridade_licao=float(tu.get("similaridade_licao", 0.55)),
        ),
        iniciante=ConfigIniciante(
            ligado=bool(ini.get("ligado", False)),
            avisos=bool(ini.get("avisos", True)),
            taticas=bool(ini.get("taticas", True)),
            profundidade=int(ini.get("profundidade", 12)),
            limiar_aviso_cp=int(ini.get("limiar_aviso_cp", 200)),
        ),
        sons=ConfigSons(
            ligado=bool(so.get("ligado", True)),
            volume=min(1.0, max(0.0, float(so.get("volume", 0.7)))),
        ),
        godot=ConfigGodot(
            executavel=_resolver(
                raiz, str(go.get("executavel", "tools/godot/Godot_v4.8-stable_win64.exe"))
            ),
            projeto=_resolver(raiz, str(go.get("projeto", "godot"))),
            tela=_resolver(raiz, str(go.get("tela", "tela/xadrez3d-tela.exe"))),
        ),
    )
