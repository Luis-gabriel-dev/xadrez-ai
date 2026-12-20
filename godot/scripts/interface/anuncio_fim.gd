class_name AnuncioFim
extends Control
## O anúncio grande do fim da partida, sobre o tabuleiro, antes da tela de fim: o título
## ("Xeque-mate!", "Empate"...) cresce no meio com um brilho na cor do resultado, uma linha
## abre dos dois lados, quem venceu aparece embaixo e tudo some. O texto vem pronto do
## estado (`fim.anuncio`). Um clique ou uma tecla pula.

signal terminou

const ENTRADA_S := 0.55
const PARADO_S := 1.4
const SAIDA_S := 0.45
const LARGURA_LINHA := 380.0
const ESCALA_INICIAL := 1.45
const COR_DO_TIPO := {
	"vitoria": Tema.LIMA,
	"derrota": Tema.VERMELHO,
	"empate": Tema.VIOLETA,
	"encerrada": Color(0.75, 0.74, 0.82),
}

var fundo: ColorRect
var bloco: VBoxContainer
var titulo: Label
var linha: ColorRect
var subtitulo: Label
var _tween: Tween
var _ativo := false


func _init() -> void:
	name = "AnuncioFim"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	offset_right = -Painel.LARGURA - Painel.MARGEM
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	visible = false
	# Escurece um pouco o tabuleiro, para o texto ler bem sobre as casas claras.
	fundo = ColorRect.new()
	fundo.color = Color(0.0, 0.0, 0.02, 0.45)
	fundo.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(fundo)
	var centro := CenterContainer.new()
	centro.set_anchors_preset(Control.PRESET_FULL_RECT)
	centro.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(centro)
	bloco = VBoxContainer.new()
	bloco.alignment = BoxContainer.ALIGNMENT_CENTER
	bloco.add_theme_constant_override("separation", 14)
	bloco.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bloco.resized.connect(func(): bloco.pivot_offset = bloco.size / 2.0)
	centro.add_child(bloco)
	titulo = Tema.rotulo("", 80, Tema.TEXTO, 700)
	titulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	titulo.add_theme_constant_override("shadow_offset_x", 0)
	titulo.add_theme_constant_override("shadow_offset_y", 0)
	titulo.add_theme_constant_override("shadow_outline_size", 28)
	bloco.add_child(titulo)
	linha = ColorRect.new()
	linha.custom_minimum_size = Vector2(0.0, 2.0)
	linha.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	linha.mouse_filter = Control.MOUSE_FILTER_IGNORE
	bloco.add_child(linha)
	subtitulo = Tema.rotulo("", 26, Tema.TEXTO, 500)
	subtitulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	subtitulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bloco.add_child(subtitulo)


## A cor do anúncio pelo tipo do resultado.
static func cor_do_tipo(tipo: String) -> Color:
	return COR_DO_TIPO.get(tipo, Tema.VIOLETA)


## Mostra o anúncio ({"titulo", "subtitulo", "tipo"}) e, no fim da animação, `terminou`.
func anunciar(anuncio: Dictionary) -> void:
	var cor := cor_do_tipo(str(anuncio.get("tipo", "")))
	titulo.text = str(anuncio.get("titulo", "Fim de jogo"))
	subtitulo.text = str(anuncio.get("subtitulo", ""))
	titulo.add_theme_color_override("font_color", cor.lerp(Color.WHITE, 0.15))
	titulo.add_theme_color_override("font_shadow_color", Color(cor, 0.5))
	linha.color = Color(cor, 0.85)
	_ativo = true
	visible = true
	mouse_filter = Control.MOUSE_FILTER_STOP  # o clique pula, e não vai para o tabuleiro
	modulate.a = 0.0
	bloco.scale = Vector2.ONE * ESCALA_INICIAL
	subtitulo.modulate.a = 0.0
	linha.custom_minimum_size.x = 0.0
	if _tween != null:
		_tween.kill()
	if not is_inside_tree():
		return  # sem árvore não há animação (testes): fica parado até pular()
	_tween = create_tween().set_parallel()
	_tween.tween_property(self, "modulate:a", 1.0, 0.25)
	_tween.tween_property(bloco, "scale", Vector2.ONE, ENTRADA_S) \
		.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_tween.tween_property(linha, "custom_minimum_size:x", LARGURA_LINHA, 0.6) \
		.set_delay(0.2).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_tween.tween_property(subtitulo, "modulate:a", 1.0, 0.35).set_delay(0.45)
	_tween.chain().tween_interval(PARADO_S)
	_tween.chain().tween_property(self, "modulate:a", 0.0, SAIDA_S)
	_tween.chain().tween_callback(_acabar)


## Se o anúncio está na tela.
func ocupado() -> bool:
	return _ativo


## Termina o anúncio agora (o clique ou a tecla da pessoa, ou uma partida nova).
func pular() -> void:
	if _ativo:
		if _tween != null:
			_tween.kill()
		_acabar()


func _acabar() -> void:
	_ativo = false
	visible = false
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	terminou.emit()


func _gui_input(evento: InputEvent) -> void:
	if evento is InputEventMouseButton and evento.pressed:
		accept_event()
		pular()


func _unhandled_key_input(evento: InputEvent) -> void:
	if _ativo and evento.is_pressed():
		get_viewport().set_input_as_handled()
		pular()
