class_name Pecas
extends Node3D
## As peças em cima do tabuleiro, feitas de primitivas (os modelos .glb vêm depois).
## São só um reflexo do FEN: `sincronizar` cria, troca e tira o que mudou.

const BRANCA := Color(0.92, 0.89, 0.82)
const PRETA := Color(0.13, 0.12, 0.11)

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
	var m := _material(BRANCA if branca else PRETA)
	var raiz := Node3D.new()
	_parte(raiz, _cilindro(0.26, 0.31, 0.12), 0.06, m)
	match letra.to_lower():
		"p":
			_parte(raiz, _cilindro(0.11, 0.21, 0.32), 0.28, m)
			_parte(raiz, _esfera(0.13), 0.49, m)
		"r":
			_parte(raiz, _cilindro(0.21, 0.25, 0.42), 0.33, m)
			_parte(raiz, _cilindro(0.26, 0.26, 0.12), 0.60, m)
		"n":
			_parte(raiz, _cilindro(0.16, 0.24, 0.30), 0.27, m)
			var cabeca := _parte(raiz, _caixa(Vector3(0.18, 0.34, 0.40)), 0.58, m)
			cabeca.rotation_degrees.x = -25.0
			cabeca.position.z = -0.06
			# O cavalo olha para o lado do adversário.
			if not branca:
				raiz.rotation_degrees.y = 180.0
		"b":
			_parte(raiz, _cilindro(0.10, 0.22, 0.46), 0.35, m)
			var mitra := _parte(raiz, _esfera(0.15), 0.66, m)
			mitra.scale = Vector3(1.0, 1.35, 1.0)
			_parte(raiz, _esfera(0.045), 0.86, m)
		"q":
			_parte(raiz, _cilindro(0.12, 0.25, 0.62), 0.43, m)
			_parte(raiz, _cilindro(0.21, 0.13, 0.13), 0.80, m)
			_parte(raiz, _esfera(0.08), 0.93, m)
		"k":
			_parte(raiz, _cilindro(0.13, 0.26, 0.66), 0.45, m)
			_parte(raiz, _cilindro(0.20, 0.14, 0.13), 0.84, m)
			_parte(raiz, _caixa(Vector3(0.06, 0.22, 0.06)), 1.01, m)
			_parte(raiz, _caixa(Vector3(0.18, 0.06, 0.06)), 1.03, m)
	return raiz


static func _parte(raiz: Node3D, malha: Mesh, y: float, m: Material) -> MeshInstance3D:
	var parte := MeshInstance3D.new()
	parte.mesh = malha
	parte.material_override = m
	parte.position.y = y
	raiz.add_child(parte)
	return parte


static func _cilindro(topo: float, base: float, altura: float) -> CylinderMesh:
	var c := CylinderMesh.new()
	c.top_radius = topo
	c.bottom_radius = base
	c.height = altura
	return c


static func _esfera(raio: float) -> SphereMesh:
	var s := SphereMesh.new()
	s.radius = raio
	s.height = raio * 2.0
	return s


static func _caixa(tamanho: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = tamanho
	return b


static func _material(cor: Color) -> StandardMaterial3D:
	if not _materiais.has(cor):
		var m := StandardMaterial3D.new()
		m.albedo_color = cor
		m.roughness = 0.35
		_materiais[cor] = m
	return _materiais[cor]
