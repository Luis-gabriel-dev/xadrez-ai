"""Partida no terminal contra a IA."""

from __future__ import annotations

import argparse
import random
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path

import chess

from xadrez3d.analysis.avaliador import Avaliador
from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.assistente import Assistente, avaliador_do_iniciante
from xadrez3d.aplicacao.exportar import exportar, linhas_partidas, url_da_partida
from xadrez3d.aplicacao.modelos import embeddings_da_config, linhas_bancada, linhas_modelos
from xadrez3d.aplicacao.perfis import linhas_perfis
from xadrez3d.aplicacao.progresso import linhas_progresso
from xadrez3d.aplicacao.sessao import Forca, Sessao, tutor_da_config
from xadrez3d.config import Config, carregar_config
from xadrez3d.core.aberturas import nome_da_abertura
from xadrez3d.core.partida import FimDeJogo, LanceIlegal, Partida
from xadrez3d.core.relogio import ControleDeTempo, Relogio, formatar
from xadrez3d.engine.motor import FonteDeErros, escolher_lance
from xadrez3d.engine.niveis import NIVEIS, NOMES_NIVEIS, ParametrosForca
from xadrez3d.engine.tempo import com_relogio
from xadrez3d.memory.banco import Memoria
from xadrez3d.tutor import glossario
from xadrez3d.ui_terminal.desenho import desenhar_tabuleiro
from xadrez3d.ui_terminal.entrada import (
    COMANDOS,
    Comando,
    EntradaInvalida,
    casa_digitada,
    interpretar,
)

