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
from xadrez3d.aplicacao.replay import (
    INCOMPLETA,
    TEXTO_DO_DESFECHO,
    ItemReplay,
    Replay,
)
from xadrez3d.aplicacao.sessao import NOMES_TIPOS
from xadrez3d.aplicacao.sons import som_do_lance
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
CARREGANDO: dict[str, Any] = {"carregando": True, "erro": None}
"""A lista de replays ou um replay sendo lido do banco."""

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
    return lance_em_dict(*c.ultimo)


def lance_em_dict(antes: chess.Board, lance: chess.Move) -> dict[str, Any]:
    """O lance como a Godot anima: as peças que andam, a capturada e a promoção."""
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


# ---------------------------------------------------------------------- replays


def data_curta(iso: str) -> str:
    """A data ISO curta: 2026-12-19T14:32:05 vira 19/12/2026 14:32 (sem a hora, se não veio)."""
    dia, _, hora = iso.partition("T")
    partes = dia.split("-")
    if len(partes) != 3:
        return iso
    texto = f"{partes[2]}/{partes[1]}/{partes[0]}"
    return f"{texto} {hora[:5]}" if hora else texto


def descricao_da_ia(nivel: int | None, modo: str) -> str:
    if nivel is None:
        return "IA"
    if modo == aprendizado.MODO:
        return f"IA que aprende (nível {nivel})"
    nome = NOMES_NIVEIS.get(nivel)
    return f"IA nível {nivel} ({nome})" if nome else f"IA nível {nivel}"


def titulo_do_replay(desfecho: str, motivo: str) -> str:
    """O título do replay: Você venceu por xeque-mate, A IA venceu no tempo, Empate..."""
    texto = TEXTO_DO_DESFECHO[desfecho]
    if desfecho == INCOMPLETA or not motivo:
        return texto
    if motivo == "tempo":
        return f"{texto} no tempo"
    return f"{texto} por {motivo}"


def _item_replay(item: ItemReplay) -> dict[str, Any]:
    return {
        "id": item.id,
        "data": data_curta(item.data),
        "desfecho": item.desfecho,
        "texto": TEXTO_DO_DESFECHO[item.desfecho],
        "cor_jogador": cor_texto(item.cor_jogador),
        "ia": descricao_da_ia(item.nivel, item.modo),
        "lances": item.lances,
        "abertura": item.abertura or "",
        "favorita": item.favorita,
    }


def estado_replays(itens: list[ItemReplay], perfil: str) -> dict[str, Any]:
    """A lista de replays do perfil: as favoritas antes, depois as mais novas."""
    return {
        "carregando": False,
        "erro": None,
        "perfil": perfil,
        "itens": [_item_replay(i) for i in itens],
    }


def _quadro(
    tabuleiro: chess.Board, antes: chess.Board | None, lance: chess.Move | None
) -> dict[str, Any]:
    xeque = tabuleiro.king(tabuleiro.turn) if tabuleiro.is_check() else None
    return {
        "fen": tabuleiro.fen(),
        "ultimo_lance": lance_em_dict(antes, lance) if antes and lance else None,
        "xeque": _casa(xeque),
        "som": som_do_lance(antes, lance) if antes and lance else None,
    }


def estado_replay(replay: Replay, origem: str) -> dict[str, Any]:
    """Um replay inteiro, de uma vez: a tela anda pelos `quadros` sem falar com o servidor.
    `origem`: "lista" (a lista de replays) ou "fim" (a tela de fim da partida)."""
    detalhes = [
        data_curta(replay.data),
        f"Você de {cor_texto(replay.cor_jogador)}",
        descricao_da_ia(replay.nivel, replay.modo),
    ]
    return {
        "carregando": False,
        "erro": None,
        "origem": origem,
        "id": replay.partida_id,
        "favorita": replay.favorita,
        "titulo": titulo_do_replay(replay.desfecho, replay.motivo),
        "desfecho": replay.desfecho,
        "detalhes": " · ".join(d for d in detalhes if d),
        "abertura": replay.abertura or "",
        "cor_jogador": cor_texto(replay.cor_jogador),
        "historico": replay.historico(),
        "quadros": [_quadro(q.tabuleiro, q.antes, q.lance) for q in replay.quadros()],
    }
