class_name Principal
extends Node3D
## A cena do jogo: liga a conexão ao tabuleiro, às peças, à câmera e à interface.
## Toda decisão é do Python; aqui só se desenha o estado e se repassa o clique.
##
## Abre com a porta do servidor depois de "--":
##   godot --path godot -- --porta 50123
## Com --captura=arquivo.png (e --cliques=e2,e4,...), salva a tela e fecha (captura.gd).

@onready var conexao: Conexao = $Conexao
@onready var tabuleiro: Tabuleiro = $Tabuleiro
@onready var pecas: Pecas = $Pecas
@onready var camera: CameraOrbital = $Camera
@onready var ambiente: WorldEnvironment = $Ambiente
## Só a linha da conexão ("Conectando...", "Sem conexão"); some quando o estado chega.
@onready var aviso_conexao: Label = $HUD/Situacao

## Leva as peças de um lance ao outro (scripts/animacoes.gd).
var animacoes := Animacoes.new()
var sons: Sons
## A interface (scripts/interface/), toda dentro de `interface`, com o tema do espaço.
var interface := Control.new()
var painel := Painel.new()
var balao := Balao.new()
var dialogos := Dialogos.new()
var tela_inicial := TelaInicial.new()
var tela_fim := TelaFim.new()
## O anúncio grande do fim ("Xeque-mate!"), antes da tela de fim.
var anuncio := AnuncioFim.new()
var tela_progresso := TelaProgresso.new()
## A lista de replays (tela inicial) e o painel do replay aberto (no lugar do painel).
var tela_replays := TelaReplays.new()
var painel_replay := PainelReplay.new()
var relogios := RelogiosTabuleiro.new()
## Esconde e mostra o painel (também a tecla P).
var botao_painel := Button.new()

## O último estado recebido, inteiro.
var estado: Dictionary = {}
var _versao_tabuleiro = null
var _cor_da_camera := ""
## O fim da partida na tela: "" (sem fim), "esperando" (a última peça ainda anda),
## "anunciando" (o anúncio está na tela) ou "pronta" (a tela de fim aparece).
var _fase_fim := ""
var _espera_anuncio := 0.0
## Depois que a última peça pousa, um respiro antes do anúncio.
const PAUSA_ANTES_DO_ANUNCIO := 0.35
## Se um replay está na tela, e a câmera de antes dele (para voltar ao fechar).
var em_replay := false
var _camera_antes := {}
## O replay vindo da lista começa olhando de cima, para ver todas as peças.
const ELEVACAO_REPLAY := 85.0
const DISTANCIA_REPLAY := 14.5


func _ready() -> void:
	camera.luzes = $Luzes
	var som := Sons.opcoes_dos_argumentos(OS.get_cmdline_user_args())
	sons = Sons.new(som["pasta"])
	conexao.estado_recebido.connect(_ao_receber)
	conexao.erro_recebido.connect(func(m: String): push_warning("servidor: " + m))
	conexao.caiu.connect(_ao_cair)
	animacoes.name = "Animacoes"
	animacoes.pecas = pecas
	animacoes.pousou.connect(func(nomes: Array): sons.tocar(nomes))
	add_child(animacoes)
	add_child(sons)
	sons.ligado = som["ligado"]
	sons.volume = som["volume"]
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	_montar_interface()
	get_viewport().size_changed.connect(_acertar_estrelas_do_ceu)
	_acertar_estrelas_do_ceu()
	var captura := Captura.opcoes_dos_argumentos(OS.get_cmdline_user_args())
	if not captura.is_empty():
		add_child(Captura.new(self, captura["arquivo"], captura["acoes"]))
	var porta := porta_dos_argumentos(OS.get_cmdline_user_args(), OS.get_environment("XADREZ_PORTA"))
	if porta > 0:
		aviso_conexao.text = "Conectando..."
		conexao.conectar(porta)
	else:
		aviso_conexao.text = "Sem servidor: rode xadrez-servidor e abra a Godot com -- --porta N"


