class_name RelogiosTabuleiro
extends Control
## Os relógios junto do tabuleiro, para ver o tempo sem tirar os olhos do jogo: o da IA
## logo acima das peças do lado dela, o seu embaixo da borda do seu lado. São pílulas de
## vidro da interface, que seguem o tabuleiro na tela a cada quadro (a câmera gira,
## aproxima e vira). Sem relógio na partida, somem.

## Abaixo disso o tempo fica vermelho.
const SEGUNDOS_POUCOS := 30.0
## A borda de fora da moldura (tabuleiro.gd), com uma folga.
const BORDA := 4.6
## A fileira de trás e o alto da peça mais alta (o rei), para o relógio da IA ficar acima.
const FILEIRA_DE_TRAS := 3.5
const ACIMA_DO_REI := 0.2
## Distância entre o relógio e o tabuleiro (ou as peças), e até a beira da tela.
const VAO := 10.0
const MARGEM := 12.0
## Com os relógios, o tabuleiro sobe esses pixels na tela (CameraOrbital.subida_px): na
## câmera de sempre a borda do seu lado fica quase na beira da tela.
const SUBIDA_DO_TABULEIRO := 34.0

var ia: PanelContainer
var voce: PanelContainer
var tempo_ia: Label
var tempo_voce: Label
## A câmera da cena; sem ela (nos testes), os relógios não se mexem.
var camera: Camera3D
var cor_jogador := "brancas"
## Quanto da direita da tela o painel ocupa (px da interface), para não ficar embaixo dele.
var ocupado_a_direita := 0.0


func _init() -> void:
	name = "Relogios"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var montado := _pilula("RelogioIA", "bot", "IA")
	ia = montado[0]
	tempo_ia = montado[1]
	montado = _pilula("RelogioVoce", "user", "Você")
	voce = montado[0]
	tempo_voce = montado[1]
	visible = false


## Uma pílula: ícone, nome pequeno e o tempo em números grandes. Devolve [pílula, tempo].
func _pilula(nome_no: String, nome_icone: String, nome: String) -> Array:
	var pilula := PanelContainer.new()
	pilula.name = nome_no
	pilula.mouse_filter = Control.MOUSE_FILTER_IGNORE
	Tema.vidro(pilula)
	add_child(pilula)
	var linha := HBoxContainer.new()
	linha.add_theme_constant_override("separation", 10)
	pilula.add_child(linha)
	var icone := TextureRect.new()
	icone.texture = Tema.icone(nome_icone, 18)
	icone.modulate = Tema.TEXTO_FRACO
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	icone.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	linha.add_child(icone)
	var rotulo := Tema.rotulo(nome, 13, Tema.TEXTO_FRACO, 500)
	rotulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	rotulo.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	linha.add_child(rotulo)
	var tempo := Tema.rotulo("", 30, Tema.TEXTO, 300)
	tempo.autowrap_mode = TextServer.AUTOWRAP_OFF
	tempo.custom_minimum_size.x = 78  # "10:00" sem a pílula mudar de largura
	tempo.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	linha.add_child(tempo)
	_pintar(pilula, false)
	return [pilula, tempo]


## Quem joga agora ganha a borda violeta, como o cartão do painel.
static func _pintar(pilula: PanelContainer, ativo: bool) -> void:
	var s := Tema.caixa(Tema.GRAFITE, Tema.BORDA, Tema.RAIO_PILULA, 0)
	s.content_margin_left = 16
	s.content_margin_right = 18
	s.content_margin_top = 4
	s.content_margin_bottom = 4
	if ativo:
		s.bg_color = Color(Tema.VIOLETA, 0.2).blend(Color(Tema.GRAFITE, 0.8))
		s.border_color = Color(Tema.VIOLETA, 0.9)
		s.set_border_width_all(2)
	pilula.add_theme_stylebox_override("panel", s)
	pilula.set_meta("ativo", ativo)


## 605.3 → "10:05"; abaixo de 20 s mostra os décimos ("9.4").
static func texto_do_relogio(segundos: float) -> String:
	var s := maxf(segundos, 0.0)
	if s < 20.0:
		return "%.1f" % (floorf(s * 10.0) / 10.0)
	var inteiro := int(s)
	return "%d:%02d" % [floori(inteiro / 60.0), inteiro % 60]


