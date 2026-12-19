class_name Balao
extends PanelContainer
## As últimas falas da IA, do tutor e os avisos, embaixo à esquerda, num cartão de vidro.
## A mais nova fica embaixo; cada fala tem o ícone e a etiqueta do tipo, na cor dele
## (Tema.TIPO_MENSAGEM e Tema.COR_MENSAGEM). Cada fala fica o tempo de ser lida
## (`duracao`) e some devagar, para o balão não ficar na frente das peças.

const MAXIMO := 3
const LARGURA := 600
const MARGEM := 12
## Mais estreito que isso, o balão sobe em vez de afinar (o texto ficaria em tiras).
const LARGURA_MINIMA := 300
const RAIO_ICONE := 15.0
## Quanto tempo uma fala fica: o de ler o texto (letras por segundo), entre o mínimo e o máximo.
const DURACAO_MINIMA := 7.0
const DURACAO_MAXIMA := 25.0
const LETRAS_POR_SEGUNDO := 15.0
## Os últimos segundos de uma fala, em que ela vai sumindo.
const SUMIR_S := 0.8

var linhas: VBoxContainer
## Os segundos desde que o balão existe; a hora em que cada fala chegou é contada nele.
var agora := 0.0
var _mensagens: Array = []
## chave da fala -> quando chegou. A chave é o `n` com o texto (a abertura que fica mais
## precisa troca o texto: conta como fala nova).
var _chegada := {}
## As chaves das falas desenhadas agora, na ordem.
var _mostradas: Array[String] = []


func _init() -> void:
	name = "Balao"
	set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	offset_left = MARGEM
	offset_right = MARGEM + LARGURA
	offset_bottom = -MARGEM
	offset_top = -MARGEM
	custom_minimum_size.x = LARGURA
	grow_vertical = Control.GROW_DIRECTION_BEGIN
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, Tema.RAIO_CARTAO, 14))
	Tema.vidro(self)
	linhas = VBoxContainer.new()
	linhas.add_theme_constant_override("separation", 12)
	add_child(linhas)
	visible = false


## A largura e quanto subir para não cobrir o seu relógio (`relogio`, vazio sem ele): com
## espaço, o balão afina e fica ao lado; sem espaço, sobe e fica acima dele.
static func encaixe(relogio: Rect2, altura_da_tela: float) -> Vector2:
	if relogio.size == Vector2.ZERO:
		return Vector2(LARGURA, 0.0)
	var livre := relogio.position.x - 8.0 - MARGEM
	if livre >= LARGURA:
		return Vector2(LARGURA, 0.0)
	if livre >= LARGURA_MINIMA:
		return Vector2(livre, 0.0)
	return Vector2(LARGURA, maxf(altura_da_tela - relogio.position.y + 8.0 - MARGEM, 0.0))


## Põe o balão com a largura e a altura do `encaixe`.
func encaixar(largura: float, subir: float) -> void:
	var base := -MARGEM - subir
	if is_equal_approx(largura, custom_minimum_size.x) and is_equal_approx(base, offset_bottom):
		return
	custom_minimum_size.x = largura
	offset_right = offset_left + largura
	offset_bottom = base
	offset_top = base  # encolhe até a base; a caixa cresce para cima até caber o texto


## Quantos segundos uma fala com esse texto fica no balão.
static func duracao(texto: String) -> float:
	return clampf(3.0 + texto.length() / LETRAS_POR_SEGUNDO, DURACAO_MINIMA, DURACAO_MAXIMA)


## A opacidade de uma fala que está há `idade` segundos no balão: some nos últimos `SUMIR_S`.
static func opacidade(idade: float, duracao_s: float) -> float:
	return clampf((duracao_s - idade) / SUMIR_S, 0.0, 1.0)


static func chave(m: Dictionary) -> String:
	return "%s|%s" % [str(m.get("n", "")), str(m.get("texto", ""))]