func _montar_interface() -> void:
	interface.name = "Interface"
	interface.theme = Tema.criar()
	interface.set_anchors_preset(Control.PRESET_FULL_RECT)
	# A raiz não pega o mouse: o clique fora dos painéis vai para o tabuleiro.
	interface.mouse_filter = Control.MOUSE_FILTER_IGNORE
	$HUD.add_child(interface)
	for parte in [relogios, balao, dialogos, painel, painel_replay, botao_painel, anuncio, tela_fim, tela_inicial, tela_replays, tela_progresso]:
		interface.add_child(parte)
		parte.visible = false
		if parte.has_signal("comando"):
			parte.comando.connect(_comando)
	relogios.camera = camera.camera
	botao_painel.name = "BotaoPainel"
	botao_painel.focus_mode = Control.FOCUS_NONE
	botao_painel.custom_minimum_size = Vector2(44, 44)
	botao_painel.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	Tema.pintar_botao(botao_painel, "normal")
	for estado in ["normal", "hover", "pressed"]:
		var s := botao_painel.get_theme_stylebox(estado) as StyleBoxFlat
		s.content_margin_left = 0
		s.content_margin_right = 0
	Tema.animar_clique(botao_painel)
	botao_painel.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	botao_painel.pressed.connect(alternar_painel)
	_acertar_painel(false)
	painel.virar.connect(camera.virar)
	anuncio.terminou.connect(_ao_terminar_anuncio)
	tela_fim.minimizou.connect(_ao_minimizar)
	painel_replay.ir_para.connect(_mostrar_quadro)
	painel.alternar_som.connect(func(): painel.mostrar_som(sons.alternar()))
	painel.mostrar_som(sons.ligado)


## A porta vem de "-- --porta N". Sem ela, da variável de ambiente XADREZ_PORTA, que serve
## para rodar pelo editor (que não repassa argumentos) durante o desenvolvimento.
static func porta_dos_argumentos(argumentos: PackedStringArray, ambiente := "") -> int:
	for i in argumentos.size():
		var a := argumentos[i]
		if a.begins_with("--porta="):
			return int(a.substr(len("--porta=")))
		if a == "--porta" and i + 1 < argumentos.size():
			return int(argumentos[i + 1])
	return int(ambiente) if ambiente.is_valid_int() else 0


## O ângulo (radianos) que um pixel cobre na vertical. O céu usa para desenhar as
## estrelas com o tamanho de um ou dois pixels em qualquer janela.
static func angulo_do_pixel(fov_graus: float, altura: int) -> float:
	return 2.0 * tan(deg_to_rad(fov_graus) / 2.0) / maxf(altura, 1.0)


func _acertar_estrelas_do_ceu() -> void:
	var ceu := ambiente.environment.sky.sky_material as ShaderMaterial
	# A altura de verdade da janela: com a interface esticada (canvas_items), a área
	# visível é medida em pixels da interface, não da tela.
	var altura := get_window().size.y
	ceu.set_shader_parameter("tamanho_pixel", angulo_do_pixel(camera.camera.fov, altura))


## O estado da partida, ou {} na tela inicial.
func partida() -> Dictionary:
	if estado.get("tela") == "partida" and estado.get("partida") is Dictionary:
		return estado["partida"]
	return {}


## A casa sob um ponto da tela (a peça na frente ganha do tabuleiro), ou "".
func casa_na_tela(ponto: Vector2) -> String:
	var cam := camera.camera
	return Xadrez.casa_do_raio(
		cam.project_ray_origin(ponto), cam.project_ray_normal(ponto), pecas.letras()
	)


## Manda o clique numa casa; "" solta a peça escolhida.
func clicar(casa: String) -> void:
	var valor: Variant = null
	if casa != "":
		valor = casa
	conexao.enviar("clicar", {"casa": valor})


## Um botão da interface vira um comando para o servidor; `sair` também fecha a janela.
func _comando(nome: String, campos: Dictionary) -> void:
	conexao.enviar(nome, campos)
	if nome == "sair":
		# Dá um instante para o "sair" ir embora antes de fechar.
		get_tree().create_timer(0.2).timeout.connect(get_tree().quit)


func _ao_receber(novo: Dictionary) -> void:
	estado = novo
	aviso_conexao.visible = false
	var nomes_sons: Array = novo.get("sons", [])
	var p := partida()
	var r = novo.get("replay")
	var replay_pronto: bool = r is Dictionary and r.get("quadros") is Array
	if replay_pronto:
		_mostrar_replay(r)
		sons.tocar(nomes_sons)
	else:
		if em_replay:
			_sair_do_replay()
		if p.is_empty():
			var inicial = novo.get("inicial")
			_mostrar_inicial(inicial if inicial is Dictionary else {})
			sons.tocar(nomes_sons)
		else:
			_mostrar_partida(p, nomes_sons)
	var lista = novo.get("replays")
	tela_replays.visible = lista is Dictionary and not replay_pronto
	if tela_replays.visible:
		tela_replays.mostrar(lista, r)
	var prog = novo.get("progresso")
	tela_progresso.visible = prog is Dictionary
	if prog is Dictionary:
		tela_progresso.mostrar(prog)


