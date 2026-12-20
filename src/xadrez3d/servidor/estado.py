"""O estado que a Godot desenha, em dicionários prontos para JSON.

Só leitura: tudo vem do `Controlador` e do `Jogo` de `aplicacao/`. Casas vão pelo nome
("e4"), lances em UCI, cores como "brancas"/"pretas". Nenhuma regra de xadrez fica para a
Godot: os destinos legais, o que anda no roque e a casa do rei em xeque vão prontos.
"""

from __future__ import annotations

from typing import Any

import chess

from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.controlador import Controlador
from xadrez3d.aplicacao.jogo import OPCOES_RELOGIO, Escolhas, opcoes_de_nivel
from xadrez3d.aplicacao.movimentos import movimentos_do_lance
from xadrez3d.aplicacao.progresso import Progresso, frase_da_tendencia
from xadrez3d.aplicacao.sessao import NOMES_TIPOS
from xadrez3d.config import Config
from xadrez3d.core.partida import FimDeJogo, MotivoFim
from xadrez3d.core.relogio import formatar
from xadrez3d.engine import aprendizado
from xadrez3d.engine.niveis import NOMES_NIVEIS

MENSAGENS = 20
"""Quantas falas do balão vão no estado (as mais novas)."""

PARTIDAS_NO_GRAFICO = 30
"""Quantas partidas o gráfico do progresso mostra (as mais novas)."""
MUDANCAS_MOSTRADAS = 20
LICOES_MOSTRADAS = 30

PROGRESSO_CARREGANDO: dict[str, Any] = {"carregando": True, "erro": None}

NOME_PECA = {
    chess.QUEEN: "dama",
    chess.ROOK: "torre",
    chess.BISHOP: "bispo",
    chess.KNIGHT: "cavalo",
}
PECA_DO_NOME = {nome: tipo for tipo, nome in NOME_PECA.items()}


def _casa(casa: chess.Square | None) -> str | None:
    return chess.square_name(casa) if casa is not None else None


def cor_texto(cor: chess.Color) -> str:
    return "brancas" if cor == chess.WHITE else "pretas"


def escolhas_em_dict(e: Escolhas) -> dict[str, Any]:
    return {
        "cor": cor_texto(e.cor),
        "nivel": e.nivel,
        "iniciante": e.iniciante,
        "perfil": e.perfil,
        "relogio": e.relogio,
    }


def estado_inicial(config_base: Config, escolhas: Escolhas, erro: str | None) -> dict[str, Any]:
    """A tela inicial: as escolhas atuais e as opções de cada linha."""
    return {
        "escolhas": escolhas_em_dict(escolhas),
        "perfis": [{"chave": p.chave, "nome": p.nome} for p in perfis.listar_perfis(config_base)],
        "niveis": [{"valor": v, "nome": nome} for nome, v in opcoes_de_nivel()],
        "relogios": [{"valor": v, "nome": nome} for nome, v in OPCOES_RELOGIO],
        "erro": erro,
    }


def _ultimo_lance(c: Controlador) -> dict[str, Any] | None:
    if c.ultimo is None:
        return None
    antes, lance = c.ultimo
    andam, capturada = movimentos_do_lance(antes, lance)
    return {
        "uci": lance.uci(),
        "san": antes.san(lance),
        "movimentos": [[_casa(de), _casa(para)] for de, para in andam],
        "capturada": _casa(capturada),
        "promocao": NOME_PECA.get(lance.promotion) if lance.promotion else None,
    }


def _relogios(c: Controlador) -> dict[str, Any] | None:
    tempos = c.tempos()
    if tempos is None:
        return None
    voce, ia = tempos
    return {
        # Em décimos: o estado muda 10 vezes por segundo, não a cada volta do laço.
        "jogador": round(voce, 1),
        "ia": round(ia, 1),
        "texto": f"Você {formatar(voce)}    IA {formatar(ia)}",
    }


def anuncio_do_fim(fim: FimDeJogo | None, cor_jogador: chess.Color) -> dict[str, str]:
    """O anúncio grande que aparece antes da tela de fim: título, quem venceu e o tipo
    (vitoria, derrota, empate ou encerrada), que a tela usa para a cor."""
    if fim is None:
        return {
            "titulo": "Partida encerrada",
            "subtitulo": "Você parou a partida.",
            "tipo": "encerrada",
        }
    if fim.vencedor is None:
        if fim.motivo == MotivoFim.TEMPO:
            return {
                "titulo": "Tempo esgotado!",
                "subtitulo": "Empate: quem sobrou não tem material para dar mate.",
                "tipo": "empate",
            }
        return {"titulo": "Empate", "subtitulo": f"Por {fim.motivo.value}.", "tipo": "empate"}
    titulo = "Xeque-mate!" if fim.motivo == MotivoFim.XEQUE_MATE else "Tempo esgotado!"
    if fim.vencedor == cor_jogador:
        return {"titulo": titulo, "subtitulo": "Você venceu!", "tipo": "vitoria"}
    return {"titulo": titulo, "subtitulo": "A IA venceu.", "tipo": "derrota"}


