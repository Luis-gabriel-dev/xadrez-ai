class_name PainelReplay
extends PanelContainer
## O replay de uma partida, no lugar do painel da direita: como ela acabou, os lances
## (clicáveis), a barra da posição, os botões ⏮ ◀ ⏯ ▶ ⏭, a velocidade, a estrela e o
## Fechar. As posições vêm todas de uma vez no campo `replay` do estado; andar por elas
## é daqui (`ir_para`), sem falar com o servidor. A estrela e o Fechar viram comandos.

signal comando(nome: String, campos: Dictionary)
## Mostrar a posição `indice` (0 é a inicial); `animar` quando é o lance seguinte.
signal ir_para(indice: int, animar: bool)

## Segundos entre um lance e o próximo, na velocidade 1×.
const INTERVALO_S := 1.2
## Antes do primeiro lance, um respiro para ver a posição inicial.
const ESPERA_INICIAL_S := 0.8
const VELOCIDADES := [["1×", 1.0], ["2×", 2.0], ["4×", 4.0]]
const COR_DO_DESFECHO := {
	"vitoria": Tema.LIMA, "derrota": Tema.VERMELHO, "empate": Tema.VIOLETA,
	"incompleta": Color(0.75, 0.74, 0.82),
}

var titulo: Label
var detalhes: Label
var abertura: Label
var lances: ListaLances
var posicao: Label
var barra: HSlider
var botoes := {}  # nome -> BotaoIcone (Inicio, Voltar, Tocar, Avancar, Fim)
var velocidade_opcoes: LinhaOpcoes
var estrela: Button
var fechar: Button

var replay: Dictionary = {}
var quadros: Array = []
var indice := 0
var tocando := false
var velocidade := 1.0
## Enquanto as peças andam, o próximo lance espera (quem cuida das peças avisa).
var esperando := false
var _chave := ""
var _falta := 0.0


func _init() -> void:
	name = "PainelReplay"
	set_anchors_preset(Control.PRESET_RIGHT_WIDE)
	offset_left = -Painel.LARGURA - Painel.MARGEM
	offset_right = -Painel.MARGEM
	offset_top = Painel.MARGEM
	offset_bottom = -Painel.MARGEM
	Tema.vidro(self)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 10)
	add_child(coluna)

	var topo := HBoxContainer.new()
	topo.add_theme_constant_override("separation", 10)
	coluna.add_child(topo)
	var icone := TextureRect.new()
	icone.texture = Tema.icone("film", 24)
	icone.modulate = Tema.VIOLETA
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	topo.add_child(icone)
	var nome := Tema.rotulo("Replay", 24, Tema.TEXTO, 300)
	nome.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	topo.add_child(nome)
	estrela = Tema.botao("", "normal", "star")
	estrela.name = "Estrela"
	estrela.custom_minimum_size = Vector2(44, 40)
	estrela.pressed.connect(_marcar)
	topo.add_child(estrela)

	titulo = Tema.rotulo("", 20, Tema.TEXTO, 500)
	coluna.add_child(titulo)
	detalhes = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	coluna.add_child(detalhes)
	abertura = Tema.etiqueta("", Tema.COR_MENSAGEM["abertura"])
	abertura.mouse_filter = Control.MOUSE_FILTER_PASS
	coluna.add_child(abertura)

	coluna.add_child(Tema.rotulo("Lances", 13, Tema.TEXTO_FRACO, 500))
	lances = ListaLances.new()
	lances.clicavel = true
	lances.size_flags_vertical = Control.SIZE_EXPAND_FILL
	lances.escolheu.connect(func(n: int): pausar(); ir(n))
	coluna.add_child(lances)

	posicao = Tema.rotulo("", 14, Tema.TEXTO, 500)
	posicao.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	coluna.add_child(posicao)
	barra = HSlider.new()
	barra.name = "Barra"
	barra.step = 1.0
	barra.focus_mode = Control.FOCUS_NONE
	barra.value_changed.connect(_ao_mexer_barra)
	coluna.add_child(barra)

	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 2)
	coluna.add_child(fila)
	for item in [
		["Inicio", "Início", "skip-back"], ["Voltar", "Voltar", "chevron-left"],
		["Tocar", "Tocar", "play"], ["Avancar", "Avançar", "chevron-right"],
		["Fim", "Fim", "skip-forward"],
	]:
		var b := BotaoIcone.new(item[0], item[1], item[2])
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		fila.add_child(b)
		botoes[item[0]] = b
	botoes["Inicio"].pressed.connect(func(): pausar(); ir(0))
	botoes["Voltar"].pressed.connect(voltar)
	botoes["Tocar"].pressed.connect(alternar)
	botoes["Avancar"].pressed.connect(avancar)
	botoes["Fim"].pressed.connect(func(): pausar(); ir(ultimo()))

	velocidade_opcoes = LinhaOpcoes.new("Velocidade")
	velocidade_opcoes.escolheu.connect(func(v): velocidade = float(v); _mostrar_velocidade())
	coluna.add_child(velocidade_opcoes)
	_mostrar_velocidade()

	fechar = Tema.botao("Fechar replay", "normal", "x")
	fechar.name = "Fechar"
	fechar.pressed.connect(func(): comando.emit("fechar_replay", {}))
	coluna.add_child(fechar)


