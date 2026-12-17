"""O tocador do 3D sem abrir janela: o Ursina é trocado por funções que só anotam."""

from xadrez3d.aplicacao import sons
from xadrez3d.config import ConfigSons
from xadrez3d.ui_3d.cena import DURACAO
from xadrez3d.ui_3d.sons import Sons


class Falso:
    def __init__(self) -> None:
        self.tocados: list[tuple[str, float]] = []
        self.agendados: list[tuple[object, float]] = []

    def tocar(self, arquivo, volume) -> None:
        self.tocados.append((arquivo.stem, volume))

    def agendar(self, funcao, atraso) -> None:
        self.agendados.append((funcao, atraso))

    def rodar_agendados(self) -> list[float]:
        atrasos = [atraso for _, atraso in self.agendados]
        for funcao, _ in self.agendados:
            funcao()
        self.agendados = []
        return atrasos


def criar(tmp_path, **config):
    f = Falso()
    s = Sons(ConfigSons(**config), tmp_path, tocar_arquivo=f.tocar, agendar=f.agendar)
    return s, f


def test_lance_toca_quando_a_peca_pousa_e_aviso_na_hora(tmp_path):
    s, f = criar(tmp_path, volume=0.5)
    assert all((tmp_path / f"{nome}.wav").exists() for nome in sons.NOMES)
    s.tocar(sons.AVISO)
    assert f.tocados == [("aviso", 0.5)]
    s.tocar(sons.CAPTURA)
    s.tocar(sons.FIM)
    assert f.rodar_agendados() == [DURACAO, DURACAO + 0.35]
    assert [nome for nome, _ in f.tocados] == ["aviso", "captura", "fim"]


def test_desligado_nao_toca_nem_o_que_estava_agendado(tmp_path):
    s, f = criar(tmp_path)
    s.tocar(sons.LANCE)
    assert s.alternar() is False
    f.rodar_agendados()
    s.tocar(sons.AVISO)
    assert f.tocados == []
    assert s.alternar() is True
    s.tocar(sons.AVISO)
    assert len(f.tocados) == 1


def test_ligado_false_ou_volume_zero_na_config(tmp_path):
    s, f = criar(tmp_path, ligado=False)
    s.tocar(sons.AVISO)
    s, f2 = criar(tmp_path, volume=0.0)
    s.tocar(sons.AVISO)
    assert f.tocados == f2.tocados == []


def test_pasta_sem_permissao_segue_em_silencio(tmp_path, monkeypatch, capsys):
    def falha(*args, **kwargs):
        raise PermissionError("somente leitura")

    monkeypatch.setattr(sons, "gerar_sons", falha)
    s, f = criar(tmp_path / "nao_existe")
    s.tocar(sons.AVISO)
    assert f.tocados == [] and "Sem sons" in capsys.readouterr().out
