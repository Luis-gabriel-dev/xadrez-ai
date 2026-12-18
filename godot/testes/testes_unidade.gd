extends SceneTree
## Testes do GDScript, sem janela:
##   godot --headless --path godot --script res://testes/testes_unidade.gd
## Termina com o código 0 se tudo passou. O pytest roda isto em tests/godot/.

var falhas := 0


func _initialize() -> void:
	_testar_coordenadas()
	_testar_fen()
	_testar_raio()
	_testar_porta()
	_testar_pecas()
	_testar_tabuleiro()
	print("%d falha(s)" % falhas)
	quit(1 if falhas > 0 else 0)


func conferir(condicao: bool, texto: String) -> void:
	if not condicao:
		falhas += 1
		printerr("FALHOU: " + texto)


func _testar_coordenadas() -> void:
	conferir(Xadrez.casa_para_pos("a1") == Vector3(-3.5, 0, 3.5), "a1 no canto das brancas")
	conferir(Xadrez.casa_para_pos("h8") == Vector3(3.5, 0, -3.5), "h8 no canto das pretas")
	conferir(Xadrez.casa_para_pos("e4") == Vector3(0.5, 0, 0.5), "e4 perto do centro")
	for coluna in Xadrez.COLUNAS:
		for linha in range(1, 9):
			var casa: String = coluna + str(linha)
			var centro := Xadrez.casa_para_pos(casa)
			conferir(Xadrez.pos_para_casa(centro) == casa, "ida e volta de " + casa)
			# Perto da borda da casa ainda é a mesma casa.
			conferir(Xadrez.pos_para_casa(centro + Vector3(0.45, 0, -0.45)) == casa, "borda de " + casa)
	conferir(Xadrez.pos_para_casa(Vector3(4.1, 0, 0)) == "", "fora do tabuleiro à direita")
	conferir(Xadrez.pos_para_casa(Vector3(0, 0, -4.1)) == "", "fora do tabuleiro atrás")


func _testar_fen() -> void:
	var inicial := Xadrez.pecas_da_fen(Xadrez.FEN_INICIAL)
	conferir(inicial.size() == 32, "32 peças no começo")
	conferir(inicial["e1"] == "K" and inicial["e8"] == "k", "reis em e1 e e8")
	conferir(inicial["d1"] == "Q" and inicial["a8"] == "r", "dama branca em d1, torre preta em a8")
	conferir(not inicial.has("e4"), "e4 vazia")
	var depois := Xadrez.pecas_da_fen("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2")
	conferir(depois["e4"] == "P" and depois["e5"] == "p", "e4 e e5 depois de 1. e4 e5")
	conferir(not depois.has("e2") and not depois.has("e7"), "e2 e e7 vazias")


func _testar_raio() -> void:
	var baixo := Vector3(0, -1, 0)
	var acima_e4 := Xadrez.casa_para_pos("e4") + Vector3(0, 10, 0)
	conferir(Xadrez.casa_do_raio(acima_e4, baixo, {}) == "e4", "raio de cima em e4")
	conferir(Xadrez.casa_do_raio(acima_e4, baixo, {"e4": "P"}) == "e4", "raio de cima no peão em e4")
	conferir(Xadrez.casa_do_raio(acima_e4, Vector3(0, 1, 0), {}) == "", "raio para o céu")
	# Visto do lado das brancas, a cabeça do peão em e2 fica na frente da casa e3:
	# sem o peão o raio cai em e3; com ele, o clique escolhe e2.
	var d := Vector3(0, -0.6, -0.8).normalized()
	var alvo := Xadrez.casa_para_pos("e2") + Vector3(0, 0.55, 0)
	var origem := alvo - d * 10.0
	conferir(Xadrez.casa_do_raio(origem, d, {}) == "e3", "sem peça, o raio cai em e3")
	conferir(Xadrez.casa_do_raio(origem, d, {"e2": "P"}) == "e2", "a cabeça do peão escolhe e2")
	# A peça mais próxima ganha: com peões em e2 e e3, o da frente (e2) é o tocado.
	conferir(Xadrez.casa_do_raio(origem, d, {"e2": "P", "e3": "Q"}) == "e2", "a peça da frente ganha")


