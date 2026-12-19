class_name Painel
extends PanelContainer
## O lado direito da partida: o cartão da IA, a situação, os lances, no modo iniciante o
## que cada destino faz, o seu cartão, os botões e o Encerrar. Só mostra o estado e repassa
## os botões.

## Um comando para o servidor (docs/PROTOCOLO.md).
signal comando(nome: String, campos: Dictionary)
signal virar
signal alternar_som

const LARGURA := 300
const MARGEM := 12
## Quantas letras da abertura cabem na etiqueta (o nome inteiro fica na dica do mouse).
const ABERTURA_MAXIMA := 38

var cartao_ia: CartaoJogador
var cartao_jogador: CartaoJogador
var situacao: Label
var etiquetas: HFlowContainer
var abertura: Label
var iniciante: Label
var lances: ListaLances
var selecao: Label
var botoes := {}  # nome -> Button

## Fora da tela, pelo botão de esconder (ou a tecla P).
var escondido := false
var _deslize: Tween
var _situacao := ""
var _pensando := false
var _tempo := 0.0


func _init() -> void:
	name = "Painel"
	set_anchors_preset(Control.PRESET_RIGHT_WIDE)
	offset_left = -LARGURA - MARGEM
	offset_right = -MARGEM
	offset_top = MARGEM
	offset_bottom = -MARGEM
	Tema.vidro(self)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 10)
	add_child(coluna)

	cartao_ia = CartaoJogador.new("CartaoIA", "bot")
	coluna.add_child(cartao_ia)
	situacao = Tema.rotulo("", 24, Tema.TEXTO, 500)
	coluna.add_child(situacao)
	etiquetas = HFlowContainer.new()
	etiquetas.add_theme_constant_override("h_separation", 6)
	etiquetas.add_theme_constant_override("v_separation", 6)
	coluna.add_child(etiquetas)
	abertura = Tema.etiqueta("", Tema.COR_MENSAGEM["abertura"])
	abertura.mouse_filter = Control.MOUSE_FILTER_PASS
	iniciante = Tema.etiqueta("Modo iniciante", Tema.LIMA)
	etiquetas.add_child(iniciante)
	etiquetas.add_child(abertura)

	coluna.add_child(Tema.rotulo("Lances", 13, Tema.TEXTO_FRACO, 500))
	lances = ListaLances.new()
	lances.size_flags_vertical = Control.SIZE_EXPAND_FILL
	coluna.add_child(lances)
	selecao = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	coluna.add_child(selecao)

	cartao_jogador = CartaoJogador.new("CartaoJogador", "user")
	coluna.add_child(cartao_jogador)
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 2)
	coluna.add_child(fila)
	for item in [
		["Dica", "lightbulb"], ["Explicar", "message-circle"], ["Desfazer", "undo-2"],
		["Virar", "refresh-cw"], ["Som", "volume-2"],
	]:
		var b := BotaoIcone.new(item[0], item[0], item[1])
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		fila.add_child(b)
		botoes[item[0]] = b
	var encerrar := Tema.botao("Encerrar partida", "perigo", "flag")
	encerrar.name = "Encerrar"
	coluna.add_child(encerrar)
	botoes["Encerrar"] = encerrar
	botoes["Dica"].pressed.connect(func(): comando.emit("dica", {}))
	botoes["Explicar"].pressed.connect(func(): comando.emit("explicar", {}))
	botoes["Desfazer"].pressed.connect(func(): comando.emit("desfazer", {}))
	botoes["Encerrar"].pressed.connect(func(): comando.emit("encerrar", {}))
	botoes["Virar"].pressed.connect(func(): virar.emit())
	botoes["Som"].pressed.connect(func(): alternar_som.emit())
	mostrar_som(true)


## Mostra a partida (o dicionário `partida` do estado).
func mostrar(p: Dictionary) -> void:
	_situacao = p.get("situacao", "")
	var fim = p.get("fim")
	_pensando = bool(p.get("pensando")) and fim == null
	situacao.text = texto_da_situacao(_situacao, _pensando, _tempo)
	cartao_ia.mostrar("IA", CartaoJogador.detalhe_da_ia(str(p.get("ia", ""))), _pensando, _pensando)
	var cor := str(p.get("cor_jogador", ""))
	cartao_jogador.mostrar("Você", cor.capitalize(), fim == null and not _pensando, false)
	# Quando a partida acaba, só Virar e Som continuam.
	for nome in ["Dica", "Explicar", "Desfazer", "Encerrar"]:
		botoes[nome].disabled = fim != null
	var ab = p.get("abertura")
	abertura.text = encurtar(ab if ab is String else "", ABERTURA_MAXIMA)
	abertura.tooltip_text = ab if ab is String else ""
	abertura.visible = abertura.text != ""
	iniciante.visible = bool(p.get("iniciante"))
	etiquetas.visible = abertura.visible or iniciante.visible
	lances.mostrar(p.get("historico", []))
	selecao.text = "\n".join(PackedStringArray(p.get("texto_selecao", [])))
	selecao.visible = selecao.text != ""


## Esconde o painel (desliza para a direita, para fora da tela) ou o traz de volta.
func esconder(sim: bool, animar := true) -> void:
	escondido = sim
	var desvio := LARGURA + MARGEM * 2.0 if sim else 0.0
	if _deslize != null:
		_deslize.kill()
	if animar and is_inside_tree():
		_deslize = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		_deslize.tween_property(self, "offset_left", -LARGURA - MARGEM + desvio, 0.25)
		_deslize.tween_property(self, "offset_right", -MARGEM + desvio, 0.25)
	else:
		offset_left = -LARGURA - MARGEM + desvio
		offset_right = -MARGEM + desvio


## Quanto da direita da tela o painel ocupa agora (0 escondido).
func ocupado() -> float:
	return 0.0 if escondido else LARGURA + MARGEM


func mostrar_som(ligado: bool) -> void:
	var b := botoes["Som"] as BotaoIcone
	b.legenda = "Som" if ligado else "Mudo"
	b.nome_icone = "volume-2" if ligado else "volume-x"


## O texto cortado em `maximo` letras, com "…" no fim quando não cabe.
static func encurtar(texto: String, maximo: int) -> String:
	if texto.length() <= maximo:
		return texto
	return texto.left(maximo - 1).strip_edges() + "…"


## A situação, com os pontinhos andando enquanto a IA pensa.
static func texto_da_situacao(texto: String, pensando: bool, segundos: float) -> String:
	if not pensando:
		return texto
	return texto + ".".repeat(1 + int(segundos * 3.0) % 3)


func _process(delta: float) -> void:
	if _pensando:
		_tempo += delta
		situacao.text = texto_da_situacao(_situacao, true, _tempo)
