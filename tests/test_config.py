from pathlib import Path

from xadrez3d.config import RAIZ_PROJETO, carregar_config

CONFIG_BASE = """
[stockfish]
caminho = "tools/sf.exe"
profundidade = 15

[ollama]
modelo = "modelo-base"
temperatura = 0.3
timeout_s = 30

[dados]
pasta = "data"
"""


def test_config_do_projeto_carrega():
    config = carregar_config()
    assert config.stockfish.profundidade > 0
    assert config.ollama.modelo
    assert config.pasta_dados == RAIZ_PROJETO / "data"


def test_caminhos_relativos_viram_absolutos(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    config = carregar_config(tmp_path)
    assert config.stockfish.caminho == tmp_path / "tools" / "sf.exe"
    assert config.pasta_dados == tmp_path / "data"


def test_config_local_sobrescreve_so_o_que_define(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    (tmp_path / "config.local.toml").write_text(
        '[ollama]\nmodelo = "modelo-local"\n', encoding="utf-8"
    )
    config = carregar_config(tmp_path)
    assert config.ollama.modelo == "modelo-local"
    assert config.ollama.temperatura == 0.3  # veio do config.toml


def test_reservas_do_modelo(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    assert carregar_config(tmp_path).ollama.modelos == ("modelo-base",)
    (tmp_path / "config.local.toml").write_text(
        '[ollama]\nreservas = ["r1", "modelo-base", "r2"]\n', encoding="utf-8"
    )
    ol = carregar_config(tmp_path).ollama
    assert ol.reservas == ("r1", "modelo-base", "r2")
    assert ol.modelos == ("modelo-base", "r1", "r2")  # sem repetir o principal


def test_iniciante_padrao_e_local(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    ini = carregar_config(tmp_path).iniciante
    assert not ini.ligado and ini.avisos and ini.taticas and ini.profundidade == 12
    (tmp_path / "config.local.toml").write_text(
        "[iniciante]\nligado = true\navisos = false\n", encoding="utf-8"
    )
    ini = carregar_config(tmp_path).iniciante
    assert ini.ligado and not ini.avisos and ini.taticas


def test_sons_padrao_e_volume_limitado(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    sons = carregar_config(tmp_path).sons
    assert sons.ligado and sons.volume == 0.7
    (tmp_path / "config.local.toml").write_text(
        "[sons]\nligado = false\nvolume = 3\n", encoding="utf-8"
    )
    sons = carregar_config(tmp_path).sons
    assert not sons.ligado and sons.volume == 1.0


def test_embeddings_e_similaridade(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    c = carregar_config(tmp_path)
    assert c.ollama.modelos_embeddings == () and c.tutor.similaridade_licao == 0.55
    (tmp_path / "config.local.toml").write_text(
        '[ollama]\nembeddings = "bge-m3"\nreservas_embeddings = ["eg", "bge-m3"]\n'
        "[tutor]\nsimilaridade_licao = 0.7\n",
        encoding="utf-8",
    )
    c = carregar_config(tmp_path)
    assert c.ollama.modelos_embeddings == ("bge-m3", "eg")
    assert c.tutor.similaridade_licao == 0.7


def test_godot_padrao_e_local(tmp_path: Path):
    (tmp_path / "config.toml").write_text(CONFIG_BASE, encoding="utf-8")
    go = carregar_config(tmp_path).godot
    assert go.executavel == tmp_path / "tools" / "godot" / "Godot_v4.8-stable_win64.exe"
    assert go.projeto == tmp_path / "godot"
    (tmp_path / "config.local.toml").write_text(
        '[godot]\nexecutavel = "C:/Godot/godot.exe"\n', encoding="utf-8"
    )
    go = carregar_config(tmp_path).godot
    assert go.executavel == Path("C:/Godot/godot.exe")
    assert go.projeto == tmp_path / "godot"


def test_godot_do_projeto_aponta_para_o_projeto_godot():
    assert (carregar_config().godot.projeto / "project.godot").exists()
