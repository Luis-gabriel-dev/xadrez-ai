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