## Mostra o replay (o campo `replay` do estado). Um replay novo começa do início e toca
## sozinho; o mesmo replay de novo (a estrela mudou) só repinta.
func abrir(r: Dictionary) -> void:
	replay = r
	var historico: Array = r.get("historico", [])
	# O replay da tela de fim ganha o id quando a análise grava a partida: continua o mesmo.
	var origem := str(r.get("origem", ""))
	var chave := "%s|%s|%s" % [origem, r.get("id") if origem == "lista" else "", "/".join(PackedStringArray(historico))]
	if chave != _chave:
		_chave = chave
		quadros = r.get("quadros", [])
		titulo.text = str(r.get("titulo", ""))
		titulo.add_theme_color_override(
			"font_color", COR_DO_DESFECHO.get(str(r.get("desfecho", "")), Tema.TEXTO)
		)
		detalhes.text = str(r.get("detalhes", ""))
		var ab := str(r.get("abertura", ""))
		abertura.text = Painel.encurtar(ab, Painel.ABERTURA_MAXIMA)
		abertura.tooltip_text = ab
		abertura.visible = ab != ""
		barra.max_value = maxf(ultimo(), 0.0)
		indice = -1
		ir(0)
		tocando = ultimo() > 0
		_falta = ESPERA_INICIAL_S
		_mostrar_tocar()
	lances.mostrar(historico, indice)
	var pode_marcar = r.get("id") != null
	estrela.visible = pode_marcar
	pintar_estrela(estrela, bool(r.get("favorita")))


## Esquece o replay (fechou).
func limpar() -> void:
	_chave = ""
	quadros = []
	replay = {}
	tocando = false


## O índice da última posição.
func ultimo() -> int:
	return quadros.size() - 1


## Vai para a posição `i` (0 é a inicial). `animar` só vale para o lance seguinte.
func ir(i: int, animar := false) -> void:
	if quadros.is_empty():
		return
	i = clampi(i, 0, ultimo())
	if i == indice:
		return
	animar = animar and i == indice + 1
	indice = i
	lances.mostrar(replay.get("historico", []), indice)
	posicao.text = texto_da_posicao(indice, ultimo())
	barra.set_value_no_signal(indice)
	botoes["Inicio"].disabled = indice == 0
	botoes["Voltar"].disabled = indice == 0
	botoes["Avancar"].disabled = indice == ultimo()
	botoes["Fim"].disabled = indice == ultimo()
	ir_para.emit(indice, animar)
	if indice == ultimo():
		tocando = false
	_mostrar_tocar()


## "Início" na posição inicial; depois, "Lance 3 de 8".
static func texto_da_posicao(i: int, total: int) -> String:
	if i <= 0:
		return "Início · %d lance%s" % [total, "" if total == 1 else "s"]
	return "Lance %d de %d" % [i, total]


func avancar() -> void:
	pausar()
	ir(indice + 1, true)


func voltar() -> void:
	pausar()
	ir(indice - 1)


## Toca ou pausa; no fim, tocar recomeça do início.
func alternar() -> void:
	if tocando:
		pausar()
		return
	if indice >= ultimo():
		ir(0)
	tocando = ultimo() > 0
	_falta = INTERVALO_S / 2.0
	_mostrar_tocar()


func pausar() -> void:
	tocando = false
	_mostrar_tocar()


func _process(delta: float) -> void:
	if not tocando or esperando:
		return
	_falta -= delta * velocidade
	if _falta <= 0.0:
		_falta = INTERVALO_S
		ir(indice + 1, true)


func _mostrar_tocar() -> void:
	var b := botoes["Tocar"] as BotaoIcone
	b.legenda = "Pausar" if tocando else "Tocar"
	b.nome_icone = "pause" if tocando else "play"


func _mostrar_velocidade() -> void:
	velocidade_opcoes.mostrar(VELOCIDADES, velocidade)


func _ao_mexer_barra(valor: float) -> void:
	pausar()
	ir(int(valor))


func _marcar() -> void:
	var id = replay.get("id")
	if id == null:
		return
	comando.emit("marcar_replay", {
		"id": Tema.valor_para_enviar(id), "favorita": not bool(replay.get("favorita")),
	})


## A estrela vazia, ou cheia em lima quando a partida é favorita.
static func pintar_estrela(b: Button, favorita: bool) -> void:
	b.icon = Tema.icone("star-cheia" if favorita else "star", 18)
	b.tooltip_text = "Tirar das favoritas" if favorita else "Guardar nas favoritas"
	Tema.pintar_botao(b, Tema.tipo_do_botao(b))
	if favorita:
		for chave in ["icon_normal_color", "icon_hover_color", "icon_pressed_color", "icon_hover_pressed_color"]:
			b.add_theme_color_override(chave, Tema.LIMA)
	b.set_meta("favorita", favorita)
