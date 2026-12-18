extends SceneTree
## Gera os modelos das peças (godot/modelos/*.res) a partir do "Chess Set" do Poly Haven (CC0):
##   godot --headless --path godot --script res://ferramentas/preparar_pecas.gd -- <arquivo.gltf>
## Só a geometria entra: uma malha de cada tipo, na escala do nosso tabuleiro (casa = 1),
## com a base em y = 0 e sem materiais (o material é o vidro do jogo; docs/VISUAL.md).
## Baixe o glTF (qualquer resolução; as texturas não são usadas) e o chess_set.bin em
## https://polyhaven.com/a/chess_set

## No modelo, as casas ficam a 0,0578881 m uma da outra.
const ESCALA := 1.0 / 0.0578881
const NOS := {
	"peao": "piece_pawn_white_01",
	"torre": "piece_rook_white_01",
	"cavalo": "piece_knight_white_01",
	"bispo": "piece_bishop_white_01",
	"dama": "piece_queen_white",
	"rei": "piece_king_white",
}
const PASTA := "res://modelos"


func _initialize() -> void:
	var argumentos := OS.get_cmdline_user_args()
	if argumentos.size() != 1:
		printerr("uso: ... --script res://ferramentas/preparar_pecas.gd -- <arquivo.gltf>")
		quit(2)
		return
	var documento := GLTFDocument.new()
	var estado := GLTFState.new()
	var erro := documento.append_from_file(argumentos[0], estado)
	if erro != OK:
		printerr("não consegui ler %s (erro %d)" % [argumentos[0], erro])
		quit(1)
		return
	var malhas := estado.get_meshes()
	var por_nome := {}
	for no in estado.get_nodes():
		if no.mesh >= 0:
			por_nome[no.original_name] = malhas[no.mesh].mesh
	DirAccess.make_dir_recursive_absolute(PASTA)
	var falhas := 0
	for tipo in NOS:
		var origem: ImporterMesh = por_nome.get(NOS[tipo])
		if origem == null:
			printerr("faltou o nó %s" % NOS[tipo])
			falhas += 1
			continue
		var malha := _escalada(origem.get_mesh())
		var caminho := "%s/%s.res" % [PASTA, tipo]
		if ResourceSaver.save(malha, caminho) != OK:
			printerr("não consegui salvar " + caminho)
			falhas += 1
			continue
		var caixa := malha.get_aabb()
		print("%s: altura %.3f, raio %.3f -> %s" % [tipo, caixa.end.y, maxf(caixa.end.x, caixa.end.z), caminho])
	quit(1 if falhas > 0 else 0)


## Cópia da malha na escala do jogo, sem materiais.
func _escalada(malha: ArrayMesh) -> ArrayMesh:
	var nova := ArrayMesh.new()
	for s in malha.get_surface_count():
		var arrays := malha.surface_get_arrays(s)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		for i in vertices.size():
			vertices[i] *= ESCALA
		arrays[Mesh.ARRAY_VERTEX] = vertices
		nova.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return nova
