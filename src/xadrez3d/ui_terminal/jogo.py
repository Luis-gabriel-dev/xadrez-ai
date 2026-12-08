"""Partida no terminal contra a IA."""

from __future__ import annotations

import argparse
import random
import sys
from collections.abc import Callable
from pathlib import Path

import chess

from xadrez3d.config import carregar_config
from xadrez3d.core.partida import FimDeJogo, LanceIlegal, Partida
from xadrez3d.engine.motor import FonteDeErros, escolher_lance
from xadrez3d.engine.niveis import NIVEIS, NOMES_NIVEIS, ParametrosForca
from xadrez3d.memory.banco import Memoria
from xadrez3d.ui_terminal.desenho import desenhar_tabuleiro
from xadrez3d.ui_terminal.entrada import COMANDOS, Comando, EntradaInvalida, interpretar
from xadrez3d.ui_terminal.modelos import linhas_bancada, linhas_modelos
from xadrez3d.ui_terminal.sessao import Forca, Sessao, tutor_da_config

Entrada = Callable[[str], str]
Saida = Callable[[str], None]
EscolherLance = Callable[
    [chess.Board, ParametrosForca, random.Random, FonteDeErros | None], chess.Move
]
AoTerminar = Callable[[Partida], list[str]]
ComentarLance = Callable[[chess.Board, chess.Move], str | None]


def _nome_cor(cor: chess.Color) -> str:
    return "brancas" if cor == chess.WHITE else "pretas"