func _mostrar_partida(p: Dictionary, nomes_sons: Array) -> void:
	var primeira: bool = _versao_tabuleiro == null
	if p["versao_tabuleiro"] != _versao_tabuleiro:
		_versao_tabuleiro = p["versao_tabuleiro"]
		if primeira:
			animacoes.sincronizar_ja(p["fen"])
			sons.tocar(nomes_sons)
		else:
			# O som do lance toca quando a peça pousa.
			animacoes.receber(p["fen"], p.get("ultimo_lance"), nomes_sons)
	else:
		sons.tocar(nomes_sons)
	tabuleiro.mostrar(p)
	if p["cor_jogador"] != _cor_da_camera:
		camera.olhar_de(p["cor_jogador"], _cor_da_camera == "")
		_cor_da_camera = p["cor_jogador"]
	var fim = p.get("fim")
	# No fim o painel volta: a tela de fim conta com ele ao lado (minimizada, não).
	if fim is Dictionary and painel.escondido and not tela_fim.minimizada:
		painel.esconder(false)
	tela_inicial.visible = false
	painel.visible = true
	painel.mostrar(p)
	botao_painel.visible = not fim is Dictionary or tela_fim.minimizada
	_acertar_painel(true)
	relogios.mostrar(p)
	camera.subida_px = RelogiosTabuleiro.SUBIDA_DO_TABULEIRO if relogios.visible else 0.0
	balao.mostrar(p.get("mensagens", []))
	dialogos.visible = true
	dialogos.mostrar(p)
	_mostrar_fim(fim, primeira)


## O fim chega em três tempos: a última peça pousa, o anúncio aparece e some, e a tela de
## fim aparece devagar. Quem conecta com a partida já acabada vê a tela de fim direto.
func _mostrar_fim(fim: Variant, primeira: bool) -> void:
	if not fim is Dictionary:
		_fase_fim = ""
		tela_fim.visible = false
		anuncio.pular()
		return
	tela_fim.mostrar(fim)
	if _fase_fim == "":
		if primeira:
			_fase_fim = "pronta"
		else:
			_fase_fim = "esperando"
			_espera_anuncio = PAUSA_ANTES_DO_ANUNCIO
	tela_fim.visible = _fase_fim == "pronta"


func _ao_terminar_anuncio() -> void:
	if _fase_fim != "anunciando":
		return
	_fase_fim = "pronta"
	tela_fim.aparecer()


func _ao_minimizar(sim: bool) -> void:
	botao_painel.visible = sim or not partida().get("fim") is Dictionary
	if not sim and painel.escondido:
		painel.esconder(false)
	_acertar_painel(true)


## Se o fim ainda está chegando (a última peça, o anúncio ou a tela de fim aparecendo).
func animando_fim() -> bool:
	return _fase_fim == "esperando" or _fase_fim == "anunciando" or tela_fim.animando()


func _mostrar_inicial(inicial: Dictionary) -> void:
	_versao_tabuleiro = null
	_fase_fim = ""
	anuncio.pular()
	_cor_da_camera = ""
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	tabuleiro.mostrar({})
	camera.deslocamento_px = 0.0
	camera.subida_px = 0.0
	for parte in [painel, dialogos, tela_fim, relogios, botao_painel]:
		parte.visible = false
	balao.limpar()
	tela_fim.limpar()
	tela_inicial.visible = true
	tela_inicial.mostrar(inicial)


## O replay toma o lugar da partida (ou da tela inicial): o painel do replay à direita, o
## tabuleiro na posição escolhida nele, e o resto escondido.
func _mostrar_replay(r: Dictionary) -> void:
	if not em_replay:
		em_replay = true
		anuncio.pular()
		_camera_antes = {
			"azimute": camera.azimute, "elevacao": camera.elevacao, "distancia": camera.distancia,
		}
		if r.get("origem") == "lista":
			camera.olhar_de(str(r.get("cor_jogador", "brancas")))
			camera.elevacao = ELEVACAO_REPLAY
			camera.distancia = DISTANCIA_REPLAY
		for parte in [tela_inicial, painel, dialogos, relogios, balao, botao_painel, tela_fim]:
			parte.visible = false
	painel_replay.visible = true
	painel_replay.abrir(r)
	camera.deslocamento_px = (Painel.LARGURA + Painel.MARGEM) / 2.0
	camera.subida_px = 0.0


## A posição `indice` do replay no tabuleiro: o lance seguinte anda (com o som dele ao
## pousar); qualquer outro pulo vai direto.
func _mostrar_quadro(indice: int, animar: bool) -> void:
	var quadros: Array = painel_replay.quadros
	if indice < 0 or indice >= quadros.size():
		return
	var q: Dictionary = quadros[indice]
	if animar:
		var som = q.get("som")
		animacoes.receber(q["fen"], q.get("ultimo_lance"), [som] if som is String else [])
	else:
		animacoes.sincronizar_ja(q["fen"])
	tabuleiro.mostrar(q)


