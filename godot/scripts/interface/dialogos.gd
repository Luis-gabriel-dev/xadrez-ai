class_name Dialogos
extends Control
## A escolha da peça na promoção e o "Tem certeza?" do modo iniciante. Aparecem no meio
## da área do tabuleiro (fora do painel) enquanto o estado pede.

signal comando(nome: String, campos: Dictionary)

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
	coluna.add_child(Tema.rotulo("Promoção: o peão vira qual peça?", 18))
	_botoes_promocao = HBoxContainer.new()
	coluna.add_child(_botoes_promocao)
	var cancelar := Tema.botao("Cancelar")
	cancelar.name = "Cancelar"
	cancelar.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	cancelar.pressed.connect(func(): comando.emit("cancelar_promocao", {}))
	coluna.add_child(cancelar)

	aviso = _caixa("Aviso")
	coluna = aviso.get_child(0) as VBoxContainer
	texto_aviso = Tema.rotulo("", 17, Tema.COR_MENSAGEM["aviso"])
	texto_aviso.custom_minimum_size.x = 460
	coluna.add_child(texto_aviso)
	var linha := HBoxContainer.new()
	linha.alignment = BoxContainer.ALIGNMENT_CENTER
	linha.add_theme_constant_override("separation", 12)
	coluna.add_child(linha)
	var jogar := Tema.botao("Jogar mesmo assim", Tema.VERMELHO)
	jogar.name = "Jogar"
	jogar.pressed.connect(func(): comando.emit("responder_aviso", {"jogar": true}))
	var outro := Tema.botao("Escolher outro lance", Tema.VERDE)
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
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 12)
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
			var b := Tema.botao(str(peca).capitalize())
			b.name = str(peca)
			b.custom_minimum_size.x = 90
			b.pressed.connect(func(): comando.emit("promover", {"peca": peca}))
			_botoes_promocao.add_child(b)
	promocao.visible = bool(p.get("promocao")) and p.get("fim") == null
	var texto = p.get("aviso")
	aviso.visible = texto is String and p.get("fim") == null
	if aviso.visible:
		texto_aviso.text = texto
