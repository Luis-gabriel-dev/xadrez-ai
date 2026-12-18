class_name Pecas
extends Node3D
## As peças em cima do tabuleiro. São só um reflexo do FEN: `sincronizar` cria, troca e
## tira o que mudou. Os formatos vêm de godot/modelos/ (ferramentas/preparar_pecas.gd).

const MALHAS := {
	"p": preload("res://modelos/peao.res"),
	"r": preload("res://modelos/torre.res"),
	"n": preload("res://modelos/cavalo.res"),
	"b": preload("res://modelos/bispo.res"),
	"q": preload("res://modelos/dama.res"),
	"k": preload("res://modelos/rei.res"),
}

## Vidro com a galáxia dentro (shaders/vidro_galaxia.gdshader; docs/VISUAL.md).
const VIDRO := preload("res://shaders/vidro_galaxia.gdshader")
## Brancas: vidro claro e transparente, galáxia azul e rosa bem viva.
const BRANCA := {
	"cor_vidro": Color(0.7, 0.75, 0.9),
	"opacidade": 0.12,
	"cor_borda": Color(0.7, 0.8, 1.0),
	"brilho_borda": 0.6,
	"cor_azul": Color(0.1, 0.45, 1.0),
	"cor_rosa": Color(1.0, 0.3, 0.7),
	"brilho_galaxia": 1.4,
	"densidade_galaxia": 1.0,
	"brilho_estrelas": 5.0,
	"chance_fina": 0.4,
	"rugosidade": 0.03,
}
## Pretas: vidro fumê, mais escuro e menos transparente, galáxia mais apagada.
const PRETA := {
	"cor_vidro": Color(0.01, 0.008, 0.02),
	"opacidade": 0.88,
	"cor_borda": Color(0.4, 0.25, 0.85),
	"brilho_borda": 0.45,
	"cor_azul": Color(0.04, 0.12, 0.45),
	"cor_rosa": Color(0.4, 0.08, 0.3),
	"brilho_galaxia": 0.7,
	"densidade_galaxia": 0.8,
	"brilho_estrelas": 1.2,
	"rugosidade": 0.05,
}

var _nos := {}  # casa -> Node3D
var _letras := {}  # casa -> letra do FEN

static var _materiais := {}


## Deixa as peças iguais à FEN, cada uma parada no centro da sua casa.
func sincronizar(fen: String) -> void:
	var novas := Xadrez.pecas_da_fen(fen)
	for casa in _nos.keys():
		if novas.get(casa, "") != _letras[casa]:
			_nos[casa].queue_free()
			_nos.erase(casa)
			_letras.erase(casa)
	for casa in novas:
		if not _nos.has(casa):
			var no := criar_peca(novas[casa], semente_da_casa(casa))
			no.name = "Peca_" + casa
			add_child(no)
			_nos[casa] = no
			_letras[casa] = novas[casa]
		# Uma animação interrompida pode ter deixado a peça no meio do caminho.
		_nos[casa].position = Xadrez.casa_para_pos(casa)
		_nos[casa].scale = Vector3.ONE


## Passa a peça de `de` para `para` (só a conta de onde ela está; quem a leva até lá é
## a animação). Devolve o nó.
func mover(de: String, para: String) -> Node3D:
	var no: Node3D = _nos[de]
	_nos.erase(de)
	_nos[para] = no
	_letras[para] = _letras[de]
	_letras.erase(de)
	no.name = "Peca_" + para
	return no


## Tira a peça da conta sem apagar o nó, para a animação da captura; quem chama apaga depois.
func retirar(casa: String) -> Node3D:
	var no: Node3D = _nos[casa]
	_nos.erase(casa)
	_letras.erase(casa)
	no.name = "Saindo_" + casa
	return no


## {casa: letra} do que está desenhado agora.
func letras() -> Dictionary:
	return _letras.duplicate()


func no_em(casa: String) -> Node3D:
	return _nos.get(casa)


## Uma semente fixa por casa de origem, entre 0 e 1: a galáxia da peça não muda quando ela anda.
static func semente_da_casa(casa: String) -> float:
	return float(absi(hash(casa)) % 1000) / 1000.0


static func criar_peca(letra: String, semente := 0.0) -> Node3D:
	var branca := letra == letra.to_upper()
	var tipo := letra.to_lower()
	var raiz := Node3D.new()
	var corpo := MeshInstance3D.new()
	corpo.name = "Corpo"
	corpo.mesh = MALHAS[tipo]
	corpo.material_override = material(branca)
	corpo.set_instance_shader_parameter("semente", semente)
	corpo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# Vidro transparente não projeta sombra; uma cópia invisível só para a sombra.
	var sombra := MeshInstance3D.new()
	sombra.name = "Sombra"
	sombra.mesh = corpo.mesh
	sombra.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
	corpo.add_child(sombra)
	# No modelo o cavalo olha para +z; o branco precisa olhar para as pretas (-z).
	if tipo == "n" and branca:
		corpo.rotation_degrees.y = 180.0
	raiz.add_child(corpo)
	return raiz


## O material de vidro de uma cor (um só para todas as peças dela).
static func material(branca: bool) -> ShaderMaterial:
	if not _materiais.has(branca):
		var m := ShaderMaterial.new()
		m.shader = VIDRO
		var parametros: Dictionary = BRANCA if branca else PRETA
		for nome in parametros:
			m.set_shader_parameter(nome, parametros[nome])
		_materiais[branca] = m
	return _materiais[branca]