func _testar_porta() -> void:
	conferir(Principal.porta_dos_argumentos(PackedStringArray(["--porta", "50123"])) == 50123, "--porta N")
	conferir(Principal.porta_dos_argumentos(PackedStringArray(["--porta=4000"])) == 4000, "--porta=N")
	conferir(Principal.porta_dos_argumentos(PackedStringArray([])) == 0, "sem porta")
	conferir(Principal.porta_dos_argumentos(PackedStringArray([]), "47800") == 47800, "porta do ambiente")
	conferir(Principal.porta_dos_argumentos(PackedStringArray([]), "abc") == 0, "ambiente inválido")
	var ambos := Principal.porta_dos_argumentos(PackedStringArray(["--porta", "5"]), "47800")
	conferir(ambos == 5, "o argumento ganha do ambiente")
	# O céu desenha as estrelas pelo tamanho do pixel: FOV 40° numa janela de 800 px.
	var pixel := Principal.angulo_do_pixel(40.0, 800)
	conferir(absf(pixel - 2.0 * tan(deg_to_rad(20.0)) / 800.0) < 1e-7, "ângulo do pixel")
	conferir(Principal.angulo_do_pixel(40.0, 400) > pixel, "janela menor, pixel maior")
	conferir(Principal.angulo_do_pixel(40.0, 0) > 0.0, "altura zero não divide por zero")


func _testar_pecas() -> void:
	var pecas := Pecas.new()
	pecas.sincronizar(Xadrez.FEN_INICIAL)
	conferir(pecas.letras().size() == 32, "32 peças desenhadas")
	var rei := pecas.no_em("e1")
	conferir(rei != null and rei.position == Xadrez.casa_para_pos("e1"), "rei branco em e1")
	pecas.sincronizar("rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq e6 0 2")
	var letras := pecas.letras()
	conferir(letras.size() == 32, "ainda 32 peças")
	conferir(letras.get("e4") == "P" and letras.get("e5") == "p", "peões em e4 e e5")
	conferir(not letras.has("e2") and pecas.no_em("e2") == null, "e2 vazia")
	conferir(pecas.no_em("e1") == rei, "o rei que não mexeu é o mesmo nó")
	# Captura: a peça da casa muda de cor, então o nó é trocado.
	pecas.sincronizar("rnbqkbnr/pppp1ppp/8/4P3/8/8/PPPP1PPP/RNBQKBNR b KQkq - 0 2")
	conferir(pecas.letras().get("e5") == "P" and pecas.letras().size() == 31, "captura em e5")
	pecas.free()
	# A altura do clique (Xadrez.ALTURA_PECA) acompanha o modelo de cada peça.
	for tipo in Pecas.MALHAS:
		var altura_modelo: float = Pecas.MALHAS[tipo].get_aabb().end.y
		conferir(absf(altura_modelo - Xadrez.altura(tipo)) < 0.02, "altura do clique de " + tipo)
	var cavalo_branco := Pecas.criar_peca("N")
	var cavalo_preto := Pecas.criar_peca("n")
	var olhar_branco: Vector3 = cavalo_branco.get_node("Corpo").basis * Vector3.FORWARD
	var olhar_preto: Vector3 = cavalo_preto.get_node("Corpo").basis * Vector3.FORWARD
	conferir(olhar_branco.dot(olhar_preto) < -0.9, "os cavalos se olham")
	# Vidro: as duas cores usam o shader da galáxia; a preta é mais opaca (fumê).
	var corpo_branco: MeshInstance3D = cavalo_branco.get_node("Corpo")
	var corpo_preto: MeshInstance3D = cavalo_preto.get_node("Corpo")
	conferir(corpo_branco.material_override.shader == Pecas.VIDRO, "brancas de vidro")
	conferir(corpo_preto.material_override.shader == Pecas.VIDRO, "pretas de vidro")
	var opaca_branca: float = Pecas.material(true).get_shader_parameter("opacidade")
	var opaca_preta: float = Pecas.material(false).get_shader_parameter("opacidade")
	conferir(opaca_preta > opaca_branca + 0.3, "a preta é bem menos transparente")
	cavalo_branco.free()
	cavalo_preto.free()
	var sementes := {}
	for casa in ["a1", "b1", "e2", "e7", "h8"]:
		var s := Pecas.semente_da_casa(casa)
		conferir(s >= 0.0 and s < 1.0, "semente entre 0 e 1")
		sementes[s] = true
	conferir(sementes.size() == 5, "cada casa com uma semente própria")


func _testar_tabuleiro() -> void:
	var tabuleiro := Tabuleiro.new()
	root.add_child(tabuleiro)
	tabuleiro.mostrar({
		"selecionada": "e2",
		"destinos": {"e3": "normal", "e4": "normal", "d3": "captura"},
		"ultimo_lance": {"uci": "g8f6"},
		"xeque": null,
	})
	conferir(tabuleiro.destaque_visivel("e2"), "casa escolhida em destaque")
	conferir(tabuleiro.marca_visivel("e3") and tabuleiro.marca_visivel("d3"), "destinos marcados")
	conferir(tabuleiro.destaque_visivel("g8") and tabuleiro.destaque_visivel("f6"), "último lance")
	conferir(not tabuleiro.marca_visivel("e5"), "e5 sem marca")
	tabuleiro.mostrar({})
	conferir(not tabuleiro.destaque_visivel("e2") and not tabuleiro.marca_visivel("e3"), "limpa tudo")
	tabuleiro.free()
