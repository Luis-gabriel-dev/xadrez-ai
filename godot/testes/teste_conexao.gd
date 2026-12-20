extends SceneTree
## A cena principal de verdade, sem janela, joga contra um servidor Python pela interface:
##   godot --headless --path godot --script res://testes/teste_conexao.gd -- --porta N
## O pytest (tests/godot/) sobe o servidor com a IA roteirizada para responder 1... e5.
## Jogar, Encerrar, Replay e Nova partida são os botões da interface; o clique em e2 passa
## pelo raio da câmera, como o do mouse. No fim, o replay da partida e a lista de replays.

const LIMITE_S := 30.0

var principal: Principal
var passo := 0
var inicio_ms := 0
var quadros_saindo := 0
var peao_e2: Node3D
## O título do anúncio do fim, quando ele estava na tela.
var anuncio_visto := ""


func _initialize() -> void:
	principal = load("res://cenas/principal.tscn").instantiate()
	root.add_child(principal)
	inicio_ms = Time.get_ticks_msec()


func _process(_delta: float) -> bool:
	if Time.get_ticks_msec() - inicio_ms > LIMITE_S * 1000.0:
		return _falhar("tempo esgotado no passo %d" % passo)
	var p := principal.partida()
	match passo:
		0:
			if principal.estado.get("tela") == "inicial":
				if not principal.tela_inicial.visible or principal.painel.visible:
					return _falhar("na tela inicial, só a tela inicial aparece")
				principal.tela_inicial.jogar.pressed.emit()
				passo = 1
		1:
			if not p.is_empty():
				if principal.tela_inicial.visible or not principal.painel.visible:
					return _falhar("na partida, o painel aparece e a tela inicial some")
				if principal.painel.situacao.text != p["situacao"]:
					return _falhar("situação no painel: '%s'" % principal.painel.situacao.text)
				var cam := principal.camera.camera
				var ponto := cam.unproject_position(Xadrez.casa_para_pos("e2") + Vector3(0, 0.3, 0))
				var casa := principal.casa_na_tela(ponto)
				if casa != "e2":
					return _falhar("o raio no peão de e2 achou '%s'" % casa)
				peao_e2 = principal.pecas.no_em("e2")
				principal.clicar(casa)
				passo = 2
		2:
			if p.get("selecionada") == "e2" and p.get("destinos", {}).has("e4"):
				if not principal.tabuleiro.marca_visivel("e4"):
					return _falhar("e4 devia estar marcada")
				principal.clicar("e4")
				passo = 3
		3:
			var letras := principal.pecas.letras()
			var parado := not principal.animacoes.ocupada()
			if parado and letras.get("e4") == "P" and letras.get("e5") == "p":
				if p["historico"] != ["1. e4 e5"]:
					return _falhar("histórico: %s" % [p["historico"]])
				if not principal.painel.lances.texto().contains("1. e4 e5"):
					return _falhar("o painel devia mostrar 1. e4 e5")
				# O peão andou (o mesmo nó, animado) e as duas peças pousaram no centro da casa.
				if principal.pecas.no_em("e4") != peao_e2:
					return _falhar("o peão de e4 devia ser o mesmo nó que saiu de e2")
				for casa in ["e4", "e5"]:
					if principal.pecas.no_em(casa).position != Xadrez.casa_para_pos(casa):
						return _falhar("a peça de %s não pousou no lugar" % casa)
				print("OK: 1. e4 e5 na cena")
				principal.painel.botoes["Encerrar"].pressed.emit()
				passo = 4
		4:
			var fim = p.get("fim")
			# Antes da tela de fim vem o anúncio, e a tela de fim espera ele acabar.
			if principal.anuncio.ocupado():
				anuncio_visto = principal.anuncio.titulo.text
				if principal.tela_fim.visible:
					return _falhar("a tela de fim não aparece durante o anúncio")
			if fim is Dictionary and not fim.get("analisando") and not principal.animando_fim():
				if anuncio_visto != "Partida encerrada":
					return _falhar("o anúncio devia ter aparecido: '%s'" % anuncio_visto)
				print("OK: anúncio: " + anuncio_visto)
				if not principal.tela_fim.visible or principal.tela_fim.titulo.text == "":
					return _falhar("a tela de fim devia aparecer com o resultado")
				if not principal.painel.botoes["Dica"].disabled:
					return _falhar("no fim, os botões da partida ficam desligados")
				print("OK: fim: " + principal.tela_fim.titulo.text)
				principal.tela_fim.replay.pressed.emit()
				passo = 10
		10:
			# O replay da tela de fim: as três posições, no lugar do painel e da tela de fim.
			if principal.em_replay and not principal.animacoes.ocupada():
				var replay := principal.painel_replay
				if replay.quadros.size() != 3 or principal.painel.visible or principal.tela_fim.visible:
					return _falhar("o replay devia tomar a tela com 3 posições (%d)" % replay.quadros.size())
				replay.botoes["Fim"].pressed.emit()
				passo = 11
		11:
			var letras := principal.pecas.letras()
			if not principal.animacoes.ocupada() and letras.get("e4") == "P" and letras.get("e5") == "p":
				principal.painel_replay.botoes["Inicio"].pressed.emit()
				if principal.pecas.letras().get("e2") != "P" or principal.pecas.letras().has("e4"):
					return _falhar("o Início do replay devia voltar à posição inicial")
				print("OK: replay da partida")
				principal.painel_replay.fechar.pressed.emit()
				passo = 12
		12:
			if not principal.em_replay and p.get("fim") is Dictionary:
				if not principal.tela_fim.visible or not principal.painel.visible:
					return _falhar("fechado o replay, a tela de fim e o painel voltam")
				if principal.pecas.letras().get("e4") != "P":
					return _falhar("fechado o replay, o tabuleiro volta à posição da partida")
				principal.tela_fim.nova.pressed.emit()
				passo = 5
		5:
			if principal.estado.get("tela") == "inicial":
				if not principal.tela_inicial.visible or principal.tela_fim.visible:
					return _falhar("Nova partida devia voltar à tela inicial")
				print("OK: nova partida")
				principal.tela_inicial.replays.pressed.emit()
				passo = 13
		13:
			var lista = principal.estado.get("replays")
			if lista is Dictionary and not lista.get("carregando"):
				var cartoes := principal.tela_replays.cartoes()
				if not principal.tela_replays.visible or cartoes.size() != 1:
					return _falhar("a lista de replays devia mostrar a partida (%d)" % cartoes.size())
				(cartoes[0].find_child("Assistir", true, false) as Button).pressed.emit()
				passo = 14
		14:
			if principal.em_replay:
				if principal.tela_replays.visible or principal.tela_inicial.visible:
					return _falhar("o replay da lista esconde a lista e a tela inicial")
				if principal.camera.elevacao != Principal.ELEVACAO_REPLAY:
					return _falhar("o replay da lista olha de cima")
				print("OK: replay da lista")
				principal.conexao.enviar("fechar_replay")
				passo = 15
		15:
			if not principal.em_replay and principal.tela_replays.visible:
				if principal.camera.elevacao == Principal.ELEVACAO_REPLAY:
					return _falhar("fechado o replay, a câmera volta")
				principal.tela_replays.fechar.pressed.emit()
				principal.conexao.enviar("sair")
				passo = 6
		6:
			# Dá alguns quadros para o "sair" ir embora antes de fechar.
			quadros_saindo += 1
			if quadros_saindo > 10:
				quit(0)
				return true
	return false


func _falhar(texto: String) -> bool:
	printerr("FALHOU: " + texto)
	quit(1)
	return true
