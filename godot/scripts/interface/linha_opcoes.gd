class_name LinhaOpcoes
extends VBoxContainer
## Um rótulo e uma fila de botões em que só um fica escolhido (tela inicial).

signal escolheu(valor: Variant)

var rotulo: Label
var fila: HBoxContainer
var _valores: Array = []
var _nomes: Array = []


func _init(texto: String) -> void:
	rotulo = Tema.rotulo(texto, 16, Tema.TEXTO_FRACO)
	add_child(rotulo)
	fila = HBoxContainer.new()
	fila.add_theme_constant_override("separation", 6)
	add_child(fila)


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
			b.custom_minimum_size.x = 84
			var valor = valores[i]
			b.pressed.connect(func(): escolheu.emit(valor))
			fila.add_child(b)
	for i in fila.get_child_count():
		var b := fila.get_child(i) as Button
		Tema.pintar_botao(b, Tema.ESCOLHIDO if mesmo_valor(_valores[i], escolhido) else Tema.BOTAO)


## O botão escolhido agora (o nome), ou "".
func escolhido_agora() -> String:
	for i in fila.get_child_count():
		var b := fila.get_child(i) as Button
		if b.get_theme_stylebox("normal").bg_color == Tema.ESCOLHIDO:
			return b.text
	return ""


## Compara valores do JSON: 1 e 1.0 são o mesmo nível; null só é igual a null.
static func mesmo_valor(a: Variant, b: Variant) -> bool:
	if a == null or b == null:
		return a == null and b == null
	if typeof(a) != typeof(b) and not ((a is int or a is float) and (b is int or b is float)):
		return false
	return a == b
