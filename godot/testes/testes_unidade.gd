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
	_testar_animacoes()
	_testar_interface()
	_testar_icone()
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


func _testar_animacoes() -> void:
	var a := Vector3(-0.5, 0, 2.5)
	var b := Vector3(-0.5, 0, 0.5)
	conferir(Animacoes.ponto_do_arco(a, b, 0.4, 0.0) == a, "o arco sai da casa de origem")
	conferir(Animacoes.ponto_do_arco(a, b, 0.4, 1.0) == b, "o arco chega na casa de destino")
	var meio := Animacoes.ponto_do_arco(a, b, 0.4, 0.5)
	conferir(absf(meio.y - 0.4) < 1e-5 and absf(meio.z - 1.5) < 1e-5, "no meio, a altura do arco")
	conferir(Animacoes.altura_do_arco("N") > 2.0 * Animacoes.altura_do_arco("p"), "o cavalo pula")
	conferir(Animacoes.altura_do_arco("n") == Animacoes.altura_do_arco("N"), "cavalo das duas cores")

	var inicial := Xadrez.pecas_da_fen(Xadrez.FEN_INICIAL)
	var depois_e4 := "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
	var e4 := {"uci": "e2e4", "movimentos": [["e2", "e4"]], "capturada": null, "promocao": null}
	conferir(Animacoes.lance_bate(inicial, e4, depois_e4), "1. e4 bate")
	conferir(not Animacoes.lance_bate(inicial, null, depois_e4), "sem lance, não anima")
	# Desfazer: o lance que veio é velho e não leva o desenhado à FEN nova.
	var desenhado := Xadrez.pecas_da_fen(depois_e4)
	conferir(not Animacoes.lance_bate(desenhado, e4, Xadrez.FEN_INICIAL), "desfazer não anima")
	conferir(not Animacoes.lance_bate(desenhado, e4, depois_e4), "lance já desenhado não anima")

	var antes := Xadrez.pecas_da_fen("4k3/P7/8/3pP3/8/8/8/4K2R w K d6 0 1")
	var en_passant := {"movimentos": [["e5", "d6"]], "capturada": "d5", "promocao": null}
	conferir(Animacoes.lance_bate(antes, en_passant, "4k3/P7/3P4/8/8/8/8/4K2R b K - 0 1"), "en passant bate")
	var sem_capturada := {"movimentos": [["e5", "d6"]], "capturada": null, "promocao": null}
	conferir(not Animacoes.lance_bate(antes, sem_capturada, "4k3/P7/3P4/8/8/8/8/4K2R b K - 0 1"), "en passant sem a capturada não bate")
	var roque := {"movimentos": [["e1", "g1"], ["h1", "f1"]], "capturada": null, "promocao": null}
	conferir(Animacoes.lance_bate(antes, roque, "4k3/P7/8/3pP3/8/8/8/5RK1 b - - 1 1"), "roque bate")
	var promocao := {"movimentos": [["a7", "a8"]], "capturada": null, "promocao": "dama"}
	conferir(Animacoes.lance_bate(antes, promocao, "Q3k3/8/8/3pP3/8/8/8/4K2R b K - 0 1"), "promoção bate")
	var rei := {"movimentos": [["e8", "d8"]], "capturada": null, "promocao": null}
	conferir(Animacoes.lance_bate(antes, rei, "3k4/P7/8/3pP3/8/8/8/4K2R w K - 1 2"), "o rei anda")
	var pousa_em_cima := {"movimentos": [["e5", "d5"]], "capturada": null, "promocao": null}
	conferir(not Animacoes.lance_bate(antes, pousa_em_cima, "4k3/P7/8/3P4/8/8/8/4K2R b K - 0 1"), "pousar em cima sem capturar não bate")
	var tomar := {"movimentos": [["e5", "d5"]], "capturada": "d5", "promocao": null}
	conferir(Animacoes.lance_bate(antes, tomar, "4k3/P7/8/3P4/8/8/8/4K2R b K - 0 1"), "captura no destino bate")

	# Pecas.mover e retirar mexem só na conta; sincronizar põe cada peça no lugar.
	var pecas := Pecas.new()
	pecas.sincronizar(Xadrez.FEN_INICIAL)
	var peao := pecas.no_em("e2")
	conferir(pecas.mover("e2", "e4") == peao, "mover devolve o nó")
	conferir(pecas.no_em("e4") == peao and pecas.no_em("e2") == null, "o nó passa para e4")
	conferir(pecas.letras().get("e4") == "P" and not pecas.letras().has("e2"), "a letra passa para e4")
	var torre := pecas.retirar("a8")
	conferir(torre != null and pecas.no_em("a8") == null and not pecas.letras().has("a8"), "retirar tira da conta")
	conferir(torre.get_parent() == pecas, "retirar não apaga o nó")
	torre.free()
	peao.position = Vector3(9, 9, 9)
	peao.scale = Vector3.ONE * 0.2
	pecas.sincronizar("1nbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQk - 0 1")
	conferir(pecas.no_em("e4") == peao, "sincronizar mantém o peão que já está em e4")
	conferir(peao.position == Xadrez.casa_para_pos("e4") and peao.scale == Vector3.ONE, "sincronizar põe a peça no lugar")
	pecas.free()

	# O xeque pisca: a opacidade varia, sem sumir nem passar da cor do destaque.
	var alfas := []
	for i in 20:
		alfas.append(Tabuleiro.alfa_do_xeque(i * 0.05))
	var maior: float = alfas.max()
	var menor: float = alfas.min()
	conferir(maior - menor > 0.25, "o destaque do xeque pisca")
	conferir(menor > 0.2 and maior <= Tabuleiro.COR_DESTAQUE["xeque"].a + 1e-5, "o xeque pisca sem sumir")


## Liga o sinal `comando` de uma parte da interface a uma lista de [nome, campos].
func _gravar(parte: Object) -> Array:
	var recebidos := []
	parte.comando.connect(func(nome, campos): recebidos.append([nome, campos]))
	return recebidos


func _partida_de_exemplo() -> Dictionary:
	var historico := []
	for i in 14:
		historico.append("%d. e4 e5" % (i + 1))
	return {
		"cor_jogador": "brancas", "ia": "IA nível 2 (Casual)", "iniciante": true,
		"situacao": "IA pensando", "pensando": true, "fim": null,
		"relogios": {"jogador": 600.0, "ia": 590.0, "texto": "Você 10:00    IA 9:50"},
		"abertura": "Jogo Aberto", "historico": historico,
		"texto_selecao": ["O peão em e2 pode ir para:", "e3, e4"],
		"promocao": false, "opcoes_promocao": ["dama", "torre", "bispo", "cavalo"], "aviso": null,
	}


