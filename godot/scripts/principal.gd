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
var sons := Sons.new()
## A interface (scripts/interface/), toda dentro de `interface`, com o tema do espaço.
var interface := Control.new()
var painel := Painel.new()
var balao := Balao.new()
var dialogos := Dialogos.new()
var tela_inicial := TelaInicial.new()
var tela_fim := TelaFim.new()
var tela_progresso := TelaProgresso.new()

## O último estado recebido, inteiro.
var estado: Dictionary = {}
var _versao_tabuleiro = null
var _cor_da_camera := ""


func _ready() -> void:
	conexao.estado_recebido.connect(_ao_receber)
	conexao.erro_recebido.connect(func(m: String): push_warning("servidor: " + m))
	conexao.caiu.connect(_ao_cair)
	animacoes.name = "Animacoes"
	animacoes.pecas = pecas
	animacoes.pousou.connect(func(nomes: Array): sons.tocar(nomes))
	add_child(animacoes)
	add_child(sons)
	var som := Sons.opcoes_dos_argumentos(OS.get_cmdline_user_args())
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
	for parte in [balao, dialogos, painel, tela_fim, tela_inicial, tela_progresso]:
		interface.add_child(parte)
		parte.visible = false
		if parte.has_signal("comando"):
			parte.comando.connect(_comando)
	painel.virar.connect(camera.virar)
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
	if p.is_empty():
		var inicial = novo.get("inicial")
		_mostrar_inicial(inicial if inicial is Dictionary else {})
		sons.tocar(nomes_sons)
	else:
		_mostrar_partida(p, nomes_sons)
	var prog = novo.get("progresso")
	tela_progresso.visible = prog is Dictionary
	if prog is Dictionary:
		tela_progresso.mostrar(prog)


func _mostrar_partida(p: Dictionary, nomes_sons: Array) -> void:
	if p["versao_tabuleiro"] != _versao_tabuleiro:
		var primeira: bool = _versao_tabuleiro == null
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
	camera.deslocamento_px = (Painel.LARGURA + Painel.MARGEM) / 2.0
	tela_inicial.visible = false
	painel.visible = true
	painel.mostrar(p)
	balao.mostrar(p.get("mensagens", []))
	dialogos.visible = true
	dialogos.mostrar(p)
	var fim = p.get("fim")
	tela_fim.visible = fim is Dictionary
	if fim is Dictionary:
		tela_fim.mostrar(fim)


func _mostrar_inicial(inicial: Dictionary) -> void:
	_versao_tabuleiro = null
	_cor_da_camera = ""
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	tabuleiro.mostrar({})
	camera.deslocamento_px = 0.0
	for parte in [painel, dialogos, tela_fim]:
		parte.visible = false
	balao.limpar()
	tela_fim.limpar()
	tela_inicial.visible = true
	tela_inicial.mostrar(inicial)


func _ao_cair() -> void:
	aviso_conexao.text = "Sem conexão com o jogo."
	aviso_conexao.visible = true


func _unhandled_input(evento: InputEvent) -> void:
	if evento is InputEventMouseButton and evento.pressed:
		if evento.button_index == MOUSE_BUTTON_LEFT and not partida().is_empty():
			clicar(casa_na_tela(evento.position))
	elif evento is InputEventKey and evento.pressed and not evento.echo:
		match evento.keycode:
			KEY_ENTER, KEY_KP_ENTER:
				if estado.get("tela") == "inicial" and not tela_progresso.visible:
					conexao.enviar("jogar")
			KEY_ESCAPE:
				if tela_progresso.visible:
					conexao.enviar("fechar_progresso")
				elif not partida().is_empty():
					clicar("")
			KEY_V:
				camera.virar()
