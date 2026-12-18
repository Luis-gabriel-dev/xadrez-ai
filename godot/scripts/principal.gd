class_name Principal
extends Node3D
## A cena do jogo: liga a conexão ao tabuleiro, às peças e à câmera.
## Toda decisão é do Python; aqui só se desenha o estado e se repassa o clique.
##
## Abre com a porta do servidor depois de "--":
##   godot --path godot -- --porta 50123

@onready var conexao: Conexao = $Conexao
@onready var tabuleiro: Tabuleiro = $Tabuleiro
@onready var pecas: Pecas = $Pecas
@onready var camera: CameraOrbital = $Camera
@onready var situacao: Label = $HUD/Situacao
@onready var ambiente: WorldEnvironment = $Ambiente

## Leva as peças de um lance ao outro (scripts/animacoes.gd).
var animacoes := Animacoes.new()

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
	add_child(animacoes)
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	get_viewport().size_changed.connect(_acertar_estrelas_do_ceu)
	_acertar_estrelas_do_ceu()
	var porta := porta_dos_argumentos(OS.get_cmdline_user_args(), OS.get_environment("XADREZ_PORTA"))
	if porta > 0:
		situacao.text = "Conectando..."
		conexao.conectar(porta)
	else:
		situacao.text = "Sem servidor: rode xadrez-servidor e abra a Godot com -- --porta N"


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
	var altura := get_viewport().get_visible_rect().size.y
	ceu.set_shader_parameter("tamanho_pixel", angulo_do_pixel(camera.camera.fov, int(altura)))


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


func _ao_receber(novo: Dictionary) -> void:
	estado = novo
	var p := partida()
	if p.is_empty():
		_mostrar_inicial()
	else:
		_mostrar_partida(p)


func _mostrar_partida(p: Dictionary) -> void:
	if p["versao_tabuleiro"] != _versao_tabuleiro:
		var primeira: bool = _versao_tabuleiro == null
		_versao_tabuleiro = p["versao_tabuleiro"]
		if primeira:
			animacoes.sincronizar_ja(p["fen"])
		else:
			animacoes.receber(p["fen"], p.get("ultimo_lance"))
	tabuleiro.mostrar(p)
	if p["cor_jogador"] != _cor_da_camera:
		camera.olhar_de(p["cor_jogador"], _cor_da_camera == "")
		_cor_da_camera = p["cor_jogador"]
	var texto: String = p["situacao"]
	if p.get("pensando"):
		texto += "..."
	situacao.text = texto


func _mostrar_inicial() -> void:
	# A tela inicial de verdade vem com o painel; por enquanto, Enter começa.
	_versao_tabuleiro = null
	_cor_da_camera = ""
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	tabuleiro.mostrar({})
	situacao.text = "Aperte Enter para jogar"


func _ao_cair() -> void:
	situacao.text = "Sem conexão com o jogo."


func _unhandled_input(evento: InputEvent) -> void:
	if evento is InputEventMouseButton and evento.pressed:
		if evento.button_index == MOUSE_BUTTON_LEFT and not partida().is_empty():
			clicar(casa_na_tela(evento.position))
	elif evento is InputEventKey and evento.pressed and not evento.echo:
		match evento.keycode:
			KEY_ENTER, KEY_KP_ENTER:
				if estado.get("tela") == "inicial":
					conexao.enviar("jogar")
			KEY_ESCAPE:
				if not partida().is_empty():
					clicar("")
			KEY_V:
				camera.virar()