class JogoTerminal:
    """Laço de uma partida. Entrada, saída e motor são injetáveis para os testes."""

    def __init__(
        self,
        *,
        forca: Forca,
        cor_jogador: chess.Color,
        pasta_partidas: Path,
        entrada: Entrada = input,
        saida: Saida = print,
        rng: random.Random | None = None,
        escolher: EscolherLance = escolher_lance,
        memoria: FonteDeErros | None = None,
        ao_terminar: AoTerminar | None = None,
        estatisticas: Callable[[], list[str]] | None = None,
        comentar_inicio: Callable[[], str | None] | None = None,
        comentar_lance_ia: ComentarLance | None = None,
        resumir: Callable[[], list[str] | None] | None = None,
        ascii: bool = False,
        fen: str | None = None,
    ) -> None:
        """`comentar_*`: falas da IA (personalidade). `resumir`: resumo pós-partida, oferecido
        depois da análise; devolve None se a partida não foi analisada."""
        self.forca = forca
        self.cor_jogador = cor_jogador
        self.pasta_partidas = pasta_partidas
        self.entrada = entrada
        self.saida = saida
        self.rng = rng or random.Random()
        self.escolher = escolher
        self.memoria = memoria
        self.ao_terminar = ao_terminar
        self.estatisticas = estatisticas
        self.comentar_inicio = comentar_inicio
        self.comentar_lance_ia = comentar_lance_ia
        self.resumir = resumir
        self.ascii = ascii

        nome_ia = forca.descricao
        self.partida = Partida(
            fen,
            brancas="Jogador" if cor_jogador == chess.WHITE else nome_ia,
            pretas=nome_ia if cor_jogador == chess.WHITE else "Jogador",
            cabecalhos={
                "NivelIA": str(forca.nivel),
                "ModoIA": forca.modo,
                "CorIA": _nome_cor(not cor_jogador),
            },
        )
        self.caminho_pgn: Path | None = None

    # ------------------------------------------------------------------ exibição

    def _mostrar(self) -> None:
        t = self.partida.tabuleiro
        self.saida("")
        self.saida(desenhar_tabuleiro(t, self.cor_jogador, ascii=self.ascii))
        if t.move_stack:
            ultimo = t.pop()
            self.saida(f"Último lance: {t.san(ultimo)}")
            t.push(ultimo)
        if t.is_check():
            self.saida("Xeque!")

    def _ajuda(self) -> None:
        self.saida("Digite um lance em SAN (e4, Nf3, O-O, exd5, e8=Q) ou UCI (e2e4, g1f3).")
        for nome, descricao in COMANDOS.items():
            self.saida(f"  {nome:<9} {descricao}")

    def _listar_lances(self) -> None:
        t = self.partida.tabuleiro
        sans = sorted(t.san(m) for m in t.legal_moves)
        self.saida(f"Lances legais ({len(sans)}): " + ", ".join(sans))

    # ------------------------------------------------------------------ ações

    def _desfazer(self) -> None:
        """Volta até o jogador ter a vez de novo, desfazendo o lance dele e a resposta da IA."""
        jogador_comecou = self.partida.tabuleiro.root().turn == self.cor_jogador
        minimo = 1 if jogador_comecou else 2  # se a IA começou, o 1º lance é dela
        if len(self.partida.lances) < minimo:
            self.saida("Não há lance seu para desfazer.")
            return
        self.partida.desfazer()
        while self.partida.vez != self.cor_jogador:
            self.partida.desfazer()
        self.saida("Lance desfeito.")

    def _fala_da_ia(self, texto: str | None) -> None:
        if texto:
            self.saida(f'IA: "{texto}"')

    def _vez_da_ia(self) -> None:
        self.saida("IA pensando...")
        antes = self.partida.tabuleiro
        lance = self.escolher(antes, self.forca.parametros, self.rng, self.memoria)
        san = self.partida.fazer_lance(lance)
        self.saida(f"IA jogou {san}")
        if self.comentar_lance_ia:
            self._fala_da_ia(self.comentar_lance_ia(antes, lance))

    def _oferecer_resumo(self) -> None:
        try:
            texto = self.entrada("Quer ver o resumo da partida explicado? [S/n]: ")
        except (EOFError, KeyboardInterrupt):
            self.saida("")
            return
        if texto.strip().lower() not in ("", "s", "sim"):
            return
        self.saida("Preparando o resumo...")
        linhas = self.resumir() if self.resumir else None
        for linha in linhas or ["Sem resumo: a partida não foi analisada."]:
            self.saida(linha)

    def _vez_do_jogador(self) -> bool:
        """Lê e executa uma entrada. Devolve False se o jogador quer sair."""
        try:
            texto = self.entrada(f"Seu lance ({_nome_cor(self.cor_jogador)}): ")
        except (EOFError, KeyboardInterrupt):
            self.saida("")
            return False
        try:
            resultado = interpretar(self.partida.tabuleiro, texto)
        except EntradaInvalida as e:
            self.saida(str(e))
            return True

        if isinstance(resultado, Comando):
            if resultado.nome == "sair":
                return False
            if resultado.nome == "desfazer":
                self._desfazer()  # o laço redesenha o tabuleiro porque o histórico mudou
            elif resultado.nome == "lances":
                self._listar_lances()
            elif resultado.nome == "ajuda":
                self._ajuda()
            elif resultado.nome == "estatisticas":
                linhas = self.estatisticas() if self.estatisticas else ["Sem memória ligada."]
                for linha in linhas:
                    self.saida(linha)
            return True

        try:
            self.partida.fazer_lance(resultado)
        except LanceIlegal as e:  # não deveria acontecer: interpretar já valida
            self.saida(f"Lance ilegal: {e}")
        return True

    # ------------------------------------------------------------------ laço

    def rodar(self) -> FimDeJogo | None:
        """Joga até o fim ou até o jogador sair. Salva o PGN e devolve como terminou."""
        self.saida(
            f"Você joga de {_nome_cor(self.cor_jogador)} contra a {self.forca.descricao}. "
            "Digite 'ajuda' para ver os comandos."
        )
        if self.comentar_inicio:
            self._fala_da_ia(self.comentar_inicio())
        precisa_mostrar = True
        while not self.partida.terminou:
            if self.partida.vez != self.cor_jogador:
                try:
                    self._vez_da_ia()
                except KeyboardInterrupt:  # Ctrl+C enquanto a IA pensa: encerra e salva
                    self.saida("")
                    self.saida("Partida encerrada pelo jogador.")
                    break
                precisa_mostrar = True
                continue
            if precisa_mostrar:
                self._mostrar()
            antes = len(self.partida.lances)
            if not self._vez_do_jogador():
                self.saida("Partida encerrada pelo jogador.")
                break
            precisa_mostrar = len(self.partida.lances) != antes

        fim = self.partida.fim()
        if fim is not None:
            self._mostrar()
            self.saida(fim.descricao())
        if self.partida.lances:
            self.caminho_pgn = self.partida.salvar_pgn(self.pasta_partidas)
            self.saida(f"Partida salva em {self.caminho_pgn}")
            if self.ao_terminar:
                self.saida("Analisando a partida com o Stockfish...")
                linhas = self.ao_terminar(self.partida)
                for linha in linhas:
                    self.saida(linha)
                if linhas and self.resumir:
                    self._oferecer_resumo()
        return fim


# ---------------------------------------------------------------------- linha de comando