Entrada = Callable[[str], str]
Saida = Callable[[str], None]
abrir_navegador: Callable[[str], object] = webbrowser.open
"""Abre a URL no navegador (trocado nos testes)."""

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
        assistente: Assistente | None = None,
        ascii: bool = False,
        fen: str | None = None,
        nome_jogador: str = "Jogador",
        relogio: Relogio | None = None,
    ) -> None:
        """`comentar_*`: falas da IA (personalidade). `resumir`: resumo pós-partida, oferecido
        depois da análise; devolve None se a partida não foi analisada. `assistente`: liga
        o modo iniciante (destinos, avisos, dicas, táticas, explicações). `nome_jogador`:
        como o jogador aparece no PGN (o nome do perfil). `relogio`: partida com tempo; o
        tempo do jogador conta enquanto ele digita."""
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
        self.assistente = assistente
        self.ascii = ascii
        self.selecionada: chess.Square | None = None
        """Peça escolhida no modo iniciante (digitando a casa dela)."""
        self.relogio = relogio

        nome_ia = forca.descricao
        self.partida = Partida(
            fen,
            brancas=nome_jogador if cor_jogador == chess.WHITE else nome_ia,
            pretas=nome_ia if cor_jogador == chess.WHITE else nome_jogador,
            cabecalhos={
                "NivelIA": str(forca.nivel),
                "ModoIA": forca.modo,
                "CorIA": _nome_cor(not cor_jogador),
                **({"TimeControl": relogio.controle.pgn} if relogio else {}),
            },
        )
        self.caminho_pgn: Path | None = None
        self._abertura = nome_da_abertura(self.partida.tabuleiro)
        """O último nome de abertura mostrado (só aparece de novo quando muda)."""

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
        abertura = nome_da_abertura(t)
        if abertura and abertura != self._abertura:
            self.saida(f"Abertura: {abertura}.")
        self._abertura = abertura

    def _ajuda(self) -> None:
        self.saida("Digite um lance em SAN (e4, Nf3, O-O, exd5, e8=Q) ou UCI (e2e4, g1f3).")
        if self.assistente:
            self.saida(
                "Modo iniciante: digite a casa de uma peça sua (ex.: e2) para ver para onde ela "
                "pode ir; depois, a casa de destino."
            )
        for nome, descricao in COMANDOS.items():
            self.saida(f"  {nome:<12} {descricao}")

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

    # ------------------------------------------------------------------ relógio

    def _tempo_acabou(self) -> bool:
        """Se o tempo de alguém zerou, encerra a partida por tempo e devolve True."""
        if self.relogio is None or self.partida.terminou:
            return False
        cor = self.relogio.estourou()
        if cor is None:
            return False
        self.partida.encerrar_por_tempo(cor)
        self.relogio.parar()
        return True

    def _texto_relogio(self) -> str:
        if self.relogio is None:
            return ""
        voce = formatar(self.relogio.restante(self.cor_jogador))
        ia = formatar(self.relogio.restante(not self.cor_jogador))
        return f" [você {voce} · IA {ia}]"

    def _vez_da_ia(self) -> None:
        self.saida("IA pensando...")
        antes = self.partida.tabuleiro
        params = self.forca.parametros
        if self.relogio is not None:
            cor_ia = not self.cor_jogador
            params = com_relogio(
                params, self.relogio.restante(cor_ia), self.relogio.controle.incremento_s
            )
        lance = self.escolher(antes, params, self.rng, self.memoria)
        if self._tempo_acabou():
            return
        san = self.partida.fazer_lance(lance)
        if self.relogio is not None:
            self.relogio.apertar()
        self.saida(f"IA jogou {san}")
        if self.comentar_lance_ia:
            self._fala_da_ia(self.comentar_lance_ia(antes, lance))
        if self.assistente:
            for linha in self.assistente.taticas(antes, lance, self.cor_jogador):
                self.saida(linha)

    def _jogar(self, lance: chess.Move) -> bool:
        """Joga o lance do jogador. No modo iniciante, pede confirmação se ele for perigoso
        e aponta as táticas que ele criou. Devolve False se o jogador quer sair."""
        antes = self.partida.tabuleiro
        if self.assistente:
            aviso = self.assistente.aviso(antes, lance)
            if aviso:
                self.saida(aviso)
                try:
                    resposta = self.entrada("Jogar mesmo assim? [s/N]: ")
                except (EOFError, KeyboardInterrupt):
                    self.saida("")
                    return False
                if resposta.strip().lower() not in ("s", "sim"):
                    self.saida("Lance cancelado. Escolha outro (ou digite 'dica').")
                    return True
        if self._tempo_acabou():  # o tempo zerou enquanto ele pensava: o lance não vale
            return True
        try:
            self.partida.fazer_lance(lance)
        except LanceIlegal as e:  # não deveria acontecer: a entrada já valida
            self.saida(f"Lance ilegal: {e}")
            return True
        if self.relogio is not None:
            self.relogio.apertar()
        self.selecionada = None
        if self.assistente:
            for linha in self.assistente.taticas(antes, lance, self.cor_jogador):
                self.saida(linha)
        return True

    def _casa_no_modo_iniciante(self, casa: chess.Square) -> bool | None:
        """Trata uma casa digitada no modo iniciante: escolhe a peça ou joga para o destino.

        None: a casa não é uma escolha (segue como lance, ex.: 'e4' de peão). Senão, o
        retorno de `_jogar` (ou True se só mostrou os destinos)."""
        assert self.assistente is not None
        t = self.partida.tabuleiro
        peca = t.piece_at(casa)
        if peca is not None and peca.color == self.cor_jogador:
            self.selecionada = casa
            for linha in self.assistente.destinos(t, casa):
                self.saida(linha)
            return True
        if self.selecionada is None:
            return None
        lance = self.assistente.lance_escolhido(t, self.selecionada, casa)
        if lance is None:
            self.saida(
                f"A peça de {chess.square_name(self.selecionada)} não pode ir para "
                f"{chess.square_name(casa)}. Digite um dos destinos, outra peça sua ou um lance."
            )
            return True
        return self._jogar(lance)

    def _glossario(self, termo: str) -> None:
        if not termo:
            self.saida(f"Termos: {glossario.lista_de_termos()}.")
            self.saida("Digite 'glossario' e o termo (ex.: glossario roque).")
            return
        verbete = glossario.buscar(termo)
        if verbete is None:
            self.saida(f"Não conheço '{termo}'. Termos: {glossario.lista_de_termos()}.")
            return
        linhas = glossario.linhas_verbete(verbete)
        self.saida(linhas[0])
        exemplo = chess.Board(verbete.fen)
        self.saida(desenhar_tabuleiro(exemplo, exemplo.turn, ascii=self.ascii))
        for linha in linhas[1:]:
            self.saida(linha)

    def _comando_iniciante(self, nome: str) -> None:
        if self.assistente is None:
            self.saida("Esse comando é do modo iniciante: rode o jogo com 'xadrez --iniciante'.")
            return
        t = self.partida.tabuleiro
        if nome == "dica":
            linhas = self.assistente.dica(t)
        else:
            linhas = self.assistente.explicar_lance_ia(t, not self.cor_jogador)
        for linha in linhas:
            self.saida(linha)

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
            texto = self.entrada(
                f"Seu lance ({_nome_cor(self.cor_jogador)}){self._texto_relogio()}: "
            )
        except (EOFError, KeyboardInterrupt):
            self.saida("")
            return False
        casa = casa_digitada(texto) if self.assistente else None
        if casa is not None:
            tratado = self._casa_no_modo_iniciante(casa)
            if tratado is not None:
                return tratado
        try:
            resultado = interpretar(self.partida.tabuleiro, texto)
        except EntradaInvalida as e:
            self.saida(str(e))
            return True

        if isinstance(resultado, Comando):
            if resultado.nome == "sair":
                return False
            if resultado.nome == "desfazer":
                self.selecionada = None
                self._desfazer()  # o laço redesenha o tabuleiro porque o histórico mudou
            elif resultado.nome in ("dica", "explicar"):
                self._comando_iniciante(resultado.nome)
            elif resultado.nome == "glossario":
                self._glossario(resultado.argumento)
            elif resultado.nome == "lances":
                self._listar_lances()
            elif resultado.nome == "ajuda":
                self._ajuda()
            elif resultado.nome == "estatisticas":
                linhas = self.estatisticas() if self.estatisticas else ["Sem memória ligada."]
                for linha in linhas:
                    self.saida(linha)
            return True

        return self._jogar(resultado)

    # ------------------------------------------------------------------ laço

    def rodar(self) -> FimDeJogo | None:
        """Joga até o fim ou até o jogador sair. Salva o PGN e devolve como terminou."""
        self.saida(
            f"Você joga de {_nome_cor(self.cor_jogador)} contra a {self.forca.descricao}. "
            "Digite 'ajuda' para ver os comandos."
        )
        if self.comentar_inicio:
            self._fala_da_ia(self.comentar_inicio())
        if self.relogio is not None:
            controle = self.relogio.controle.descricao
            self.saida(f"Relógio: {controle} (minutos + segundos por lance).")
            self.relogio.iniciar(self.partida.vez)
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
            self._tempo_acabou()  # o tempo pode ter zerado enquanto ele usava um comando
            precisa_mostrar = len(self.partida.lances) != antes

        if self.relogio is not None:
            self.relogio.parar()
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
        "--progresso",
        action="store_true",
        help="progresso da IA: gráfico dos erros graves, mudanças de nível e lições; e sai",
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
    parser.add_argument(
        "--iniciante",
        action="store_true",
        help="modo iniciante: destinos das peças, avisos, dicas, táticas e explicações",
    )
    parser.add_argument(
        "--perfil",
        metavar="NOME",
        help="joga com o perfil NOME (criado se não existir): memória, nível e partidas "
        "separados por pessoa",
    )
    parser.add_argument("--perfis", action="store_true", help="lista os perfis e sai")
    parser.add_argument(
        "--relogio",
        metavar="MIN+SEG",
        help="partida com relógio: minutos para cada um + segundos ganhos por lance (ex.: 10+5)",
    )
    parser.add_argument(
        "--licoes",
        metavar="TEXTO",
        help="busca as lições da IA parecidas com TEXTO (pelo significado, com o modelo de "
        "embeddings do Ollama; sem ele, pelas palavras) e sai",
    )
    parser.add_argument("--partidas", action="store_true", help="lista as partidas gravadas e sai")
    parser.add_argument(
        "--exportar",
        metavar="ARQUIVO.pgn",
        help="grava as partidas (ou só a de --partida N) num arquivo PGN e sai",
    )
    parser.add_argument("--partida", type=int, metavar="N", help="a partida de --exportar")
    parser.add_argument(
        "--lichess",
        nargs="?",
        type=int,
        const=0,
        metavar="N",
        help="abre a análise da última partida (ou da N) no Lichess, no navegador, e sai; "
        "vão só os lances",
    )
    parser.add_argument(
        "--exemplo",
        metavar="TERMO",
        help="começa da posição de exemplo de um termo do glossário (ex.: roque), no modo "
        "iniciante",
    )
    args = parser.parse_args(argv)
    nivel_arg = _ler_nivel(args.nivel) if args.nivel else False
    if args.nivel and nivel_arg is False:
        parser.error("--nivel deve ser de 1 a 5, ou A")
    controle = None
    if args.relogio:
        try:
            controle = ControleDeTempo.ler(args.relogio)
        except ValueError as e:
            parser.error(f"--relogio: {e}")
    verbete = None
    if args.exemplo:
        verbete = glossario.buscar(args.exemplo)
        if verbete is None:
            parser.error(
                f"--exemplo: não conheço '{args.exemplo}'. Termos: {glossario.lista_de_termos()}"
            )

    # No Windows, a saída redirecionada pode não ser UTF-8; evita erro com as peças Unicode.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    config = carregar_config()
    if args.perfis:
        for linha in linhas_perfis(config):
            print(linha)
        return
    try:
        novo = bool(args.perfil) and not perfis.existe(config, args.perfil)
        perfil = perfis.criar_perfil(config, args.perfil or perfis.PRINCIPAL)
    except ValueError as e:
        parser.error(f"--perfil: {e}")
    if not perfil.principal:
        print(f"Perfil novo: {perfil.nome}." if novo else f"Perfil: {perfil.nome}.")
    config = perfis.config_do_perfil(config, perfil)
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
        sessao = Sessao(
            config,
            memoria,
            tutor=tutor_da_config(config, args.modelo),
            embeddings=embeddings_da_config(config),
        )
        if args.licoes is not None:
            for linha in sessao.linhas_busca_licoes(args.licoes):
                print(linha)
            return
        if args.partidas:
            for linha in linhas_partidas(memoria):
                print(linha)
            return
        if args.exportar:
            try:
                n = exportar(memoria, Path(args.exportar), args.partida)
            except ValueError as e:
                print(f"Nada exportado: {e}.")
                return
            print(f"{n} partida(s) exportada(s) para {Path(args.exportar).resolve()}")
            return
        if args.lichess is not None:
            try:
                url, completa = url_da_partida(memoria, args.lichess or None)
            except ValueError as e:
                print(f"Não deu para abrir no Lichess: {e}.")
                return
            if not completa:
                print("A partida é longa demais para o endereço: vão só os primeiros lances.")
            print(f"Abrindo no navegador: {url}")
            abrir_navegador(url)
            return
        if args.progresso:
            for linha in linhas_progresso(memoria, ascii=args.ascii):
                print(linha)
            return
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
            if verbete is not None:  # no exemplo, o jogador faz a jogada: joga com quem tem a vez
                cor = chess.Board(verbete.fen).turn
            elif args.cor:
                cor = chess.WHITE if args.cor == "brancas" else chess.BLACK
            else:
                cor = _perguntar_cor(input, print)
        except (EOFError, KeyboardInterrupt):
            print()
            return

        iniciante = args.iniciante or verbete is not None or config.iniciante.ligado
        avaliador = _avaliador_do_iniciante(config) if iniciante else None
        assistente = (
            Assistente(avaliador, sessao.tutor, config.iniciante, memoria) if avaliador else None
        )
        if verbete is not None:
            for linha in glossario.linhas_verbete(verbete)[:-1]:
                print(linha)
            print()

        forca = sessao.forca(nivel)
        personalidade = sessao.personalidade()
        try:
            JogoTerminal(
                forca=forca,
                cor_jogador=cor,
                pasta_partidas=config.pasta_partidas,
                entrada=input,
                memoria=sessao.memoria_para_motor,
                ao_terminar=lambda p: sessao.ao_terminar(p, forca, not cor),
                estatisticas=sessao.linhas_estatisticas,
                comentar_inicio=(
                    (lambda: personalidade.inicio(forca.descricao)) if personalidade else None
                ),
                comentar_lance_ia=personalidade.depois_do_lance_da_ia if personalidade else None,
                resumir=lambda: (
                    sessao.linhas_resumo(sessao.ultima_partida_id)
                    if sessao.ultima_partida_id
                    else None
                ),
                assistente=assistente,
                ascii=args.ascii,
                fen=verbete.fen if verbete else None,
                nome_jogador=perfil.nome_no_pgn,
                relogio=Relogio(controle) if controle else None,
            ).rodar()
        finally:
            fechar = getattr(avaliador, "fechar", None)
            if fechar:
                fechar()
        if assistente:
            assistente.ligar_dicas(sessao.ultima_partida_id)


def _avaliador_do_iniciante(config: Config) -> Avaliador:
    avaliador, aviso = avaliador_do_iniciante(config)
    if aviso:
        print(aviso)
    return avaliador


if __name__ == "__main__":
    main()
