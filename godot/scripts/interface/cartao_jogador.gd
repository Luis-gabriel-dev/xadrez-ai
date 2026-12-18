class_name CartaoJogador
extends PanelContainer
## Um jogador no painel (você ou a IA): ícone redondo, nome, detalhe e o relógio em
## números grandes. Quem joga agora ganha a borda violeta; a IA pulsa enquanto pensa.

const RAIO_AVATAR := 19.0
## Abaixo disso o relógio fica vermelho.
const SEGUNDOS_POUCOS := 30.0

var nome: Label
var detalhe: Label
var relogio: Label
var avatar: Control
var ativo := false
var pensando := false
var _icone: Texture2D
var _tempo := 0.0


func _init(nome_no: String, nome_icone: String) -> void:
	name = nome_no
	_icone = Tema.icone(nome_icone, 20)
	var linha := HBoxContainer.new()
	linha.add_theme_constant_override("separation", 12)
	add_child(linha)
	avatar = Control.new()
	avatar.name = "Avatar"
	avatar.custom_minimum_size = Vector2.ONE * (RAIO_AVATAR * 2.0 + 2.0)
	avatar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	avatar.draw.connect(_desenhar_avatar)
	linha.add_child(avatar)
	var textos := VBoxContainer.new()
	textos.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	textos.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	textos.add_theme_constant_override("separation", 0)
	linha.add_child(textos)
	nome = Tema.rotulo("", 16, Tema.TEXTO, 500)
	detalhe = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	textos.add_child(nome)
	textos.add_child(detalhe)
	relogio = Tema.rotulo("", 28, Tema.TEXTO, 300)
	relogio.autowrap_mode = TextServer.AUTOWRAP_OFF
	relogio.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	linha.add_child(relogio)
	_pintar()


## `segundos` é null sem relógio.
func mostrar(texto_nome: String, texto_detalhe: String, segundos: Variant, ativo_: bool, pensando_: bool) -> void:
	nome.text = texto_nome
	detalhe.text = texto_detalhe
	detalhe.visible = texto_detalhe != ""
	relogio.visible = segundos != null
	if segundos != null:
		relogio.text = texto_do_relogio(float(segundos))
		var poucos := float(segundos) < SEGUNDOS_POUCOS
		relogio.add_theme_color_override("font_color", Tema.VERMELHO if poucos else (Tema.TEXTO if ativo_ else Tema.TEXTO_FRACO))
	if ativo_ != ativo or pensando_ != pensando:
		ativo = ativo_
		pensando = pensando_
		_tempo = 0.0
		_pintar()


## 605.3 → "10:05"; abaixo de 20 s mostra os décimos ("9.4").
static func texto_do_relogio(segundos: float) -> String:
	var s := maxf(segundos, 0.0)
	if s < 20.0:
		return "%.1f" % (floorf(s * 10.0) / 10.0)
	var inteiro := int(s)
	return "%d:%02d" % [floori(inteiro / 60.0), inteiro % 60]


## "IA nível 2 (Casual)" → "Nível 2 (Casual)"; "IA que aprende, ..." → "Que aprende, ...".
static func detalhe_da_ia(descricao: String) -> String:
	var texto := descricao.trim_prefix("IA ").strip_edges()
	return texto.left(1).to_upper() + texto.substr(1)


func _pintar() -> void:
	var s := Tema.cartao(12)
	if ativo:
		s.bg_color = Color(Tema.VIOLETA, 0.13)
		s.border_color = Color(Tema.VIOLETA, 0.9)
		s.set_border_width_all(2)
	add_theme_stylebox_override("panel", s)
	avatar.queue_redraw()


func _process(delta: float) -> void:
	if pensando:
		_tempo += delta
		avatar.queue_redraw()


## O brilho do anel do avatar enquanto pensa: vai e volta uma vez por segundo.
static func pulso(segundos: float) -> float:
	return 0.5 + 0.5 * sin(segundos * TAU)


func _desenhar_avatar() -> void:
	var centro := avatar.size / 2.0
	var fundo := Color(Tema.VIOLETA, 0.22) if ativo else Color(1, 1, 1, 0.07)
	avatar.draw_circle(centro, RAIO_AVATAR, fundo, true, -1.0, true)
	var anel := Color(Tema.VIOLETA, 0.35 + 0.65 * pulso(_tempo)) if pensando else Color(1, 1, 1, 0.1)
	avatar.draw_arc(centro, RAIO_AVATAR - 0.5, 0.0, TAU, 48, anel, 1.5 if pensando else 1.0, true)
	if _icone != null:
		var cor := Tema.TEXTO if ativo else Tema.TEXTO_FRACO
		avatar.draw_texture(_icone, (centro - _icone.get_size() / 2.0).round(), cor)
