extends SceneTree
## As animações rodando de verdade, quadro a quadro, sem janela e sem servidor:
##   godot --headless --path godot --script res://testes/teste_animacoes.gd
## Os lances são escritos aqui do jeito que o servidor manda (`ultimo_lance`).

const LIMITE_S := 15.0
const INICIO := "4k3/P7/8/3pP3/8/8/8/4K2R w K d6 0 1"
## Seis lances seguidos, todos na fila de uma vez: en passant, rei, roque, rei, promoção
## e captura no destino.
const LANCES := [
	[{"movimentos": [["e5", "d6"]], "capturada": "d5", "promocao": null}, "4k3/P7/3P4/8/8/8/8/4K2R b K - 0 1"],
	[{"movimentos": [["e8", "f7"]], "capturada": null, "promocao": null}, "8/P4k2/3P4/8/8/8/8/4K2R w K - 1 2"],
	[{"movimentos": [["e1", "g1"], ["h1", "f1"]], "capturada": null, "promocao": null}, "8/P4k2/3P4/8/8/8/8/5RK1 b - - 2 2"],
	[{"movimentos": [["f7", "e6"]], "capturada": null, "promocao": null}, "8/P7/3Pk3/8/8/8/8/5RK1 w - - 3 3"],
	[{"movimentos": [["a7", "a8"]], "capturada": null, "promocao": "dama"}, "Q7/8/3Pk3/8/8/8/8/5RK1 b - - 0 3"],
	[{"movimentos": [["e6", "d6"]], "capturada": "d6", "promocao": null}, "Q7/8/3k4/8/8/8/8/5RK1 w - - 0 4"],
]

var pecas: Pecas
var animacoes: Animacoes
var falhas := 0
var passo := 0
var inicio_ms := 0
var quadros := 0
var torre: Node3D
var peao_e5: Node3D
var cavalo: Node3D
var maior_peao := 0.0
var maior_cavalo := 0.0
var menor_saindo := 0.0
var dama_cresceu := false
var acabou := false
var pousados := []


func _initialize() -> void:
	pecas = Pecas.new()
	root.add_child(pecas)
	animacoes = Animacoes.new()
	animacoes.pecas = pecas
	root.add_child(animacoes)
	animacoes.terminou.connect(func(): acabou = true)
	animacoes.pousou.connect(func(sons): pousados.append_array(sons))
	animacoes.sincronizar_ja(INICIO)
	torre = pecas.no_em("h1")
	peao_e5 = pecas.no_em("e5")
	for i in LANCES.size():
		animacoes.receber(LANCES[i][1], LANCES[i][0], ["som%d" % i])
	conferir(animacoes.ocupada(), "a fila começa a tocar")
	inicio_ms = Time.get_ticks_msec()


func conferir(condicao: bool, texto: String) -> void:
	if not condicao:
		falhas += 1
		printerr("FALHOU: " + texto)


func _process(_delta: float) -> bool:
	quadros += 1
	if Time.get_ticks_msec() - inicio_ms > LIMITE_S * 1000.0:
		conferir(false, "tempo esgotado no passo %d" % passo)
		return _sair()
	match passo:
		0:
			_observar()
			if acabou:
				_conferir_fim()
				_comecar_pulo_do_cavalo()
				passo = 1
		1:
			_observar()
			if acabou:
				conferir(maior_cavalo > maior_peao + 0.3, "o cavalo pula mais alto que o peão anda")
				conferir(cavalo.position == Xadrez.casa_para_pos("f6"), "o cavalo pousa em f6")
				# Interromper: o lance começa e a tela inicial chega no meio dele.
				animacoes.receber(
					"rnbqkb1r/pppppppp/5n2/8/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 2 2",
					{"movimentos": [["g1", "f3"]], "capturada": null, "promocao": null},
				)
				quadros = 0
				passo = 2
		2:
			if quadros == 3:
				conferir(animacoes.ocupada(), "a animação estava no meio")
				animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
				conferir(not animacoes.ocupada(), "sincronizar_ja para tudo")
				conferir(pecas.letras() == Xadrez.pecas_da_fen(Xadrez.FEN_INICIAL), "volta à posição inicial")
				for casa in pecas.letras():
					conferir(pecas.no_em(casa).position == Xadrez.casa_para_pos(casa), "parada em " + casa)
				passo = 3
		3:
			print("OK: animações")
			return _sair()
	return false


func _observar() -> void:
	if is_instance_valid(peao_e5) and peao_e5.get_parent():
		maior_peao = maxf(maior_peao, peao_e5.position.y)
	if cavalo:
		maior_cavalo = maxf(maior_cavalo, cavalo.position.y)
	for filho in pecas.get_children():
		if filho.name.begins_with("Saindo_"):
			menor_saindo = minf(menor_saindo, filho.position.y)
	var dama := pecas.no_em("a8")
	if dama and pecas.letras().get("a8") == "Q" and dama.scale.x < 0.9:
		dama_cresceu = true


func _conferir_fim() -> void:
	var esperado := Xadrez.pecas_da_fen(LANCES[-1][1])
	conferir(pecas.letras() == esperado, "as peças batem com a última FEN: %s" % [pecas.letras()])
	for casa in esperado:
		var no := pecas.no_em(casa)
		conferir(no.position == Xadrez.casa_para_pos(casa), "parada no centro de " + casa)
		conferir(no.scale == Vector3.ONE, "tamanho normal em " + casa)
	conferir(pecas.no_em("f1") == torre, "a torre do roque é o mesmo nó, levado de h1 a f1")
	conferir(maior_peao > 0.1, "o peão anda em arco")
	conferir(menor_saindo < -0.5, "a peça capturada afunda")
	conferir(dama_cresceu, "a dama da promoção cresce no lugar")
	conferir(pousados == ["som0", "som1", "som2", "som3", "som4", "som5"], "cada som toca quando o seu lance pousa: %s" % [pousados])
	var saindo := 0
	for filho in pecas.get_children():
		if filho.name.begins_with("Saindo_") and not filho.is_queued_for_deletion():
			saindo += 1
	conferir(saindo == 0, "as capturadas foram apagadas")


func _comecar_pulo_do_cavalo() -> void:
	acabou = false
	maior_peao = 0.0
	animacoes.sincronizar_ja(Xadrez.FEN_INICIAL)
	peao_e5 = pecas.no_em("e2")
	animacoes.receber(
		"rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1",
		{"movimentos": [["e2", "e4"]], "capturada": null, "promocao": null},
	)
	cavalo = pecas.no_em("g8")
	animacoes.receber(
		"rnbqkb1r/pppppppp/5n2/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 1 2",
		{"movimentos": [["g8", "f6"]], "capturada": null, "promocao": null},
	)


func _sair() -> bool:
	print("%d falha(s)" % falhas)
	quit(1 if falhas > 0 else 0)
	return true