## Mostra os relógios da partida (o dicionário `partida` do estado).
func mostrar(p: Dictionary) -> void:
	var r = p.get("relogios")
	visible = r is Dictionary
	if not visible:
		return
	cor_jogador = str(p.get("cor_jogador", "brancas"))
	var fim = p.get("fim")
	var pensando: bool = bool(p.get("pensando")) and fim == null
	_mostrar_tempo(ia, tempo_ia, float(r["ia"]), pensando)
	_mostrar_tempo(voce, tempo_voce, float(r["jogador"]), fim == null and not pensando and bool(p.get("vez_do_jogador")))


func _mostrar_tempo(pilula: PanelContainer, rotulo: Label, segundos: float, ativo: bool) -> void:
	rotulo.text = texto_do_relogio(segundos)
	var cor := Tema.VERMELHO if segundos < SEGUNDOS_POUCOS else (Tema.TEXTO if ativo else Tema.TEXTO_FRACO)
	rotulo.add_theme_color_override("font_color", cor)
	if pilula.get_meta("ativo", false) != ativo:
		_pintar(pilula, ativo)


## +1 se você joga de brancas (o seu lado é o z positivo da cena), -1 de pretas.
static func lado(cor: String) -> float:
	return 1.0 if cor == "brancas" else -1.0


## Onde fica uma caixa de `tamanho` acima de todos os `pontos` (na tela), centrada em
## `centro_x`, dentro da tela menos a parte da direita ocupada.
static func acima(pontos: Array, centro_x: float, tamanho: Vector2, tela: Vector2, direita := 0.0) -> Vector2:
	var topo := INF
	for ponto in pontos:
		topo = minf(topo, ponto.y)
	return _dentro(Vector2(centro_x - tamanho.x / 2.0, topo - VAO - tamanho.y), tamanho, tela, direita)


## Onde fica uma caixa de `tamanho` logo abaixo de `ponto` (na tela), centrada nele.
static func abaixo(ponto: Vector2, tamanho: Vector2, tela: Vector2, direita := 0.0) -> Vector2:
	return _dentro(Vector2(ponto.x - tamanho.x / 2.0, ponto.y + VAO), tamanho, tela, direita)


static func _dentro(pos: Vector2, tamanho: Vector2, tela: Vector2, direita: float) -> Vector2:
	return Vector2(
		clampf(pos.x, MARGEM, maxf(tela.x - direita - MARGEM - tamanho.x, MARGEM)),
		clampf(pos.y, MARGEM, maxf(tela.y - MARGEM - tamanho.y, MARGEM)),
	)


func _process(_delta: float) -> void:
	if visible and camera != null and camera.is_inside_tree():
		posicionar()


## Põe os relógios no lugar pela câmera de agora.
func posicionar() -> void:
	var tela := get_viewport_rect().size
	var l := lado(cor_jogador)
	var tras_da_ia := Vector3(0.0, Xadrez.ALTURA_PECA["k"] + ACIMA_DO_REI, -FILEIRA_DE_TRAS * l)
	var borda_da_ia := Vector3(0.0, 0.0, -BORDA * l)
	var borda_sua := Vector3(0.0, 0.0, BORDA * l)
	ia.visible = not (camera.is_position_behind(tras_da_ia) or camera.is_position_behind(borda_da_ia))
	voce.visible = not camera.is_position_behind(borda_sua)
	if ia.visible:
		var na_borda := camera.unproject_position(borda_da_ia)
		ia.position = acima(
			[camera.unproject_position(tras_da_ia), na_borda], na_borda.x, ia.size, tela, ocupado_a_direita
		)
	if voce.visible:
		voce.position = abaixo(camera.unproject_position(borda_sua), voce.size, tela, ocupado_a_direita)


## O retângulo do seu relógio na tela, ou vazio se ele não aparece (o balão desvia dele).
func retangulo_do_seu() -> Rect2:
	if not visible or not voce.visible:
		return Rect2()
	return Rect2(voce.position, voce.size)
