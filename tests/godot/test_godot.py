"""A tela Godot (pasta godot/): os testes em GDScript e a cena principal jogando com o servidor.

Rodam a Godot sem janela (--headless). Precisam do executável em tools/godot, que fica fora
do git; sem ele, são pulados."""

import asyncio
import subprocess

import pytest

from xadrez3d.config import RAIZ_PROJETO, ConfigGodot, ConfigSons
from xadrez3d.servidor.abrir_godot import comando_da_godot
from xadrez3d.servidor.abrir_godot import rodar as rodar_xadrez_godot
from xadrez3d.servidor.rede import servir

from ..servidor.test_rede import criar_servidor

GODOT = RAIZ_PROJETO / "tools" / "godot" / "Godot_v4.8-stable_win64_console.exe"
PROJETO = RAIZ_PROJETO / "godot"

pytestmark = [
    pytest.mark.godot,
    pytest.mark.skipif(not GODOT.exists(), reason=f"Godot não encontrada em {GODOT}"),
]


def comando_godot(*argumentos: str) -> list[str]:
    return [str(GODOT), "--headless", "--path", str(PROJETO), *argumentos]


def rodar(*argumentos: str, tempo_s: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run(
        comando_godot(*argumentos),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=tempo_s,
    )


@pytest.fixture(scope="module")
def importado():
    """Importa o projeto uma vez: registra as classes (class_name) no cache .godot/."""
    r = rodar("--import", tempo_s=300)
    assert r.returncode == 0, r.stdout + r.stderr


def test_testes_em_gdscript(importado):
    r = rodar("--script", "res://testes/testes_unidade.gd")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "0 falha(s)" in r.stdout
    assert "SCRIPT ERROR" not in r.stdout + r.stderr


def test_animacoes_quadro_a_quadro(importado):
    """En passant, roque, promoção e captura na fila, um cavalo pulando e uma interrupção."""
    r = rodar("--script", "res://testes/teste_animacoes.gd")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "OK: animações" in r.stdout
    assert "0 falha(s)" in r.stdout
    assert "SCRIPT ERROR" not in r.stdout + r.stderr


def test_cena_principal_joga_com_o_servidor(importado, tmp_path):
    """Jogar, 1. e4 e5 pelo raio da câmera, Encerrar, a tela de fim, o replay dela, Nova
    partida e o replay pela lista."""
    servidor = criar_servidor(tmp_path, "e7e5")

    async def roteiro():
        porta = asyncio.get_running_loop().create_future()
        tarefa = asyncio.create_task(servir(servidor, ao_abrir=porta.set_result))
        p = await porta
        processo = await asyncio.create_subprocess_exec(
            *comando_godot("--script", "res://testes/teste_conexao.gd", "--", "--porta", str(p)),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        saida, erros = await asyncio.wait_for(processo.communicate(), 90)
        await asyncio.wait_for(tarefa, 5)  # o "sair" da Godot encerra o servidor
        texto = saida.decode("utf-8", "replace") + erros.decode("utf-8", "replace")
        return processo.returncode, texto

    try:
        codigo, texto = asyncio.run(roteiro())
    finally:
        servidor.jogo.fechar()
    assert codigo == 0, texto
    assert "OK: 1. e4 e5 na cena" in texto
    assert "OK: fim:" in texto
    assert "OK: replay da partida" in texto
    assert "OK: nova partida" in texto
    assert "OK: replay da lista" in texto
    assert "SCRIPT ERROR" not in texto
    # Encerrada pelo botão, a partida foi gravada com os dois lances.
    pgns = list(tmp_path.rglob("*.pgn"))
    assert pgns, "a partida devia ter sido gravada"
    assert "1. e4 e5" in pgns[0].read_text(encoding="utf-8")


def test_xadrez_godot_abre_a_tela_e_fecha_tudo(importado, tmp_path):
    """O ciclo do `xadrez-godot` com a Godot de verdade (sem janela): ela conecta, recebe
    o estado e fecha sozinha depois de alguns quadros; o servidor termina junto."""
    servidor = criar_servidor(tmp_path)
    godot = ConfigGodot(executavel=GODOT, projeto=PROJETO)
    extras = ["--headless", "--quit-after", "240"]
    try:
        codigo = asyncio.run(
            asyncio.wait_for(
                rodar_xadrez_godot(
                    servidor,
                    lambda p: comando_da_godot(godot, p, ConfigSons(ligado=False), extras),
                ),
                90,
            )
        )
    finally:
        servidor.jogo.fechar()
    assert codigo == 0
    assert servidor.versao > 0  # mandou o estado para a tela


def test_captura_joga_pelos_cliques_e_fecha(importado, tmp_path, capfd):
    """O --captura do `xadrez-godot` com a cena de verdade: Jogar, 1. e4 (a IA responde
    e5) e Nf3 pelo raio da câmera, esperando a IA entre os cliques, e a Godot fecha
    sozinha. Sem janela não há imagem: a captura avisa e sai com código 1."""
    servidor = criar_servidor(tmp_path, "e7e5", "b8c6")
    godot = ConfigGodot(executavel=GODOT, projeto=PROJETO)
    cena = [f"--captura={(tmp_path / 'tela.png').as_posix()}", "--cliques=jogar,e2,e4,g1,f3"]
    try:
        codigo = asyncio.run(
            asyncio.wait_for(
                rodar_xadrez_godot(
                    servidor,
                    lambda p: comando_da_godot(
                        godot, p, ConfigSons(ligado=False), ["--headless"], cena
                    ),
                ),
                120,
            )
        )
        historico = servidor.jogo.controlador.historico
    finally:
        servidor.jogo.fechar()
    saida = capfd.readouterr()
    texto = saida.out + saida.err
    assert historico == ["1. e4 e5", "2. Nf3 Nc6"], texto
    assert "o raio acertou" not in texto  # cada clique caiu na casa pedida
    assert "a tela não tem imagem" in texto and codigo == 1
    assert "SCRIPT ERROR" not in texto


def test_captura_abre_o_progresso_pelas_duas_telas(importado, tmp_path, capfd):
    """O progresso da IA pelos botões de verdade: aberto e fechado na tela inicial, e de
    novo na tela de fim, já com a partida que acabou de ser analisada. No meio, o painel
    escondido: os cliques no tabuleiro (com a câmera centrada) continuam certos e, no fim,
    o painel volta com o botão do progresso."""
    servidor = criar_servidor(tmp_path, "e7e5")
    godot = ConfigGodot(executavel=GODOT, projeto=PROJETO)
    cena = [
        f"--captura={(tmp_path / 'tela.png').as_posix()}",
        "--cliques=progresso,fechar_progresso,jogar,painel,e2,e4,encerrar,progresso",
    ]
    try:
        asyncio.run(
            asyncio.wait_for(
                rodar_xadrez_godot(
                    servidor,
                    lambda p: comando_da_godot(
                        godot, p, ConfigSons(ligado=False), ["--headless"], cena
                    ),
                ),
                120,
            )
        )
        progresso = servidor.progresso
    finally:
        servidor.jogo.fechar()
    saida = capfd.readouterr()
    texto = saida.out + saida.err
    assert "não está na tela" not in texto and "ação desconhecida" not in texto, texto
    assert "o raio acertou" not in texto, texto
    assert progresso is not None and not progresso["carregando"], texto
    assert progresso["total_partidas"] == 1 and progresso["partidas"][0]["lances_ia"] == 1
    assert "SCRIPT ERROR" not in texto