def _fim(c: Controlador) -> dict[str, Any] | None:
    if not c.encerrada:
        return None
    return {
        "anuncio": anuncio_do_fim(c.fim, c.cor_jogador),
        "descricao": c.fim.descricao() if c.fim else "Partida encerrada.",
        "resultado": c.fim.resultado if c.fim else "*",
        "analisando": c.analisando,
        "analise": c.texto_da_analise(),
        "pode_pedir_resumo": c.pode_pedir_resumo,
        "preparando_resumo": c.preparando_resumo,
        "resumo": c.resumo,
        "pode_abrir_lichess": bool(c.partida.lances),
    }


def _mensagens(c: Controlador) -> list[dict[str, Any]]:
    """As últimas falas, cada uma com `n`, a posição dela na partida (0 é a primeira): a
    tela sabe assim qual fala é nova, mesmo quando o texto se repete."""
    inicio = max(len(c.mensagens) - MENSAGENS, 0)
    return [
        {"n": inicio + i, "texto": m.texto, "tipo": m.tipo}
        for i, m in enumerate(c.mensagens[inicio:])
    ]


def estado_partida(c: Controlador) -> dict[str, Any]:
    t = c.tabuleiro
    return {
        "fen": t.fen(),
        "cor_jogador": cor_texto(c.cor_jogador),
        "ia": c.forca.descricao,
        "iniciante": c.assistente is not None,
        "versao_tabuleiro": c.versao,
        "ultimo_lance": _ultimo_lance(c),
        "xeque": _casa(c.casa_em_xeque()),
        "vez_do_jogador": c.vez_do_jogador,
        "bloqueado": c.bloqueado,
        "pensando": c.pensando,
        "situacao": c.situacao(),
        "selecionada": _casa(c.selecionada),
        "destinos": {_casa(casa): tipo for casa, tipo in c.tipos_dos_destinos().items()},
        "texto_selecao": [linha.strip() for linha in c.texto_selecao],
        "historico": c.historico,
        "abertura": c.abertura,
        "relogios": _relogios(c),
        "mensagens": _mensagens(c),
        "promocao": c.promocao is not None,
        "opcoes_promocao": list(NOME_PECA.values()),
        "aviso": c.confirmacao[1] if c.confirmacao else None,
        "fim": _fim(c),
    }


def estado_progresso(prog: Progresso, perfil: str) -> dict[str, Any]:
    """A tela de progresso da IA: as partidas do gráfico (das mais velhas às mais novas),
    a tendência, o nível da IA que aprende, as mudanças e as lições (as mais novas antes)."""
    tendencia = prog.tendencia()
    return {
        "carregando": False,
        "erro": None,
        "perfil": perfil,
        "total_partidas": len(prog.pontos),
        "partidas": [
            {
                "id": p.partida_id,
                "data": p.data[:10],
                "nivel": p.nivel,
                "aprende": p.modo == aprendizado.MODO,
                "resultado": p.resultado,
                "lances_ia": p.lances_ia,
                "erros_graves": p.erros_graves,
                "repetidos": p.erros_graves_repetidos,
                "por_100": round(p.por_100, 2),
            }
            for p in prog.pontos[-PARTIDAS_NO_GRAFICO:]
        ],
        "tendencia": (
            None
            if tendencia is None
            else {
                "antes": round(tendencia[0], 2),
                "depois": round(tendencia[1], 2),
                "frase": frase_da_tendencia(*tendencia),
            }
        ),
        "nivel_atual": prog.nivel_atual,
        "nome_nivel": NOMES_NIVEIS[prog.nivel_atual],
        "erros_guardados": prog.erros_guardados,
        "mudancas": [
            {"data": m.data[:10], "nivel": m.nivel, "motivo": m.motivo}
            for m in reversed(prog.mudancas[-MUDANCAS_MOSTRADAS:])
        ],
        "total_licoes": len(prog.licoes),
        "licoes": [
            {
                "data": licao.criada_em[:10],
                "tipo": NOMES_TIPOS.get(licao.tipo, licao.tipo),
                "texto": licao.texto,
            }
            for licao in reversed(prog.licoes[-LICOES_MOSTRADAS:])
        ],
    }
