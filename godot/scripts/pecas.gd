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

## Materiais provisórios (pérola e ônix) até o vidro com a galáxia (docs/VISUAL.md).
const BRANCA := Color(0.90, 0.90, 0.95)
const PRETA := Color(0.05, 0.05, 0.07)

var _nos := {}  # casa -> Node3D
var _letras := {}  # casa -> letra do FEN

static var _materiais := {}


func sincronizar(fen: String) -> void:
	var novas := Xadrez.pecas_da_fen(fen)
	for casa in _nos.keys():
		if novas.get(casa, "") != _letras[casa]:
			_nos[casa].queue_free()
			_nos.erase(casa)
			_letras.erase(casa)
	for casa in novas:
		if not _nos.has(casa):
			var no := criar_peca(novas[casa])
			no.name = "Peca_" + casa
			no.position = Xadrez.casa_para_pos(casa)
			add_child(no)
			_nos[casa] = no
			_letras[casa] = novas[casa]


## {casa: letra} do que está desenhado agora.
func letras() -> Dictionary:
	return _letras.duplicate()


func no_em(casa: String) -> Node3D:
	return _nos.get(casa)


static func criar_peca(letra: String) -> Node3D:
	var branca := letra == letra.to_upper()
	var tipo := letra.to_lower()
	var raiz := Node3D.new()
	var corpo := MeshInstance3D.new()
	corpo.name = "Corpo"
	corpo.mesh = MALHAS[tipo]
	corpo.set_surface_override_material(0, _material(branca))
	# O bispo tem uma segunda superfície: o corte da mitra, que fica como um sulco escuro.
	for s in range(1, corpo.mesh.get_surface_count()):
		corpo.set_surface_override_material(s, _material_sulco())
	# No modelo o cavalo olha para +z; o branco precisa olhar para as pretas (-z).
	if tipo == "n" and branca:
		corpo.rotation_degrees.y = 180.0
	raiz.add_child(corpo)
	return raiz


static func _material_sulco() -> StandardMaterial3D:
	if not _materiais.has("sulco"):
		var m := StandardMaterial3D.new()
		m.albedo_color = Color(0.02, 0.015, 0.04)
		m.roughness = 0.6
		_materiais["sulco"] = m
	return _materiais["sulco"]


static func _material(branca: bool) -> StandardMaterial3D:
	if not _materiais.has(branca):
		var m := StandardMaterial3D.new()
		m.albedo_color = BRANCA if branca else PRETA
		m.roughness = 0.25 if branca else 0.18
		_materiais[branca] = m
	return _materiais[branca]