## Fecha o replay: a câmera volta para onde estava e a partida (ou a tela inicial) volta
## a ser desenhada do zero.
func _sair_do_replay() -> void:
	em_replay = false
	painel_replay.visible = false
	painel_replay.limpar()
	if not _camera_antes.is_empty():
		camera.azimute = _camera_antes["azimute"]
		camera.elevacao = _camera_antes["elevacao"]
		camera.distancia = _camera_antes["distancia"]
	_versao_tabuleiro = null


## Esconde o painel da direita, ou o traz de volta.
func alternar_painel() -> void:
	painel.esconder(not painel.escondido)
	_acertar_painel(true)


## O que depende do painel aparecer: o botão (ao lado dele ou no canto), a câmera, os
## diálogos e os relógios.
func _acertar_painel(animar: bool) -> void:
	var ocupado := painel.ocupado()
	var direita := -(ocupado + 8.0) if ocupado > 0.0 else -float(Painel.MARGEM)
	botao_painel.icon = Tema.icone("panel-right-open" if painel.escondido else "panel-right-close", 20)
	botao_painel.tooltip_text = "Mostrar o painel (P)" if painel.escondido else "Esconder o painel (P)"
	if animar and botao_painel.is_inside_tree() and not is_equal_approx(botao_painel.offset_right, direita):
		var t := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		t.tween_property(botao_painel, "offset_left", direita - 44.0, 0.25)
		t.tween_property(botao_painel, "offset_right", direita, 0.25)
	elif not animar:
		botao_painel.offset_left = direita - 44.0
		botao_painel.offset_right = direita
	botao_painel.offset_top = Painel.MARGEM
	botao_painel.offset_bottom = Painel.MARGEM + 44.0
	if not partida().is_empty():
		camera.deslocamento_px = ocupado / 2.0
	dialogos.offset_right = -ocupado
	relogios.ocupado_a_direita = ocupado


func _process(delta: float) -> void:
	painel_replay.esperando = animacoes.ocupada()
	if _fase_fim == "esperando":
		if animacoes.ocupada():
			_espera_anuncio = PAUSA_ANTES_DO_ANUNCIO
		else:
			_espera_anuncio -= delta
			if _espera_anuncio <= 0.0:
				var fim = partida().get("fim")
				_fase_fim = "anunciando"
				anuncio.anunciar(fim.get("anuncio", {}) if fim is Dictionary else {})
	# O balão desvia do seu relógio (afina ao lado dele ou sobe acima dele).
	var encaixe := Balao.encaixe(relogios.retangulo_do_seu(), interface.get_viewport_rect().size.y)
	balao.encaixar(encaixe.x, encaixe.y)


func _ao_cair() -> void:
	aviso_conexao.text = "Sem conexão com o jogo."
	aviso_conexao.visible = true


func _unhandled_input(evento: InputEvent) -> void:
	if evento is InputEventMouseButton and evento.pressed:
		# Depois do fim as peças não mexem (nem com a tela de fim minimizada).
		var p := partida()
		if evento.button_index == MOUSE_BUTTON_LEFT and not em_replay and not p.is_empty() and not p.get("fim") is Dictionary:
			clicar(casa_na_tela(evento.position))
	elif evento is InputEventKey and evento.pressed and em_replay:
		_tecla_do_replay(evento)
	elif evento is InputEventKey and evento.pressed and not evento.echo:
		match evento.keycode:
			KEY_ENTER, KEY_KP_ENTER:
				if estado.get("tela") == "inicial" and not tela_progresso.visible and not tela_replays.visible:
					conexao.enviar("jogar")
			KEY_ESCAPE:
				if tela_progresso.visible:
					conexao.enviar("fechar_progresso")
				elif tela_replays.visible:
					conexao.enviar("fechar_replays")
				elif tela_fim.visible and tela_fim.minimizada:
					tela_fim.minimizar(false)
				elif not partida().is_empty():
					clicar("")
			KEY_V:
				camera.virar()
			KEY_P:
				if botao_painel.visible:
					alternar_painel()


## As teclas do replay: setas andam (segurar repete), espaço toca e pausa, Home e End vão
## ao começo e ao fim, Esc fecha e V vira o tabuleiro.
func _tecla_do_replay(evento: InputEventKey) -> void:
	match evento.keycode:
		KEY_RIGHT:
			painel_replay.avancar()
		KEY_LEFT:
			painel_replay.voltar()
		KEY_SPACE:
			if not evento.echo:
				painel_replay.alternar()
		KEY_HOME:
			painel_replay.pausar()
			painel_replay.ir(0)
		KEY_END:
			painel_replay.pausar()
			painel_replay.ir(painel_replay.ultimo())
		KEY_ESCAPE:
			if not evento.echo:
				conexao.enviar("fechar_replay")
		KEY_V:
			if not evento.echo:
				camera.virar()
