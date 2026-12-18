class_name LinhaOpcoes
extends VBoxContainer
## Um rótulo e um grupo de pílulas em que só uma fica escolhida, cheia de violeta (tela
## inicial).

signal escolheu(valor: Variant)

var rotulo: Label
var trilho: PanelContainer
var fila: HBoxContainer
var _valores: Array = []
var _nomes: Array = []
var _escolhido := -1


func _init(texto: String) -> void:
	add_theme_constant_override("separation", 6)
	rotulo = Tema.rotulo(texto, 13, Tema.TEXTO_FRACO, 500)
	add_child(rotulo)
	# O trilho: uma pílula escura em volta das opções, como um controle segmentado.
	trilho = PanelContainer.new()
	trilho.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	var s := Tema.caixa(Color(1, 1, 1, 0.04), Tema.BORDA_CARTAO, Tema.RAIO_PILULA, 4)
	trilho.add_theme_stylebox_override("panel", s)
	add_child(trilho)
	fila = HBoxContainer.new()
	fila.add_theme_constant_override("separation", 2)
	trilho.add_child(fila)


## `opcoes` é `[[nome, valor], ...]`; os botões só são refeitos quando a lista muda.
func mostrar(opcoes: Array, escolhido: Variant) -> void:
	var nomes := opcoes.map(func(o): return o[0])
	var valores := opcoes.map(func(o): return o[1])
	if nomes != _nomes or valores != _valores:
		_nomes = nomes
		_valores = valores
		for filho in fila.get_children():
			fila.remove_child(filho)
			filho.queue_free()
		for i in opcoes.size():
			var b := Tema.botao(str(nomes[i]))
			b.name = "Opcao%d" % i
			b.custom_minimum_size = Vector2(64, 34)
			var valor = valores[i]
			b.pressed.connect(func(): escolheu.emit(valor))
			fila.add_child(b)
	_escolhido = -1
	for i in fila.get_child_count():
		var b := fila.get_child(i) as Button
		var este := mesmo_valor(_valores[i], escolhido)
		if este:
			_escolhido = i
		Tema.pintar_botao(b, "escolhido" if este else "normal")
		if not este:
			# Fora do escolhido, a pílula some no trilho: só o texto, mais apagado.
			var vazio := Tema.estilo_do_botao("normal", "normal") as StyleBoxFlat
			vazio.bg_color = Color(0, 0, 0, 0)
			vazio.border_color = Color(0, 0, 0, 0)
			b.add_theme_stylebox_override("normal", vazio)
			b.add_theme_color_override("font_color", Tema.TEXTO_FRACO)


## O botão escolhido agora (o nome), ou "".
func escolhido_agora() -> String:
	if _escolhido < 0 or _escolhido >= fila.get_child_count():
		return ""
	return (fila.get_child(_escolhido) as Button).text


## Compara valores do JSON: 1 e 1.0 são o mesmo nível; null só é igual a null.
static func mesmo_valor(a: Variant, b: Variant) -> bool:
	if a == null or b == null:
		return a == null and b == null
	if typeof(a) != typeof(b) and not ((a is int or a is float) and (b is int or b is float)):
		return false
	return a == b
