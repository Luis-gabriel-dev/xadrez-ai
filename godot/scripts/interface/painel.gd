class_name Painel
extends PanelContainer
## O lado direito da partida: quem joga, a situação, o relógio, os botões, os lances e,
## no modo iniciante, o que cada destino faz. Só mostra o estado e repassa os botões.

## Um comando para o servidor (docs/PROTOCOLO.md).
signal comando(nome: String, campos: Dictionary)
signal virar
signal alternar_som

const LARGURA := 290
const MARGEM := 12
const LANCES_MOSTRADOS := 12

var info: Label
var situacao: Label
var relogios: Label
var botoes := {}  # nome -> Button
var abertura: Label
var historico: Label
var selecao: Label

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
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 8)
	add_child(coluna)
	info = Tema.rotulo("", 14, Tema.TEXTO_FRACO)
	situacao = Tema.rotulo("", 20)
	relogios = Tema.rotulo("", 15)
	coluna.add_child(info)
	coluna.add_child(situacao)
	coluna.add_child(relogios)

	var grade := GridContainer.new()
	grade.columns = 2
	coluna.add_child(grade)
	for nome in ["Dica", "Explicar", "Desfazer", "Virar", "Encerrar", "Som"]:
		var cor := Tema.VERMELHO if nome == "Encerrar" else Tema.BOTAO
		var b := Tema.botao(nome, cor)
		b.name = nome
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		grade.add_child(b)
		botoes[nome] = b
	botoes["Dica"].pressed.connect(func(): comando.emit("dica", {}))
	botoes["Explicar"].pressed.connect(func(): comando.emit("explicar", {}))
	botoes["Desfazer"].pressed.connect(func(): comando.emit("desfazer", {}))
	botoes["Encerrar"].pressed.connect(func(): comando.emit("encerrar", {}))
	botoes["Virar"].pressed.connect(func(): virar.emit())
	botoes["Som"].pressed.connect(func(): alternar_som.emit())
	mostrar_som(true)

	coluna.add_child(Tema.rotulo("Lances", 15, Tema.TEXTO_FRACO))
	abertura = Tema.rotulo("", 14, Tema.COR_MENSAGEM["abertura"])
	historico = Tema.rotulo("", 15)
	coluna.add_child(abertura)
	coluna.add_child(historico)
	selecao = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	selecao.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
	coluna.add_child(selecao)


## Mostra a partida (o dicionário `partida` do estado).
func mostrar(p: Dictionary) -> void:
	var modo := " · modo iniciante" if p.get("iniciante") else ""
	info.text = "Você: %s%s\n%s" % [p.get("cor_jogador", ""), modo, p.get("ia", "")]
	_situacao = p.get("situacao", "")
	var fim = p.get("fim")
	_pensando = bool(p.get("pensando")) and fim == null
	situacao.text = texto_da_situacao(_situacao, _pensando, _tempo)
	var r = p.get("relogios")
	relogios.text = r["texto"] if r is Dictionary else ""
	relogios.visible = relogios.text != ""
	# Quando a partida acaba, só Virar e Som continuam.
	for nome in ["Dica", "Explicar", "Desfazer", "Encerrar"]:
		botoes[nome].disabled = fim != null
	var ab = p.get("abertura")
	abertura.text = ab if ab is String else ""
	abertura.visible = abertura.text != ""
	historico.text = texto_do_historico(p.get("historico", []))
	selecao.text = "\n".join(PackedStringArray(p.get("texto_selecao", [])))


func mostrar_som(ligado: bool) -> void:
	botoes["Som"].text = "Som: ligado" if ligado else "Som: mudo"


## A situação, com os pontinhos andando enquanto a IA pensa.
static func texto_da_situacao(texto: String, pensando: bool, segundos: float) -> String:
	if not pensando:
		return texto
	return texto + ".".repeat(1 + int(segundos * 3.0) % 3)


## Os últimos lances, com "..." quando os primeiros não cabem.
static func texto_do_historico(linhas: Array) -> String:
	var mostradas := linhas.slice(-LANCES_MOSTRADOS)
	var inicio := "...\n" if linhas.size() > LANCES_MOSTRADOS else ""
	return inicio + "\n".join(PackedStringArray(mostradas))


func _process(delta: float) -> void:
	if _pensando:
		_tempo += delta
		situacao.text = texto_da_situacao(_situacao, true, _tempo)
