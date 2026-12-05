"""Progressão da "IA que aprende": parâmetros que mudam com os erros guardados na memória.

Duas regras, avaliadas depois de cada partida analisada no modo "aprende":

1. **Subida por taxa de erros.** Quando a taxa de erros graves nas últimas N partidas
   (desde a última mudança) fica menor ou igual a um limite, em erros graves por 100
   lances da IA, ela parou de errar feio naquele nível e sobe um (até o 5). Medir por
   100 lances, e não por partida, evita que partidas longas pareçam piores.
2. **Ajuste por padrão.** Se um padrão de erro se acumula (limiar configurável), o
   parâmetro ligado a ele melhora, o que ajuda também em posições novas:
   - erros de material (peça pendurada, troca ruim, garfo): +2 na quiescência;
   - os demais (mates, posicionais): ruído e chance de lance aleatório caem pela metade.
   Se o ajuste ligado ao padrão já está no máximo, usa o outro.
3. **Subida por ajustes esgotados** (desligável). Se os erros pedem um ajuste e os dois
   já estão no máximo, não há mais o que aprender naquele nível: a IA sobe um.

Nas subidas, os ajustes voltam a zero, porque o nível novo já é mais forte.

Cada mudança é gravada na tabela `progressao` com data e motivo. O estado atual
vem sempre do banco, nunca só da memória do programa.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from xadrez3d.engine.niveis import NIVEIS, ParametrosForca, parametros_do_nivel
from xadrez3d.memory.banco import EstadoProgressao, Memoria

MODO = "aprende"
NIVEL_INICIAL = 1
QUIESCENCIA_EXTRA_MAXIMA = 4
FATOR_RUIDO_MINIMO = 0.25

TIPOS_MATERIAL = {"peca_pendurada", "troca_ruim", "garfo_sofrido"}


@dataclass(frozen=True)
class Ajustes:
    quiescencia_extra: int = 0
    fator_ruido: float = 1.0

    @classmethod
    def de_dict(cls, d: dict) -> Ajustes:
        return cls(
            quiescencia_extra=int(d.get("quiescencia_extra", 0)),
            fator_ruido=float(d.get("fator_ruido", 1.0)),
        )

    def para_dict(self) -> dict:
        return {"quiescencia_extra": self.quiescencia_extra, "fator_ruido": self.fator_ruido}


def aplicar_ajustes(base: ParametrosForca, ajustes: Ajustes) -> ParametrosForca:
    return ParametrosForca(
        profundidade=base.profundidade,
        ruido_cp=base.ruido_cp * ajustes.fator_ruido,
        chance_aleatorio=base.chance_aleatorio * ajustes.fator_ruido,
        limite_tempo_s=base.limite_tempo_s,
        profundidade_quiescencia=base.profundidade_quiescencia + ajustes.quiescencia_extra,
    )


def estado_atual(memoria: Memoria) -> EstadoProgressao:
    return memoria.progressao_atual() or EstadoProgressao(nivel=NIVEL_INICIAL)


def parametros_atuais(memoria: Memoria) -> tuple[int, ParametrosForca]:
    """Nível e parâmetros que a IA que aprende deve usar agora."""
    estado = estado_atual(memoria)
    params = aplicar_ajustes(parametros_do_nivel(estado.nivel), Ajustes.de_dict(estado.ajustes))
    return estado.nivel, params


def atualizar_progressao(
    memoria: Memoria,
    *,
    partidas_para_subir: int = 3,
    max_graves_por_100: float = 3.0,
    limiar_padrao: int = 3,
    subir_ao_esgotar: bool = True,
) -> str | None:
    """Aplica as regras depois de uma partida. Devolve o motivo da mudança, ou None."""
    estado = estado_atual(memoria)
    partidas = memoria.erros_por_partida(modo=MODO, depois_de=estado.partida_id or 0)
    if not partidas:
        return None
    ultima = partidas[-1].partida_id
    ajustes = Ajustes.de_dict(estado.ajustes)

    pode_subir = estado.nivel < max(NIVEIS)

    def subir(motivo: str) -> str:
        memoria.registrar_progressao(
            nivel=estado.nivel + 1, ajustes={}, motivo=motivo, partida_id=ultima
        )
        return motivo

    # Regra 1: subida pela taxa de erros graves das últimas N partidas.
    if len(partidas) >= partidas_para_subir and pode_subir:
        recentes = partidas[-partidas_para_subir:]
        graves = sum(p.graves for p in recentes)
        lances = sum(p.lances_ia for p in recentes)
        taxa = 100 * graves / lances if lances else 0.0
        if taxa <= max_graves_por_100:
            return subir(
                f"Subiu para o nível {estado.nivel + 1}: {taxa:.1f} erros graves por 100 lances "
                f"nas últimas {len(recentes)} partidas (limite {max_graves_por_100:g})."
            )

    # Regra 2: ajuste por padrão de erro (só erros e erros graves contam).
    contagem = Counter(tipo for p in partidas for tipo, cat in p.erros if cat != "imprecisao")
    material = sum(contagem[t] for t in TIPOS_MATERIAL)
    outros = sum(n for t, n in contagem.items() if t not in TIPOS_MATERIAL)

    pode_quiescencia = ajustes.quiescencia_extra < QUIESCENCIA_EXTRA_MAXIMA
    base = parametros_do_nivel(estado.nivel)
    tem_ruido = base.ruido_cp > 0 or base.chance_aleatorio > 0  # níveis 4 e 5 não têm
    pode_ruido = tem_ruido and ajustes.fator_ruido > FATOR_RUIDO_MINIMO
    mais_quiescencia = Ajustes(ajustes.quiescencia_extra + 2, ajustes.fator_ruido)
    menos_ruido = Ajustes(
        ajustes.quiescencia_extra, max(FATOR_RUIDO_MINIMO, ajustes.fator_ruido / 2)
    )
    texto_quiescencia = "a IA passa a calcular mais capturas (quiescência +2)."
    texto_ruido = "a IA reduz pela metade o ruído e a chance de lance aleatório."

    novo, motivo = None, None
    if material >= limiar_padrao or outros >= limiar_padrao:
        if material >= outros:
            causa = f"{material} erros de material (peça pendurada, troca ruim ou garfo)"
            opcoes = [
                (pode_quiescencia, mais_quiescencia, texto_quiescencia),
                (pode_ruido, menos_ruido, texto_ruido),
            ]
        else:
            causa = f"{outros} erros de cálculo ou posicionais"
            opcoes = [
                (pode_ruido, menos_ruido, texto_ruido),
                (pode_quiescencia, mais_quiescencia, texto_quiescencia),
            ]
        for possivel, ajuste, texto in opcoes:
            if possivel:
                novo, motivo = ajuste, f"{causa}: {texto}"
                break
        else:
            # Regra 3: nada mais a ajustar neste nível.
            if subir_ao_esgotar and pode_subir:
                return subir(
                    f"Subiu para o nível {estado.nivel + 1}: {causa}, e os ajustes do "
                    f"nível {estado.nivel} já estavam no máximo."
                )
    if novo is None:
        return None
    memoria.registrar_progressao(
        nivel=estado.nivel, ajustes=novo.para_dict(), motivo=motivo, partida_id=ultima
    )
    return motivo