def _ler_nivel(texto: str) -> int | None | bool:
    """'1'..'5' -> nível; 'a' -> None (IA que aprende); inválido -> False."""
    texto = texto.strip().lower()
    if texto in ("a", "aprende"):
        return None
    if texto.isdigit() and int(texto) in NIVEIS:
        return int(texto)
    return False


def _perguntar_nivel(entrada: Entrada, saida: Saida) -> int | None:
    saida("Níveis: " + ", ".join(f"{n} {NOMES_NIVEIS[n]}" for n in sorted(NIVEIS)))
    saida("Ou A: IA que aprende (começa fraca e sobe de nível com o tempo).")
    while True:
        nivel = _ler_nivel(entrada("Escolha o nível da IA [1-5 ou A]: "))
        if nivel is not False:
            return nivel
        saida("Digite um número de 1 a 5, ou A.")


def _perguntar_cor(entrada: Entrada, saida: Saida) -> chess.Color:
    while True:
        texto = entrada("Você quer jogar de brancas ou pretas? [b/p]: ").strip().lower()
        if texto in ("b", "brancas", "branco", "w"):
            return chess.WHITE
        if texto in ("p", "pretas", "preto"):
            return chess.BLACK
        saida("Digite b (brancas) ou p (pretas).")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Xadrez no terminal contra a IA.")
    parser.add_argument("--nivel", help="nível da IA: 1 a 5, ou A para a IA que aprende")
    parser.add_argument("--cor", choices=["brancas", "pretas"], help="sua cor")
    parser.add_argument("--ascii", action="store_true", help="peças em letras em vez de Unicode")
    parser.add_argument(
        "--estatisticas", action="store_true", help="mostra os erros da IA por partida e sai"
    )
    parser.add_argument(
        "--resumo",
        nargs="?",
        type=int,
        const=0,
        metavar="N",
        help="resumo explicado da última partida analisada (ou da partida N) e sai",
    )
    parser.add_argument(
        "--modelo", metavar="NOME", help="modelo do Ollama para o tutor, só nesta execução"
    )
    parser.add_argument(
        "--modelos", action="store_true", help="lista os modelos instalados no Ollama e sai"
    )
    parser.add_argument(
        "--testar-modelos",
        nargs="*",
        metavar="NOME",
        help="compara modelos do tutor com casos fixos e sai (sem nomes: os da configuração)",
    )
    args = parser.parse_args(argv)
    nivel_arg = _ler_nivel(args.nivel) if args.nivel else False
    if args.nivel and nivel_arg is False:
        parser.error("--nivel deve ser de 1 a 5, ou A")

    # No Windows, a saída redirecionada pode não ser UTF-8; evita erro com as peças Unicode.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    config = carregar_config()
    if args.modelos:
        for linha in linhas_modelos(config):
            print(linha)
        return
    if args.testar_modelos is not None:
        nomes = args.testar_modelos or ([args.modelo] if args.modelo else [])
        for linha in linhas_bancada(config, nomes):
            print(linha)
        return

    with Memoria(config.caminho_banco) as memoria:
        sessao = Sessao(config, memoria, tutor=tutor_da_config(config, args.modelo))
        if args.estatisticas:
            for linha in sessao.linhas_estatisticas():
                print(linha)
            return
        if args.resumo is not None:
            print("Preparando o resumo...")
            for linha in sessao.linhas_resumo(args.resumo or None):
                print(linha)
            return

        sessao.aquecer_tutor()  # o modelo carrega enquanto o jogador escolhe nível e cor
        try:
            nivel = nivel_arg if args.nivel else _perguntar_nivel(input, print)
            if args.cor:
                cor = chess.WHITE if args.cor == "brancas" else chess.BLACK
            else:
                cor = _perguntar_cor(input, print)
        except (EOFError, KeyboardInterrupt):
            print()
            return

        forca = sessao.forca(nivel)
        personalidade = sessao.personalidade()
        JogoTerminal(
            forca=forca,
            cor_jogador=cor,
            pasta_partidas=config.pasta_partidas,
            memoria=sessao.memoria_para_motor,
            ao_terminar=lambda p: sessao.ao_terminar(p, forca, not cor),
            estatisticas=sessao.linhas_estatisticas,
            comentar_inicio=(
                (lambda: personalidade.inicio(forca.descricao)) if personalidade else None
            ),
            comentar_lance_ia=personalidade.depois_do_lance_da_ia if personalidade else None,
            resumir=lambda: (
                sessao.linhas_resumo(sessao.ultima_partida_id) if sessao.ultima_partida_id else None
            ),
            ascii=args.ascii,
        ).rodar()


if __name__ == "__main__":
    main()