func _testar_interface() -> void:
	conferir(Tema.valor_para_enviar(2.0) is int and Tema.valor_para_enviar(2.0) == 2, "2.0 vai como 2")
	conferir(Tema.valor_para_enviar(1.5) == 1.5 and Tema.valor_para_enviar("10+5") == "10+5", "o resto vai igual")
	conferir(LinhaOpcoes.mesmo_valor(1, 1.0), "nível 1 e 1.0 são o mesmo")
	conferir(LinhaOpcoes.mesmo_valor(null, null) and not LinhaOpcoes.mesmo_valor(null, false), "null só com null")
	conferir(not LinhaOpcoes.mesmo_valor("1", 1), "texto não é número")
	var px := CameraOrbital.deslocamento_lateral(100.0, 10.0, 40.0, 800.0)
	conferir(absf(px - 100.0 * 2.0 * 10.0 * tan(deg_to_rad(20.0)) / 800.0) < 1e-6, "deslocamento da câmera")
	conferir(CameraOrbital.deslocamento_lateral(0.0, 10.0, 40.0, 800.0) == 0.0, "sem painel, sem deslocamento")
	var pivo: CameraOrbital = load("res://scripts/camera_orbital.gd").new()
	pivo.add_child(Camera3D.new())
	pivo.get_child(0).name = "Camera3D"
	pivo.camera = pivo.get_child(0)
	pivo.luzes = Node3D.new()
	pivo.olhar_de("pretas", true)
	conferir(is_equal_approx(pivo.luzes.rotation_degrees.y, 180.0), "as luzes giram com a câmera")
	conferir(pivo.luzes.rotation_degrees.x == 0.0, "mas não inclinam com ela")
	pivo.luzes.free()
	pivo.free()

	# Painel
	var painel := Painel.new()
	var comandos := _gravar(painel)
	var p := _partida_de_exemplo()
	painel.mostrar(p)
	conferir(painel.cartao_jogador.nome.text == "Você" and painel.cartao_jogador.detalhe.text == "Brancas", "o seu cartão")
	conferir(painel.cartao_ia.detalhe.text == "Nível 2 (Casual)", "o cartão da IA: " + painel.cartao_ia.detalhe.text)
	conferir(painel.iniciante.visible, "etiqueta do modo iniciante")
	conferir(painel.situacao.text.begins_with("IA pensando."), "situação com os pontinhos")
	conferir(painel.cartao_ia.ativo and painel.cartao_ia.pensando and not painel.cartao_jogador.ativo, "a IA pensa: o cartão dela fica ativo")
	conferir(painel.lances.grade.get_child_count() == 14 * 3, "todos os lances na tabela, com rolagem")
	conferir(painel.lances.texto().ends_with("14. e4 e5") and painel.lances.destacado() == "e5", "o último lance em destaque")
	conferir(painel.abertura.text == "Jogo Aberto", "abertura")
	conferir(Painel.encurtar("Defesa Siciliana", 38) == "Defesa Siciliana", "abertura curta inteira")
	conferir(Painel.encurtar("abcdefghij", 6) == "abcde…", "abertura longa cortada")
	conferir(RelogiosTabuleiro.texto_do_relogio(605.3) == "10:05" and RelogiosTabuleiro.texto_do_relogio(65.0) == "1:05", "relógio em m:ss")
	conferir(RelogiosTabuleiro.texto_do_relogio(9.46) == "9.4" and RelogiosTabuleiro.texto_do_relogio(-1.0) == "0.0", "décimos no fim do tempo")
	conferir(CartaoJogador.detalhe_da_ia("IA que aprende, hoje no nível 3 (Firme)") == "Que aprende, hoje no nível 3 (Firme)", "detalhe da IA que aprende")
	conferir(CartaoJogador.pulso(0.0) == 0.5 and absf(CartaoJogador.pulso(0.25) - 1.0) < 1e-5, "o pulso da IA pensando")
	conferir(ListaLances.dividir("12. Nf3 Nc6") == ["12.", "Nf3", "Nc6"], "lance com as duas cores")
	conferir(ListaLances.dividir("2. O-O") == ["2.", "O-O", ""], "só o das brancas")
	conferir(ListaLances.dividir("3... e5") == ["3.", "…", "e5"], "começou nas pretas")
	conferir(Tema.icone("lightbulb", 20).get_size() == Vector2(20, 20), "ícone no tamanho pedido")
	conferir(Tema.icone("nao-existe", 16).get_size() == Vector2(16, 16), "ícone que falta não quebra")
	conferir(Tema.fonte(300) != Tema.fonte(600) and Tema.fonte(300) == Tema.fonte(300), "a fonte em cada peso, guardada")
	conferir(Tema.fonte(400).get_string_size("Xadrez").x > 10.0, "a Outfit carregou")
	var fina := Tema.fonte(300).get_string_size("Encerrar partida", HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x
	var grossa := Tema.fonte(900).get_string_size("Encerrar partida", HORIZONTAL_ALIGNMENT_LEFT, -1, 40).x
	conferir(grossa > fina + 10.0, "o peso muda a letra (%.0f e %.0f px)" % [fina, grossa])
	conferir(painel.material is ShaderMaterial, "o painel é de vidro")
	conferir(painel.selecao.text == "O peão em e2 pode ir para:\ne3, e4", "o que cada destino faz")
	conferir(Painel.texto_da_situacao("IA pensando", true, 0.0) == "IA pensando.", "um ponto")
	conferir(Painel.texto_da_situacao("IA pensando", true, 0.5) == "IA pensando..", "dois pontos")
	conferir(Painel.texto_da_situacao("Sua vez", false, 0.5) == "Sua vez", "sem pontos na sua vez")
	painel.botoes["Dica"].pressed.emit()
	painel.botoes["Desfazer"].pressed.emit()
	painel.botoes["Encerrar"].pressed.emit()
	conferir(comandos.map(func(c): return c[0]) == ["dica", "desfazer", "encerrar"], "botões viram comandos")
	var virou := [false]
	painel.virar.connect(func(): virou[0] = true)
	painel.botoes["Virar"].pressed.emit()
	conferir(virou[0], "Virar fica na Godot")
	p["fim"] = {"descricao": "Xeque-mate"}
	p["relogios"] = null
	painel.mostrar(p)
	conferir(painel.botoes["Dica"].disabled and painel.botoes["Encerrar"].disabled, "no fim, só Virar e Som")
	conferir(not painel.botoes["Virar"].disabled and not painel.botoes["Som"].disabled, "Virar e Som ficam")
	conferir(not painel.cartao_jogador.ativo and not painel.cartao_ia.ativo, "no fim, ninguém joga")
	painel.mostrar_som(false)
	conferir(painel.botoes["Som"].legenda == "Mudo" and painel.botoes["Som"].nome_icone == "volume-x", "botão do som")
	p["fim"] = null
	p["pensando"] = false
	p["iniciante"] = false
	p["abertura"] = null
	painel.mostrar(p)
	conferir(painel.cartao_jogador.ativo and not painel.cartao_ia.ativo, "na sua vez, o seu cartão fica ativo")
	conferir(not painel.etiquetas.visible, "sem abertura e sem modo iniciante, sem etiquetas")
	conferir(painel.ocupado() == Painel.LARGURA + Painel.MARGEM, "o painel ocupa a direita")
	painel.esconder(true, false)
	conferir(painel.escondido and painel.ocupado() == 0.0, "escondido, não ocupa nada")
	conferir(painel.offset_left == Painel.MARGEM and painel.offset_right == Painel.LARGURA + Painel.MARGEM, "fora da tela, à direita: %s %s" % [painel.offset_left, painel.offset_right])
	painel.esconder(false, false)
	conferir(not painel.escondido and painel.offset_left == -Painel.LARGURA - Painel.MARGEM and painel.offset_right == -Painel.MARGEM, "de volta no lugar")

	# Relógios junto do tabuleiro
	var relogios := RelogiosTabuleiro.new()
	p["relogios"] = null
	relogios.mostrar(p)
	conferir(not relogios.visible and relogios.retangulo_do_seu() == Rect2(), "sem relógio na partida, somem")
	p.merge({"relogios": {"jogador": 25.0, "ia": 590.0}, "pensando": true, "vez_do_jogador": false, "cor_jogador": "pretas"}, true)
	relogios.mostrar(p)
	conferir(relogios.visible and relogios.tempo_ia.text == "9:50" and relogios.tempo_voce.text == "0:25", "os tempos: %s %s" % [relogios.tempo_ia.text, relogios.tempo_voce.text])
	conferir(relogios.ia.get_meta("ativo") and not relogios.voce.get_meta("ativo"), "a IA pensa: o relógio dela fica ativo")
	conferir(relogios.tempo_voce.get_theme_color("font_color") == Tema.VERMELHO, "pouco tempo, vermelho")
	conferir(relogios.cor_jogador == "pretas" and RelogiosTabuleiro.lado("pretas") == -1.0 and RelogiosTabuleiro.lado("brancas") == 1.0, "o lado de cada um")
	p.merge({"pensando": false, "vez_do_jogador": true}, true)
	relogios.mostrar(p)
	conferir(relogios.voce.get_meta("ativo") and not relogios.ia.get_meta("ativo"), "na sua vez, o seu fica ativo")
	var tela_cheia := Vector2(1280, 800)
	var tamanho := Vector2(160, 46)
	conferir(RelogiosTabuleiro.acima([Vector2(480, 150), Vector2(490, 200)], 490.0, tamanho, tela_cheia) == Vector2(410, 150 - 10 - 46), "acima do ponto mais alto, centrado na borda")
	conferir(RelogiosTabuleiro.acima([Vector2(480, 20)], 480.0, tamanho, tela_cheia).y == RelogiosTabuleiro.MARGEM, "sem espaço em cima, fica na beira da tela")
	conferir(RelogiosTabuleiro.abaixo(Vector2(480, 650), tamanho, tela_cheia) == Vector2(400, 660), "logo abaixo da borda")
	conferir(RelogiosTabuleiro.abaixo(Vector2(480, 780), tamanho, tela_cheia).y == 800 - 12 - 46, "sem espaço embaixo, sobe até caber")
	conferir(RelogiosTabuleiro.abaixo(Vector2(1200, 650), tamanho, tela_cheia, 312.0).x == 1280 - 312 - 12 - 160, "não entra embaixo do painel")
	relogios.free()

	# O balão desvia do seu relógio
	conferir(Balao.encaixe(Rect2(), 800.0) == Vector2(Balao.LARGURA, 0), "sem relógio, o balão de sempre")
	conferir(Balao.encaixe(Rect2(700, 700, 160, 46), 800.0) == Vector2(Balao.LARGURA, 0), "relógio longe, nada muda")
	conferir(Balao.encaixe(Rect2(500, 700, 160, 46), 800.0) == Vector2(480, 0), "com espaço, afina ao lado do relógio")
	conferir(Balao.encaixe(Rect2(300, 700, 160, 46), 800.0) == Vector2(Balao.LARGURA, 800 - 700 + 8 - 12), "sem espaço, sobe acima do relógio")
	painel.free()

	# Balão
	var balao := Balao.new()
	var mensagens := []
	for i in 5:
		mensagens.append({"n": i, "texto": "fala %d" % i, "tipo": "tutor"})
	mensagens.append({"n": 5, "texto": "Nf3", "tipo": "ia"})
	balao.mostrar(mensagens)
	conferir(balao.visible and balao.textos() == PackedStringArray(["fala 3", "fala 4", "Nf3"]), "as 3 últimas falas: %s" % [balao.textos()])
	conferir(balao.etiquetas() == PackedStringArray(["Tutor", "Tutor", "IA"]), "a etiqueta de cada fala: %s" % [balao.etiquetas()])
	var etiqueta_ia := balao.linhas.get_child(2).find_child("Etiqueta", true, false) as Label
	conferir(etiqueta_ia.get_theme_color("font_color") == Tema.COR_MENSAGEM["ia"], "cada tipo com a sua cor")
	balao.mostrar([])
	conferir(not balao.visible, "sem falas, o balão some")

	# O tempo de cada fala: o de ler, entre 7 e 25 s; some devagar no fim.
	conferir(Balao.duracao("Nf3") == Balao.DURACAO_MINIMA, "fala curta fica o mínimo")
	conferir(Balao.duracao("x".repeat(1000)) == Balao.DURACAO_MAXIMA, "fala enorme fica o máximo")
	conferir(is_equal_approx(Balao.duracao("x".repeat(150)), 13.0), "150 letras: 3 + 10 s")
	conferir(Balao.opacidade(0.0, 7.0) == 1.0 and is_equal_approx(Balao.opacidade(6.6, 7.0), 0.5) and Balao.opacidade(8.0, 7.0) == 0.0, "some nos últimos 0,8 s")
	var longa := "y".repeat(300)  # 23 s
	balao.mostrar([{"n": 0, "texto": "Vamos lá.", "tipo": "info"}, {"n": 1, "texto": longa, "tipo": "tutor"}])
	balao.passar(6.0)
	conferir(balao.textos().size() == 2, "as duas falas no começo")
	# O estado chega de novo (o relógio muda 10 vezes por segundo): a hora de chegada fica.
	balao.mostrar([{"n": 0, "texto": "Vamos lá.", "tipo": "info"}, {"n": 1, "texto": longa, "tipo": "tutor"}])
	balao.passar(1.5)
	conferir(balao.textos() == PackedStringArray([longa]), "a curta saiu depois de 7 s; a longa fica: %s" % [balao.textos()])
	conferir(balao.linhas.get_child(0).modulate.a == 1.0 and balao.self_modulate.a == 1.0, "a longa inteira")
	balao.passar(15.0)
	conferir(balao.visible and balao.linhas.get_child(0).modulate.a < 1.0 and balao.self_modulate.a < 1.0, "perto dos 23 s a longa e o cartão vão sumindo")
	balao.passar(1.0)
	conferir(not balao.visible, "passado o tempo de todas, o balão some")
	# A mesma fala de novo (a mesma dica pedida duas vezes) tem outro `n`: aparece de novo.
	balao.mostrar([{"n": 0, "texto": "Vamos lá.", "tipo": "info"}, {"n": 1, "texto": longa, "tipo": "tutor"}, {"n": 2, "texto": "Vamos lá.", "tipo": "info"}])
	conferir(balao.textos() == PackedStringArray(["Vamos lá."]), "a fala repetida volta: %s" % [balao.textos()])
	# A abertura que fica mais precisa troca o texto no mesmo `n`: conta como nova.
	balao.passar(30.0)
	balao.mostrar([{"n": 2, "texto": "Abertura: Jogo Aberto.", "tipo": "abertura"}])
	conferir(balao.textos() == PackedStringArray(["Abertura: Jogo Aberto."]), "a abertura nova aparece")
	balao.limpar()
	conferir(not balao.visible and balao.textos().is_empty(), "limpar esvazia")
	balao.mostrar([{"n": 0, "texto": "Vamos lá.", "tipo": "info"}])
	conferir(balao.textos() == PackedStringArray(["Vamos lá."]), "depois de limpar (nova partida), a fala 0 aparece de novo")
	balao.free()

	# Captura por linha de comando
	conferir(Captura.opcoes_dos_argumentos(PackedStringArray(["--porta", "5"])).is_empty(), "sem --captura, sem captura")
	var cap := Captura.opcoes_dos_argumentos(PackedStringArray(["--porta", "5", "--captura=C:/x/a.png", "--cliques=e2, e4,,dica"]))
	conferir(cap["arquivo"] == "C:/x/a.png" and cap["acoes"] == ["e2", "e4", "dica"], "arquivo e ações: %s" % [cap])
	cap = Captura.opcoes_dos_argumentos(PackedStringArray(["--captura", "b.png"]))
	conferir(cap["arquivo"] == "b.png" and cap["acoes"].is_empty(), "--captura com espaço e sem cliques")
	conferir(Captura.e_casa("e2") and Captura.e_casa("h8") and not Captura.e_casa("i2") and not Captura.e_casa("e9") and not Captura.e_casa("dica"), "o que é casa")
	var em_jogo := {"tela": "partida", "partida": {"pensando": false, "vez_do_jogador": true, "bloqueado": false, "promocao": false, "aviso": null, "fim": null}}
	conferir(Captura.ocupado({}), "sem estado, espera")
	conferir(not Captura.ocupado({"tela": "inicial", "partida": null}), "a tela inicial não espera")
	conferir(not Captura.ocupado(em_jogo), "na sua vez, livre")
	em_jogo["partida"]["pensando"] = true
	conferir(Captura.ocupado(em_jogo), "a IA pensando, espera")
	em_jogo["partida"].merge({"pensando": false, "vez_do_jogador": false}, true)
	conferir(Captura.ocupado(em_jogo), "a vez da IA, espera")
	em_jogo["partida"].merge({"vez_do_jogador": true, "bloqueado": true}, true)
	conferir(Captura.ocupado(em_jogo), "conferindo o lance (modo iniciante), espera")
	em_jogo["partida"]["aviso"] = "Tem certeza?"
	conferir(not Captura.ocupado(em_jogo), "com o aviso na tela, livre para responder")
	em_jogo["partida"].merge({"aviso": null, "promocao": true}, true)
	conferir(not Captura.ocupado(em_jogo), "com a promoção na tela, livre para escolher")
	em_jogo["partida"]["fim"] = {"analisando": true, "preparando_resumo": false}
	conferir(Captura.ocupado(em_jogo), "a análise do fim, espera")
	em_jogo["partida"]["fim"] = {"analisando": false, "preparando_resumo": false}
	conferir(not Captura.ocupado(em_jogo), "fim com a análise pronta, livre")
	em_jogo["progresso"] = {"carregando": true, "erro": null}
	conferir(Captura.ocupado(em_jogo), "o progresso sendo lido, espera")
	conferir(Captura.ocupado({"tela": "inicial", "partida": null, "progresso": {"carregando": true}}), "o progresso sendo lido na tela inicial, espera")
	em_jogo["progresso"] = {"carregando": false, "erro": null}
	conferir(not Captura.ocupado(em_jogo), "o progresso na tela, livre")

	# Promoção e aviso
	var dialogos := Dialogos.new()
	comandos = _gravar(dialogos)
	p = _partida_de_exemplo()
	dialogos.mostrar(p)
	conferir(not dialogos.promocao.visible and not dialogos.aviso.visible, "sem diálogo")
	p["promocao"] = true
	dialogos.mostrar(p)
	conferir(dialogos.promocao.visible, "a promoção aparece")
	var botao_dama := dialogos.promocao.find_child("dama", true, false) as Button
	conferir(botao_dama != null and botao_dama.legenda == "Dama" and botao_dama.nome_icone == "chess-queen", "botão da dama")
	botao_dama.pressed.emit()
	(dialogos.promocao.find_child("Cancelar", true, false) as Button).pressed.emit()
	p["promocao"] = false
	p["aviso"] = "Cuidado: a dama fica sem defesa."
	dialogos.mostrar(p)
	conferir(dialogos.aviso.visible and dialogos.texto_aviso.text.begins_with("Cuidado"), "o aviso aparece")
	(dialogos.aviso.find_child("Jogar", true, false) as Button).pressed.emit()
	(dialogos.aviso.find_child("Outro", true, false) as Button).pressed.emit()
	conferir(comandos == [
		["promover", {"peca": "dama"}], ["cancelar_promocao", {}],
		["responder_aviso", {"jogar": true}], ["responder_aviso", {"jogar": false}],
	], "comandos dos diálogos: %s" % [comandos])
	p["fim"] = {"descricao": "Afogamento"}
	dialogos.mostrar(p)
	conferir(not dialogos.aviso.visible, "no fim, sem diálogo")
	dialogos.free()

	# Tela inicial
	var inicial := {
		"escolhas": {"cor": "brancas", "nivel": 2.0, "iniciante": false, "perfil": "ana", "relogio": null},
		"perfis": [
			{"chave": "principal", "nome": "Principal"}, {"chave": "bia", "nome": "Bia"},
			{"chave": "caio", "nome": "Caio"}, {"chave": "duda", "nome": "Duda"},
			{"chave": "ana", "nome": "Ana"},
		],
		"niveis": [{"valor": 1.0, "nome": "1 Iniciante"}, {"valor": 2.0, "nome": "2 Casual"}, {"valor": null, "nome": "IA que aprende"}],
		"relogios": [{"valor": null, "nome": "Sem"}, {"valor": "10+5", "nome": "10+5"}],
		"erro": null,
	}
	_testar_seletor_perfil()
	var tela := TelaInicial.new()
	comandos = _gravar(tela)
	tela.mostrar(inicial)
	conferir(tela.nivel.escolhido_agora() == "2 Casual", "nível escolhido")
	conferir(tela.relogio.escolhido_agora() == "Sem", "relógio escolhido (null)")
	conferir(tela.iniciante.escolhido_agora() == "Desligado", "modo iniciante escolhido")
	conferir(tela.perfil.botao.text == "Ana" and tela.perfil.perfis.size() == 5, "perfil escolhido no botão")
	conferir(not tela.erro.visible, "sem erro")
	var escolhido := tela.nivel.fila.get_child(1) as Button
	conferir(Tema.tipo_do_botao(escolhido) == "escolhido" and Tema.tipo_do_botao(tela.nivel.fila.get_child(0)) == "normal", "a pílula escolhida fica violeta")
	conferir(Tema.tipo_do_botao(tela.jogar) == "destaque", "Jogar em lima")
	(tela.nivel.fila.get_child(0) as Button).pressed.emit()
	(tela.relogio.fila.get_child(1) as Button).pressed.emit()
	(tela.cor.fila.get_child(1) as Button).pressed.emit()
	tela.campo_perfil.text = "  "
	tela._criar_perfil()
	tela.campo_perfil.text = "Zeca"
	tela._criar_perfil()
	tela.progresso.pressed.emit()
	tela.jogar.pressed.emit()
	conferir(comandos == [
		["escolher", {"nivel": 1}], ["escolher", {"relogio": "10+5"}], ["escolher", {"cor": "pretas"}],
		["criar_perfil", {"nome": "Zeca"}], ["ver_progresso", {}], ["jogar", {}],
	], "comandos da tela inicial: %s" % [comandos])
	conferir(comandos[0][1]["nivel"] is int, "o nível vai como inteiro")
	inicial["erro"] = "Nome inválido."
	tela.mostrar(inicial)
	conferir(tela.erro.visible and tela.erro.text == "Nome inválido.", "o erro do perfil aparece")
	comandos.clear()
	tela.replays.pressed.emit()
	conferir(comandos == [["ver_replays", {}]], "Replays abre a lista")
	tela.free()

	# Tela de fim
	var fim := TelaFim.new()
	comandos = _gravar(fim)
	fim.mostrar({
		"descricao": "Xeque-mate: você venceu.", "analise": "2 erros da IA.", "pode_pedir_resumo": true,
		"preparando_resumo": false, "resumo": null, "pode_abrir_lichess": true,
	})
	conferir(fim.titulo.text == "Xeque-mate: você venceu." and fim.analise.text == "2 erros da IA.", "fim e análise")
	conferir(not fim.botao_resumo.disabled and fim.botao_lichess.visible and fim.replay.visible, "botões do fim")
	conferir(not fim.progresso.disabled, "progresso depois da análise")
	fim.mostrar({"descricao": "x", "analisando": true})
	conferir(fim.progresso.disabled, "sem progresso durante a análise")
	fim.mostrar({"descricao": "x", "preparando_resumo": true, "pode_abrir_lichess": false})
	conferir(fim.resumo.text == "Preparando o resumo..." and fim.botao_resumo.disabled, "preparando o resumo")
	conferir(not fim.botao_lichess.visible and not fim.replay.visible, "sem lances, sem Lichess e sem replay")
	conferir(fim.cartao_resumo.visible and not fim.cartao_analise.visible, "sem análise, o cartão dela some")
	var linhas := []
	for i in 20:
		linhas.append("linha %d" % i)
	fim.mostrar({"descricao": "x", "resumo": linhas})
	conferir(fim.resumo.text.split("\n").size() == TelaFim.LINHAS_RESUMO, "resumo cortado em 14 linhas")
	fim.botao_resumo.pressed.emit()
	fim.botao_lichess.pressed.emit()
	fim.nova.pressed.emit()
	fim.sair.pressed.emit()
	fim.progresso.pressed.emit()
	fim.replay.pressed.emit()
	conferir(comandos.map(func(c): return c[0]) == ["resumo", "lichess", "nova_partida", "sair", "ver_progresso", "abrir_replay"], "comandos do fim")
	conferir(fim.botao_lichess.text == "Aberto no navegador", "Lichess aberto")
	var minimizou := []
	fim.minimizou.connect(func(sim: bool): minimizou.append(sim))
	fim.botao_minimizar.pressed.emit()
	conferir(fim.minimizada and not fim.caixa.visible and fim.botao_voltar.visible, "minimizada: só a pílula")
	fim.minimizar(true)
	conferir(minimizou == [true], "minimizar de novo não avisa de novo")
	fim.botao_voltar.pressed.emit()
	conferir(not fim.minimizada and fim.caixa.visible and not fim.botao_voltar.visible, "voltou")
	conferir(minimizou == [true, false], "avisou as duas vezes: %s" % [minimizou])
	fim.minimizar(true)
	fim.limpar()
	conferir(fim.botao_lichess.text == "Abrir no Lichess", "Lichess volta numa partida nova")
	conferir(not fim.minimizada and fim.caixa.visible and not fim.botao_voltar.visible, "partida nova, tela inteira")
	conferir(comandos.size() == 6, "minimizar não manda comando")
	fim.free()

	# Anúncio do fim
	var anuncio := AnuncioFim.new()
	var terminou := [0]
	anuncio.terminou.connect(func(): terminou[0] += 1)
	conferir(not anuncio.visible and not anuncio.ocupado(), "anúncio começa escondido")
	anuncio.anunciar({"titulo": "Xeque-mate!", "subtitulo": "Você venceu!", "tipo": "vitoria"})
	conferir(anuncio.visible and anuncio.ocupado(), "anúncio na tela")
	conferir(anuncio.titulo.text == "Xeque-mate!" and anuncio.subtitulo.text == "Você venceu!", "textos do anúncio")
	conferir(anuncio.linha.color.is_equal_approx(Color(Tema.LIMA, 0.85)), "vitória em lima")
	conferir(anuncio.mouse_filter == Control.MOUSE_FILTER_STOP, "o clique no anúncio não vai para o tabuleiro")
	anuncio.pular()
	conferir(not anuncio.visible and not anuncio.ocupado() and terminou[0] == 1, "pular termina e avisa")
	anuncio.pular()
	conferir(terminou[0] == 1, "pular de novo não avisa")
	conferir(AnuncioFim.cor_do_tipo("derrota") == Tema.VERMELHO and AnuncioFim.cor_do_tipo("?") == Tema.VIOLETA, "cores")
	anuncio.free()

	_testar_progresso()
	_testar_replays()

	# Sons: os seis .wav de assets/sons, gerados pelo Python.
	var sons := Sons.new()
	conferir(sons.carregados().size() == Sons.NOMES.size(), "sons carregados: %s" % [sons.carregados()])
	conferir(not sons.alternar() and not sons.ligado, "o som desliga")
	sons.tocar(["lance"])  # mudo: não faz nada
	conferir(sons.alternar(), "e liga de novo")
	sons.volume = 0.5
	conferir(absf((sons.get_child(0) as AudioStreamPlayer).volume_db - linear_to_db(0.5)) < 1e-4, "volume nos sons")
	var opcoes := Sons.opcoes_dos_argumentos(PackedStringArray(["--porta", "5", "--volume=0.25", "--sem-som"]))
	conferir(opcoes == {"ligado": false, "volume": 0.25, "pasta": ""}, "som pela linha de comando: %s" % [opcoes])
	opcoes = Sons.opcoes_dos_argumentos(PackedStringArray(["--volume=9", "--sons=C:/jogo/assets/sons"]))
	conferir(opcoes == {"ligado": true, "volume": 1.0, "pasta": "C:/jogo/assets/sons"}, "volume limitado a 1 e a pasta dos sons")
	var de_outra_pasta := Sons.new(Sons.pasta_padrao())
	conferir(de_outra_pasta.carregados().size() == Sons.NOMES.size(), "os sons pela pasta dada")
	de_outra_pasta.free()
	conferir(Sons.opcoes_dos_argumentos(PackedStringArray([]))["volume"] == 1.0, "sem argumento, volume cheio")
	sons.free()


func _partida_do_grafico(id: int, por_100: float, extra := {}) -> Dictionary:
	return {
		"id": id, "data": "2026-12-10", "nivel": 2, "aprende": true, "resultado": "0-1",
		"lances_ia": 40, "erros_graves": int(por_100 * 0.4), "repetidos": 0, "por_100": por_100,
	}.merged(extra, true)


func _testar_progresso() -> void:
	# O eixo do gráfico: números redondos que cobrem a maior coluna.
	conferir(GraficoProgresso.passo_limpo(0.9) == 1.0 and GraficoProgresso.passo_limpo(1.5) == 2.0, "passo 1 e 2")
	conferir(GraficoProgresso.passo_limpo(2.2) == 2.5 and GraficoProgresso.passo_limpo(3.4) == 5.0, "passo 2,5 e 5")
	conferir(GraficoProgresso.passo_limpo(7.0) == 10.0 and GraficoProgresso.passo_limpo(0.0) == 1.0, "passo 10 e sem dado")
	conferir(GraficoProgresso.marcas(10.0) == [0.0, 5.0, 10.0], "marcas até 10: %s" % [GraficoProgresso.marcas(10.0)])
	conferir(GraficoProgresso.marcas(7.3) == [0.0, 2.5, 5.0, 7.5], "marcas até 7,3: %s" % [GraficoProgresso.marcas(7.3)])
	conferir(GraficoProgresso.marcas(0.0) == [0.0, 1.0], "sem erros graves, o eixo vai até 1")
	conferir(GraficoProgresso.numero(2.5) == "2,5" and GraficoProgresso.numero(10.0) == "10", "números com vírgula")
	conferir(GraficoProgresso.data_curta("2026-12-10") == "10/12", "data curta")
	conferir(GraficoProgresso.altura(5.0, 10.0, 200.0) == 100.0, "metade da escala, metade da altura")
	conferir(GraficoProgresso.altura(0.01, 10.0, 200.0) == 2.0, "um erro grave nunca some")
	conferir(GraficoProgresso.altura(0.0, 10.0, 200.0) == 0.0, "sem erro grave, sem coluna")
	var a := Rect2(36, 22, 600, 160)
	conferir(GraficoProgresso.largura_da_coluna(5, a) == GraficoProgresso.LARGURA_MAXIMA, "poucas partidas: a coluna não engorda")
	conferir(GraficoProgresso.largura_da_coluna(30, a) == 18.0, "30 partidas: a faixa menos o vão")
	conferir(GraficoProgresso.faixa(2, 30, a).position.x == 76.0, "faixa da terceira partida")
	var dica := GraficoProgresso.linhas_da_dica(_partida_do_grafico(12, 2.5, {"erros_graves": 1, "aprende": false, "repetidos": 1}))
	conferir(dica == PackedStringArray([
		"2,5 por 100 lances", "1 erro grave em 40 lances da IA", "Partida 12 · 10/12 · Nível fixo 2",
		"1 repetido(s) da memória",
	]), "a dica: o número primeiro: %s" % [dica])

	var g := GraficoProgresso.new()
	g.size = Vector2(636, 206)
	g.mostrar([_partida_do_grafico(1, 10.0), _partida_do_grafico(2, 0.0), _partida_do_grafico(3, 2.5)])
	conferir(g.rotuladas() == [2, 0], "números escritos: a última e a mais alta")
	conferir(g.indice_em(Vector2(40, 100)) == 0 and g.indice_em(Vector2(635, 100)) == 2, "a faixa inteira acerta a partida")
	conferir(g.indice_em(Vector2(10, 100)) == -1, "fora das colunas, nada")
	g._apontar(1)
	conferir(g.sob_mouse == 1, "a coluna sob o mouse")
	g.mostrar([_partida_do_grafico(1, 0.0)])
	conferir(g.sob_mouse == -1 and g.rotuladas() == [0], "partidas novas limpam o mouse")
	g.free()

	# A tela
	var tela := TelaProgresso.new()
	var comandos := _gravar(tela)
	tela.mostrar({"carregando": true, "erro": null})
	conferir(tela.aviso.visible and tela.aviso.text == "Lendo o progresso..." and not tela.conteudo.visible, "lendo")
	tela.mostrar({"carregando": false, "erro": "Não deu para ler o progresso: x"})
	conferir(tela.aviso.text.begins_with("Não deu") and not tela.conteudo.visible, "erro ao ler")
	var prog := {
		"carregando": false, "erro": null, "perfil": "Ana", "total_partidas": 35,
		"partidas": [_partida_do_grafico(34, 10.0), _partida_do_grafico(35, 2.5)],
		"tendencia": {"antes": 10.0, "depois": 2.5, "frase": "a IA está errando menos"},
		"nivel_atual": 2, "nome_nivel": "Casual", "erros_guardados": 17,
		"mudancas": [{"data": "2026-12-11", "nivel": 2, "motivo": "Subiu."}],
		"total_licoes": 31,
		"licoes": [{"data": "2026-12-12", "tipo": "peça pendurada", "texto": "Eu deixo peças soltas."}],
	}
	tela.mostrar(prog)
	conferir(tela.conteudo.visible and not tela.aviso.visible, "com dados, o conteúdo")
	conferir(tela.perfil.text == "Ana" and tela.nivel.text == "Nível 2" and tela.nome_nivel.text == "Casual", "perfil e nível")
	conferir(tela.tendencia.text == "10 → 2,5" and tela.frase.text == "A IA está errando menos", "tendência: %s" % tela.tendencia.text)
	conferir(tela.guardados.text == "17", "erros guardados")
	conferir(tela.subtitulo.text.ends_with("(as últimas 2 de 35)"), "subtítulo: %s" % tela.subtitulo.text)
	conferir(tela.grafico.visible and tela.grafico.partidas.size() == 2 and not tela.vazio.visible, "o gráfico")
	conferir(tela.titulo_licoes.text == "Lições aprendidas (31)", "total de lições")
	var linha_mudanca := tela.mudancas.get_child(0).get_child(0) as Label
	var texto_licao := tela.licoes.get_child(0).get_child(1) as Label
	conferir(linha_mudanca.text == "11/12/2026 · nível 2", "a mudança: %s" % linha_mudanca.text)
	conferir(texto_licao.text == "“Eu deixo peças soltas.”", "a lição: %s" % texto_licao.text)
	prog.merge({"partidas": [], "total_partidas": 0, "tendencia": null, "mudancas": [], "licoes": [], "total_licoes": 0}, true)
	tela.mostrar(prog)
	conferir(not tela.grafico.visible and tela.vazio.visible and tela.vazio.text == TelaProgresso.SEM_PARTIDAS, "sem partidas")
	conferir(tela.tendencia.text == "—" and tela.titulo_licoes.text == "Lições aprendidas", "sem tendência e sem lições")
	conferir((tela.mudancas.get_child(0) as Label).text == TelaProgresso.SEM_MUDANCAS, "sem mudanças")
	conferir(tela.mudancas.get_child_count() == 1, "os itens antigos saem")
	tela.fechar.pressed.emit()
	conferir(comandos == [["fechar_progresso", {}]], "Fechar: %s" % [comandos])
	tela.free()


func _testar_seletor_perfil() -> void:
	var perfis := [
		{"chave": "principal", "nome": "Principal"}, {"chave": "jose", "nome": "José"},
		{"chave": "joana", "nome": "Joana"}, {"chave": "bia", "nome": "Bia"},
	]
	for i in 12:
		perfis.append({"chave": "p%d" % i, "nome": "Perfil %d" % i})
	conferir(SeletorPerfil.normalizar("José ÇÃO") == "jose cao", "busca sem acento e sem maiúscula")
	var achados := SeletorPerfil.filtrar(perfis, " jo ").map(func(p): return p["chave"])
	conferir(achados == ["jose", "joana"], "filtro pelo nome: %s" % [achados])
	conferir(SeletorPerfil.filtrar(perfis, "").size() == perfis.size(), "busca vazia, todos")
	conferir(SeletorPerfil.nome_de(perfis, "jose") == "José" and SeletorPerfil.nome_de(perfis, "sumiu") == "sumiu", "o nome do perfil")

	var s := SeletorPerfil.new()
	var escolhas := []
	s.escolheu.connect(func(c): escolhas.append(c))
	s.mostrar(perfis, "bia")
	conferir(s.botao.text == "Bia" and not s.lista.visible, "fechado, o escolhido no botão")
	s.botao.pressed.emit()
	conferir(s.lista.visible, "o botão abre a lista")
	conferir(s.nomes_na_lista().size() == perfis.size(), "todos os perfis na lista")
	conferir(s.rolagem.custom_minimum_size.y == SeletorPerfil.ALTURA_ITEM * 6.5, "muitos perfis: a lista rola, com meio item à mostra")
	conferir(SeletorPerfil.altura_da_lista(6) == SeletorPerfil.ALTURA_ITEM * 6 and SeletorPerfil.altura_da_lista(0) == SeletorPerfil.ALTURA_ITEM, "até 6, todos; nenhum, a linha do aviso")
	var bia := s.itens.find_child("Perfil_bia", false, false) as Button
	conferir(bia != null and Tema.tipo_do_botao(bia) == "escolhido", "o escolhido em violeta na lista")
	s.busca.text = "jo"
	s.busca.text_changed.emit("jo")
	conferir(s.nomes_na_lista() == PackedStringArray(["José", "Joana"]), "a busca filtra: %s" % [s.nomes_na_lista()])
	conferir(s.rolagem.custom_minimum_size.y == SeletorPerfil.ALTURA_ITEM * 2, "poucos achados, lista baixa")
	conferir(s.lista.size.y == s.lista.get_combined_minimum_size().y, "a caixa encolhe junto: %s" % s.lista.size)
	s.busca.text_submitted.emit("jo")
	conferir(escolhas == ["jose"] and not s.lista.visible, "Enter escolhe o primeiro e fecha")
	s.mostrar(perfis, "jose")
	s.abrir()
	conferir(s.busca.text == "", "abrir de novo limpa a busca")
	(s.itens.find_child("Perfil_jose", false, false) as Button).pressed.emit()
	conferir(escolhas == ["jose"] and not s.lista.visible, "escolher o mesmo só fecha")
	s.abrir()
	(s.itens.find_child("Perfil_p11", false, false) as Button).pressed.emit()
	conferir(escolhas == ["jose", "p11"], "escolher outro manda a chave")
	s.abrir()
	s.busca.text = "xyz"
	s.busca.text_changed.emit("xyz")
	conferir(s.nomes_na_lista().is_empty() and s.itens.get_child_count() == 1, "nada achado: um aviso")
	s.escolher_primeiro()
	conferir(escolhas.size() == 2 and s.lista.visible, "Enter sem achado não faz nada")
	var clique := InputEventMouseButton.new()
	clique.button_index = MOUSE_BUTTON_LEFT
	clique.pressed = true
	clique.position = s.lista.position + Vector2(10, 10)
	conferir(not s.clique_fora(clique), "clique dentro da lista não fecha")
	clique.position = s.lista.position + Vector2(-50, 10)
	conferir(s.clique_fora(clique), "clique fora da lista fecha")
	clique.button_index = MOUSE_BUTTON_WHEEL_DOWN
	conferir(not s.clique_fora(clique), "a roda fora da lista não fecha")
	s.fechar()
	clique.button_index = MOUSE_BUTTON_LEFT
	conferir(not s.clique_fora(clique), "lista fechada: nada a fazer")
	s.free()


## Um replay de exemplo: 1. f3 e5 2. g4 Qh4# (as FEN não importam aqui).
func _replay_de_exemplo(extra := {}) -> Dictionary:
	var quadros := [{"fen": Xadrez.FEN_INICIAL, "ultimo_lance": null, "xeque": null, "som": null}]
	for i in 4:
		quadros.append({
			"fen": Xadrez.FEN_INICIAL, "ultimo_lance": {"uci": "e2e4", "movimentos": [["e2", "e4"]]},
			"xeque": "e1" if i == 3 else null, "som": "xeque" if i == 3 else "lance",
		})
	return {
		"carregando": false, "erro": null, "origem": "lista", "id": 7.0, "favorita": false,
		"titulo": "A IA venceu por xeque-mate", "desfecho": "derrota",
		"detalhes": "10/12/2026 09:05 · Você de brancas · IA nível 2 (Casual)",
		"abertura": "Abertura Barnes", "cor_jogador": "brancas",
		"historico": ["1. f3 e5", "2. g4 Qh4#"], "quadros": quadros,
	}.merged(extra, true)


func _testar_replays() -> void:
	# A lista de lances do replay: qualquer lance em destaque, e o clique escolhe um.
	var lista := ListaLances.new()
	lista.clicavel = true
	var escolhidos := []
	lista.escolheu.connect(func(n: int): escolhidos.append(n))
	lista.mostrar(["3... e5", "4. Nf3 Nc6"], 2)
	conferir(lista.destacado() == "Nf3", "o segundo lance em destaque: " + lista.destacado())
	lista.mostrar(["3... e5", "4. Nf3 Nc6"], 0)
	conferir(lista.destacado() == "", "na posição inicial, nenhum")
	lista.mostrar(["3... e5", "4. Nf3 Nc6"])
	conferir(lista.destacado() == "Nc6", "sem dizer, o último")
	var clique := InputEventMouseButton.new()
	clique.button_index = MOUSE_BUTTON_LEFT
	clique.pressed = true
	lista.rotulo_do_lance(1).gui_input.emit(clique)
	lista.rotulo_do_lance(3).gui_input.emit(clique)
	conferir(escolhidos == [1, 3], "o clique diz o meio-lance (o … não conta): %s" % [escolhidos])
	conferir(lista.rotulo_do_lance(1).text == "e5" and lista.rotulo_do_lance(4) == null, "os rótulos dos lances")
	lista.free()

	# O painel do replay
	var painel := PainelReplay.new()
	var comandos := _gravar(painel)
	var idas := []
	painel.ir_para.connect(func(i: int, animar: bool): idas.append([i, animar]))
	painel.abrir(_replay_de_exemplo())
	conferir(idas == [[0, false]], "abre na posição inicial: %s" % [idas])
	conferir(painel.tocando and painel.botoes["Tocar"].legenda == "Pausar", "e toca sozinho")
	conferir(painel.titulo.text == "A IA venceu por xeque-mate", "o título")
	conferir(painel.titulo.get_theme_color("font_color") == Tema.VERMELHO, "derrota em vermelho")
	conferir(painel.posicao.text == "Início · 4 lances" and painel.barra.max_value == 4.0, "a barra e a posição")
	conferir(painel.botoes["Voltar"].disabled and not painel.botoes["Avancar"].disabled, "no início, só para a frente")
	conferir(painel.estrela.visible and not painel.estrela.get_meta("favorita"), "a estrela vazia")
	painel._process(PainelReplay.ESPERA_INICIAL_S + 0.01)
	conferir(idas[-1] == [1, true] and painel.indice == 1, "tocando, anda um lance animado")
	painel.esperando = true
	painel._process(5.0)
	conferir(painel.indice == 1, "espera as peças pararem")
	painel.esperando = false
	painel.velocidade = 4.0
	painel._process(PainelReplay.INTERVALO_S / 4.0 + 0.01)
	conferir(painel.indice == 2 and painel.posicao.text == "Lance 2 de 4", "4×: o próximo vem antes")
	conferir(painel.lances.destacado() == "e5", "o lance atual em destaque")
	painel.avancar()
	conferir(not painel.tocando and idas[-1] == [3, true], "avançar pausa e anima o lance")
	painel.voltar()
	conferir(idas[-1] == [2, false], "voltar vai direto")
	painel.ir(0)
	painel.ir(4, true)
	conferir(idas[-1] == [4, false], "pulo longe não anima")
	conferir(painel.botoes["Fim"].disabled and painel.posicao.text == "Lance 4 de 4", "no fim")
	painel.alternar()
	conferir(painel.indice == 0 and painel.tocando, "tocar no fim recomeça")
	painel.lances.escolheu.emit(2)
	conferir(painel.indice == 2 and not painel.tocando, "clicar num lance vai até ele")
	painel.barra.value_changed.emit(3.0)  # o arrasto do mouse
	conferir(painel.indice == 3 and painel.barra.value == 3.0, "a barra também")
	var n_idas := idas.size()
	painel.abrir(_replay_de_exemplo({"favorita": true}))
	conferir(idas.size() == n_idas and painel.indice == 3, "a estrela mudou: o replay continua onde estava")
	conferir(painel.estrela.get_meta("favorita"), "a estrela cheia")
	painel.estrela.pressed.emit()
	painel.fechar.pressed.emit()
	conferir(comandos == [["marcar_replay", {"id": 7, "favorita": false}], ["fechar_replay", {}]], "comandos do replay: %s" % [comandos])
	conferir(comandos[0][1]["id"] is int, "o id vai como inteiro")
	painel.abrir(_replay_de_exemplo({"origem": "fim", "id": null}))
	conferir(not painel.estrela.visible and painel.indice == 0, "da tela de fim antes da análise: sem estrela, do início")
	painel.ir(2)
	painel.abrir(_replay_de_exemplo({"origem": "fim", "id": 9.0}))
	conferir(painel.estrela.visible and painel.indice == 2, "a análise gravou: a estrela aparece e o replay segue onde estava")
	conferir(PainelReplay.texto_da_posicao(0, 1) == "Início · 1 lance", "um lance só")
	painel.free()

	# A lista de replays
	var tela := TelaReplays.new()
	comandos = _gravar(tela)
	var item := {
		"id": 3.0, "data": "11/12/2026 20:15", "desfecho": "vitoria", "texto": "Você venceu",
		"cor_jogador": "pretas", "ia": "IA nível 2 (Casual)", "lances": 23, "abertura": "", "favorita": false,
	}
	var favorita := item.merged({"id": 5.0, "favorita": true, "abertura": "Defesa Siciliana", "lances": 1}, true)
	tela.mostrar({"carregando": true, "erro": null})
	conferir(tela.aviso.visible and tela.aviso.text == "Lendo as partidas..." and not tela.rolagem.visible, "lendo")
	var dados := {"carregando": false, "erro": null, "perfil": "Ana", "itens": [favorita, item]}
	tela.mostrar(dados)
	conferir(tela.cartoes().size() == 2 and not tela.aviso.visible and tela.perfil.text == "Ana", "duas partidas")
	var primeira: Control = tela.cartoes()[0]
	conferir((primeira.find_child("Detalhes", true, false) as Label).text == "Você de pretas · IA nível 2 (Casual) · 1 lance", "os detalhes")
	conferir((primeira.find_child("Abertura", true, false) as Label).text == "Defesa Siciliana", "a abertura")
	conferir(tela.cartoes()[1].find_child("Abertura", true, false) == null, "sem abertura, sem a linha")
	conferir((primeira.find_child("Estrela", true, false) as Button).get_meta("favorita"), "a estrela da favorita")
	(primeira.find_child("Assistir", true, false) as Button).pressed.emit()
	(tela.cartoes()[1].find_child("Estrela", true, false) as Button).pressed.emit()
	tela.fechar.pressed.emit()
	conferir(comandos == [["abrir_replay", {"id": 5}], ["marcar_replay", {"id": 3, "favorita": true}], ["fechar_replays", {}]], "comandos da lista: %s" % [comandos])
	(tela.filtro.fila.get_child(1) as Button).pressed.emit()
	conferir(tela.mostrando == "favoritas" and tela.cartoes().size() == 1, "o filtro das favoritas")
	conferir(comandos.size() == 3, "o filtro é só da tela")
	dados["itens"] = [item]
	tela.mostrar(dados)
	conferir(tela.aviso.visible and tela.aviso.text == TelaReplays.SEM_FAVORITAS, "sem favoritas")
	(tela.filtro.fila.get_child(0) as Button).pressed.emit()
	conferir(tela.cartoes().size() == 1, "todas de novo")
	dados["itens"] = []
	tela.mostrar(dados)
	conferir(tela.aviso.text == TelaReplays.SEM_PARTIDAS, "sem partidas")
	tela.mostrar(dados, {"carregando": true, "erro": null})
	conferir(tela.aviso.text == "Abrindo o replay...", "abrindo")
	tela.mostrar(dados, {"carregando": false, "erro": "Não deu para abrir o replay: x"})
	conferir(tela.aviso.text.begins_with("Não deu"), "o erro ao abrir")
	conferir(TelaReplays.itens_filtrados([item, favorita], "favoritas") == [favorita], "filtrar")
	tela.free()


func _testar_icone() -> void:
	var Gerador := preload("res://ferramentas/gerar_icone.gd")
	var svg := FileAccess.get_file_as_string(Gerador.SVG)
	var pngs: Array[PackedByteArray] = []
	for tamanho in Gerador.TAMANHOS:
		var imagem: Image = Gerador.desenhar(svg, tamanho)
		conferir(imagem != null and imagem.get_size() == Vector2i(tamanho, tamanho), "ícone em %d px" % tamanho)
		if imagem != null:
			pngs.append(imagem.save_png_to_buffer())
	if pngs.size() != Gerador.TAMANHOS.size():
		return
	var ico: PackedByteArray = Gerador.montar_ico(Gerador.TAMANHOS, pngs)
	conferir(ico.decode_u16(2) == 1 and ico.decode_u16(4) == Gerador.TAMANHOS.size(), "cabeçalho do .ico")
	var ultima := 6 + 16 * (Gerador.TAMANHOS.size() - 1)
	conferir(ico[6] == 16 and ico[ultima] == 0, "16 px e 256 px (gravado como 0) nas entradas")
	var posicao := ico.decode_u32(ultima + 12)
	conferir(ico.slice(posicao, posicao + 4) == PackedByteArray([0x89, 0x50, 0x4E, 0x47]), "cada imagem é um PNG")
	conferir(
		FileAccess.get_file_as_bytes(Gerador.ICO) == ico,
		"icone.ico em dia com o icone.svg (rode a ferramentas/gerar_icone.gd)"
	)
