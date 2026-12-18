class_name Dialogos
extends Control
## A escolha da peça na promoção e o "Tem certeza?" do modo iniciante. Aparecem no meio
## da área do tabuleiro (fora do painel) enquanto o estado pede.

signal comando(nome: String, campos: Dictionary)

## O ícone de cada peça da promoção.
const ICONE_PECA := {
	"dama": "chess-queen", "torre": "chess-rook", "bispo": "chess-bishop", "cavalo": "chess-knight",
}

var promocao: PanelContainer
var aviso: PanelContainer
var texto_aviso: Label
var _botoes_promocao: HBoxContainer


func _init() -> void:
	name = "Dialogos"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	offset_right = -Painel.LARGURA - Painel.MARGEM
	mouse_filter = Control.MOUSE_FILTER_IGNORE

	promocao = _caixa("Promocao")
	var coluna := promocao.get_child(0) as VBoxContainer
	var titulo := Tema.rotulo("O peão vira qual peça?", 22, Tema.TEXTO, 300)
	titulo.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	coluna.add_child(titulo)
	_botoes_promocao = HBoxContainer.new()
	_botoes_promocao.alignment = BoxContainer.ALIGNMENT_CENTER
	_botoes_promocao.add_theme_constant_override("separation", 14)
	coluna.add_child(_botoes_promocao)
	var cancelar := Tema.botao("Cancelar", "normal", "x")
	cancelar.name = "Cancelar"
	cancelar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	cancelar.pressed.connect(func(): comando.emit("cancelar_promocao", {}))
	coluna.add_child(cancelar)

	aviso = _caixa("Aviso")
	coluna = aviso.get_child(0) as VBoxContainer
	var cabeca := HBoxContainer.new()
	cabeca.add_theme_constant_override("separation", 10)
	coluna.add_child(cabeca)
	var icone := TextureRect.new()
	icone.texture = Tema.icone("info", 22)
	icone.modulate = Tema.COR_MENSAGEM["aviso"]
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	icone.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	cabeca.add_child(icone)
	texto_aviso = Tema.rotulo("", 17)
	texto_aviso.custom_minimum_size.x = 440
	cabeca.add_child(texto_aviso)
	var linha := HBoxContainer.new()
	linha.alignment = BoxContainer.ALIGNMENT_CENTER
	linha.add_theme_constant_override("separation", 12)
	coluna.add_child(linha)
	var jogar := Tema.botao("Jogar mesmo assim", "perigo")
	jogar.name = "Jogar"
	jogar.pressed.connect(func(): comando.emit("responder_aviso", {"jogar": true}))
	var outro := Tema.botao("Escolher outro lance", "destaque")
	outro.name = "Outro"
	outro.pressed.connect(func(): comando.emit("responder_aviso", {"jogar": false}))
	linha.add_child(jogar)
	linha.add_child(outro)


func _caixa(nome: String) -> PanelContainer:
	var caixa := PanelContainer.new()
	caixa.name = nome
	caixa.set_anchors_preset(Control.PRESET_CENTER)
	caixa.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caixa.grow_vertical = Control.GROW_DIRECTION_BOTH
	caixa.visible = false
	caixa.add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, 22, 24))
	Tema.vidro(caixa)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 18)
	caixa.add_child(coluna)
	add_child(caixa)
	return caixa


## Mostra ou esconde as caixas pelo estado da partida.
func mostrar(p: Dictionary) -> void:
	var opcoes: Array = p.get("opcoes_promocao", [])
	if _botoes_promocao.get_child_count() != opcoes.size():
		for filho in _botoes_promocao.get_children():
			filho.queue_free()
		for peca in opcoes:
			var b := BotaoIcone.new(str(peca), str(peca).capitalize(), ICONE_PECA.get(peca, "chess-pawn"), 30.0)
			b.custom_minimum_size.x = 76
			b.pressed.connect(func(): comando.emit("promover", {"peca": peca}))
			_botoes_promocao.add_child(b)
	promocao.visible = bool(p.get("promocao")) and p.get("fim") == null
	var texto = p.get("aviso")
	aviso.visible = texto is String and p.get("fim") == null
	if aviso.visible:
		texto_aviso.text = texto