## Recebe as falas do estado (`[{n, texto, tipo}]`). As que ainda não tinham chegado
## começam a contar o tempo agora.
func mostrar(mensagens: Array) -> void:
	_mensagens = mensagens
	var vistas := {}
	for m in mensagens:
		var k := chave(m)
		vistas[k] = _chegada.get(k, agora)
	_chegada = vistas  # esquece as que saíram do estado
	_atualizar()


## Esquece tudo (nova partida: as falas recomeçam do `n` 0).
func limpar() -> void:
	_mensagens = []
	_chegada = {}
	_atualizar()


## Faz o tempo andar (o `_process` chama com o delta; os testes, à mão).
func passar(segundos: float) -> void:
	agora += segundos
	_atualizar()


func _process(delta: float) -> void:
	if not _mostradas.is_empty():
		passar(delta)
	else:
		agora += delta


## As falas que ainda estão no tempo delas, as `MAXIMO` mais novas.
func falas_no_tempo() -> Array:
	var saida := []
	for m in _mensagens:
		if agora - _chegada[chave(m)] < duracao(str(m.get("texto", ""))):
			saida.append(m)
	return saida.slice(-MAXIMO)


func _atualizar() -> void:
	var falas := falas_no_tempo()
	var chaves: Array[String] = []
	for m in falas:
		chaves.append(chave(m))
	if chaves != _mostradas:
		_mostradas = chaves
		for filho in linhas.get_children():
			linhas.remove_child(filho)
			filho.queue_free()
		for m in falas:
			linhas.add_child(_linha(str(m.get("tipo", "info")), str(m.get("texto", ""))))
		# Encolhe até a base; a caixa cresce para cima até caber o texto.
		offset_top = offset_bottom
	for i in falas.size():
		var m: Dictionary = falas[i]
		var alfa := opacidade(agora - _chegada[chave(m)], duracao(str(m.get("texto", ""))))
		(linhas.get_child(i) as Control).modulate.a = alfa
	# Com uma fala só sumindo, o cartão some junto com ela.
	var maior := 0.0
	for filho in linhas.get_children():
		maior = maxf(maior, (filho as Control).modulate.a)
	self_modulate.a = maior
	visible = not _mostradas.is_empty()



## Uma fala: o ícone redondo do tipo, a etiqueta e o texto.
func _linha(tipo: String, texto: String) -> HBoxContainer:
	var cor: Color = Tema.COR_MENSAGEM.get(tipo, Tema.TEXTO)
	var info: Array = Tema.TIPO_MENSAGEM.get(tipo, ["info", tipo.capitalize()])
	var linha := HBoxContainer.new()
	linha.add_theme_constant_override("separation", 12)
	var icone := Control.new()
	icone.name = "Icone"
	icone.custom_minimum_size = Vector2.ONE * (RAIO_ICONE * 2.0 + 2.0)
	icone.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	var textura := Tema.icone(info[0], 16)
	icone.draw.connect(func():
		var centro := icone.size / 2.0
		icone.draw_circle(centro, RAIO_ICONE, Color(cor, 0.16), true, -1.0, true)
		icone.draw_texture(textura, (centro - textura.get_size() / 2.0).round(), cor)
	)
	linha.add_child(icone)
	var coluna := VBoxContainer.new()
	coluna.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	coluna.add_theme_constant_override("separation", 3)
	linha.add_child(coluna)
	var etiqueta := Tema.etiqueta(info[1], cor)
	etiqueta.name = "Etiqueta"
	coluna.add_child(etiqueta)
	var rotulo := Tema.rotulo(texto, 15)
	rotulo.name = "Texto"
	coluna.add_child(rotulo)
	return linha


func textos() -> PackedStringArray:
	var saida := PackedStringArray()
	for filho in linhas.get_children():
		saida.append((filho.find_child("Texto", true, false) as Label).text)
	return saida


## A etiqueta de cada fala ("IA", "Tutor", ...).
func etiquetas() -> PackedStringArray:
	var saida := PackedStringArray()
	for filho in linhas.get_children():
		saida.append((filho.find_child("Etiqueta", true, false) as Label).text)
	return saida
