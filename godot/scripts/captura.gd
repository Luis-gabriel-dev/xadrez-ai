class_name Captura
extends Node
## Com "-- --captura=arquivo.png [--cliques=e2,e4,dica,...]": faz as ações pedidas, uma
## de cada vez, pelo mesmo caminho do mouse e dos botões; espera a IA, a análise e as
## animações entre elas; salva a imagem da tela e fecha o jogo. Serve para conferir a
## tela sem o editor.
##
## Ações: uma casa ("e2") é um clique pelo raio da câmera; dica, explicar, desfazer,
## virar, som e encerrar são os botões do painel; dama, torre, bispo e cavalo, os da
## promoção; sim e nao, os do aviso; resumo e nova, os da tela de fim; jogar e
## perfil=NOME, os da tela inicial; progresso e fechar_progresso abrem e fecham o
## progresso da IA (pela tela inicial ou pela de fim); painel esconde ou mostra o painel;
## perfis abre a lista de perfis da tela inicial; minimizar e voltar minimizam e trazem de
## volta a tela de fim. Replays: replays abre a lista (tela inicial) e fechar_replays a
## fecha; favoritas e todas trocam o filtro; assistir e estrela_lista são os da primeira
## linha; replay é o da tela de fim; no replay, avancar, recuar, inicio, final e tocar
## são os botões de andar, estrela é a estrela e fechar_replay o Fechar.

## Pausa depois de cada ação, para o servidor responder.
const PAUSA_S := 0.5
## Antes da primeira ação e antes da imagem: a janela abrir e a cena assentar.
const ASSENTAR_S := 1.0
## Sem terminar nesse tempo, salva assim mesmo e avisa.
const LIMITE_S := 300.0
## A abertura da janela não conta para o maior quadro.
const IGNORAR_QUADROS_S := 3.0

const BOTOES_DO_PAINEL := {
	"dica": "Dica", "explicar": "Explicar", "desfazer": "Desfazer", "virar": "Virar",
	"som": "Som", "encerrar": "Encerrar",
}
const PECAS_DA_PROMOCAO := ["dama", "torre", "bispo", "cavalo"]

var principal: Principal
var arquivo := ""
var acoes: Array[String] = []
## O quadro mais lento depois da abertura, para provar que a tela não congela.
var maior_quadro := 0.0

var _espera := ASSENTAR_S
var _tempo := 0.0
var _terminou := false


func _init(principal_: Principal, arquivo_: String, acoes_: Array[String]) -> void:
	name = "Captura"
	principal = principal_
	arquivo = arquivo_
	acoes = acoes_


## {"arquivo": caminho, "acoes": [...]} dos argumentos do usuário, ou {} sem --captura.
static func opcoes_dos_argumentos(argumentos: PackedStringArray) -> Dictionary:
	var arquivo := ""
	var acoes: Array[String] = []
	for i in argumentos.size():
		var a := argumentos[i]
		var proximo := argumentos[i + 1] if i + 1 < argumentos.size() else ""
		if a.begins_with("--captura="):
			arquivo = a.substr(len("--captura="))
		elif a == "--captura":
			arquivo = proximo
		elif a.begins_with("--cliques="):
			acoes = _acoes(a.substr(len("--cliques=")))
		elif a == "--cliques":
			acoes = _acoes(proximo)
	if arquivo == "":
		return {}
	return {"arquivo": arquivo, "acoes": acoes}


static func _acoes(texto: String) -> Array[String]:
	var saida: Array[String] = []
	for parte in texto.split(","):
		var acao := parte.strip_edges()
		if acao != "":
			saida.append(acao)
	return saida


## Se ainda é preciso esperar antes da próxima ação: nenhum estado chegou, a IA pensa ou
## é a vez dela, o lance do jogador está sendo conferido (modo iniciante), ou a análise e
## o resumo do fim ainda não chegaram, ou o progresso ainda está sendo lido.
static func ocupado(estado: Dictionary) -> bool:
	if estado.is_empty():
		return true
	for campo in ["progresso", "replays", "replay"]:
		var aberto = estado.get(campo)
		if aberto is Dictionary and aberto.get("carregando"):
			return true
	if estado.get("tela") != "partida" or not estado.get("partida") is Dictionary:
		return false
	var p: Dictionary = estado["partida"]
	var fim = p.get("fim")
	if fim is Dictionary:
		return bool(fim.get("analisando")) or bool(fim.get("preparando_resumo"))
	if p.get("pensando") or not p.get("vez_do_jogador"):
		return true
	# Vez do jogador e bloqueado sem promoção nem aviso: conferindo o lance.
	return bool(p.get("bloqueado")) and not p.get("promocao") and p.get("aviso") == null


func _process(delta: float) -> void:
	if _terminou:
		return
	_tempo += delta
	if _tempo > IGNORAR_QUADROS_S:
		maior_quadro = maxf(maior_quadro, delta)
	if _tempo > LIMITE_S:
		print("[captura] passou de %d s esperando; salvando assim mesmo" % LIMITE_S)
		_salvar()
		return
	_espera -= delta
	if _espera > 0.0:
		return
	if ocupado(principal.estado) or principal.animacoes.ocupada() or principal.animando_fim():
		_espera = 0.2
		return
	if acoes.is_empty():
		_salvar()
		return
	var acao: String = acoes.pop_front()
	_espera = ASSENTAR_S if acao == "jogar" or acao == "nova" else PAUSA_S
	fazer(acao)


## Faz uma ação pelo caminho que a pessoa usaria. Devolve false se não deu.
func fazer(acao: String) -> bool:
	if acao.begins_with("perfil="):
		var tela := principal.tela_inicial
		tela.campo_perfil.text = acao.substr(len("perfil="))
		return _apertar(tela.find_child("Criar", true, false) as Button, acao)
	if BOTOES_DO_PAINEL.has(acao):
		return _apertar(principal.painel.botoes[BOTOES_DO_PAINEL[acao]], acao)
	if acao in PECAS_DA_PROMOCAO:
		return _apertar(principal.dialogos.promocao.find_child(acao, true, false) as Button, acao)
	match acao:
		"sim":
			return _apertar(principal.dialogos.aviso.find_child("Jogar", true, false) as Button, acao)
		"nao":
			return _apertar(principal.dialogos.aviso.find_child("Outro", true, false) as Button, acao)
		"resumo":
			return _apertar(principal.tela_fim.botao_resumo, acao)
		"nova":
			return _apertar(principal.tela_fim.nova, acao)
		"minimizar":
			return _apertar(principal.tela_fim.botao_minimizar, acao)
		"voltar":
			return _apertar(principal.tela_fim.botao_voltar, acao)
		"jogar":
			return _apertar(principal.tela_inicial.jogar, acao)
		"progresso":
			var tela: Control = principal.tela_inicial
			if not tela.visible:
				tela = principal.tela_fim
			return _apertar(tela.progresso, acao)
		"fechar_progresso":
			return _apertar(principal.tela_progresso.fechar, acao)
		"painel":
			return _apertar(principal.botao_painel, acao)
		"perfis":
			return _apertar(principal.tela_inicial.perfil.botao, acao)
		"replays":
			return _apertar(principal.tela_inicial.replays, acao)
		"fechar_replays":
			return _apertar(principal.tela_replays.fechar, acao)
		"favoritas", "todas":
			var botao := principal.tela_replays.filtro.fila.get_child(0 if acao == "todas" else 1)
			return _apertar(botao as Button, acao)
		"assistir", "estrela_lista":
			var cartoes := principal.tela_replays.cartoes()
			if cartoes.is_empty():
				print("[captura] %s: a lista de replays está vazia" % acao)
				return false
			var nome := "Assistir" if acao == "assistir" else "Estrela"
			return _apertar(cartoes[0].find_child(nome, true, false) as Button, acao)
		"replay":
			return _apertar(principal.tela_fim.replay, acao)
		"avancar", "recuar", "inicio", "final", "tocar":
			var nomes := {"avancar": "Avancar", "recuar": "Voltar", "inicio": "Inicio", "final": "Fim", "tocar": "Tocar"}
			return _apertar(principal.painel_replay.botoes[nomes[acao]], acao)
		"estrela":
			return _apertar(principal.painel_replay.estrela, acao)
		"fechar_replay":
			return _apertar(principal.painel_replay.fechar, acao)
	if e_casa(acao):
		return _clicar_na_casa(acao)
	print("[captura] ação desconhecida: %s" % acao)
	return false


static func e_casa(texto: String) -> bool:
	return texto.length() == 2 and Xadrez.COLUNAS.contains(texto[0]) and "12345678".contains(texto[1])


## Os pontos da casa (e da peça em cima dela) que a captura tenta, em ordem: o meio da
## peça, o centro da casa, o alto da peça e os cantos. Uma peça mais perto da câmera
## pode cobrir o centro; aí a pessoa clicaria na parte que aparece.
const PONTOS_DA_CASA := [
	Vector3(0.0, 0.3, 0.0), Vector3.ZERO, Vector3(0.0, 0.7, 0.0),
	Vector3(0.3, 0.0, -0.3), Vector3(-0.3, 0.0, -0.3), Vector3(0.3, 0.0, 0.3), Vector3(-0.3, 0.0, 0.3),
]


## Clica na casa pelo raio da câmera, como o mouse, no primeiro ponto dela que aparece.
## Se nenhum aparece, clica no centro e avisa o que o raio acertou.
func _clicar_na_casa(casa: String) -> bool:
	var camera := principal.camera.camera
	var centro := Xadrez.casa_para_pos(casa)
	var acertou := ""
	for desvio in PONTOS_DA_CASA:
		var ponto := camera.unproject_position(centro + desvio)
		acertou = principal.casa_na_tela(ponto)
		if acertou == casa:
			break
	if acertou != casa:
		acertou = principal.casa_na_tela(camera.unproject_position(centro))
		print("[captura] %s: o raio acertou %s" % [casa, acertou if acertou != "" else "nada"])
	principal.clicar(acertou)
	return acertou == casa


func _apertar(botao: Button, acao: String) -> bool:
	if botao == null or not botao.is_visible_in_tree() or botao.disabled:
		print("[captura] %s: o botão não está na tela agora" % acao)
		return false
	botao.pressed.emit()
	return true


func _salvar() -> void:
	_terminou = true
	await get_tree().create_timer(ASSENTAR_S).timeout
	var sem_janela := DisplayServer.get_name() == "headless"
	var imagem: Image = null
	if not sem_janela:
		# Sem janela, nada é desenhado e esse sinal nunca chega.
		await RenderingServer.frame_post_draw
		imagem = get_viewport().get_texture().get_image()
	var codigo := 0
	if imagem == null or imagem.is_empty():
		print("[captura] a tela não tem imagem (rodando sem janela?)")
		codigo = 1
	else:
		DirAccess.make_dir_recursive_absolute(arquivo.get_base_dir())
		var erro := imagem.save_png(arquivo)
		if erro == OK:
			print("Imagem salva em %s" % arquivo)
		else:
			print("[captura] não consegui salvar %s (erro %d)" % [arquivo, erro])
			codigo = 1
	if _tempo > IGNORAR_QUADROS_S:
		print("[medidor] maior quadro: %.2f s" % maior_quadro)
	get_tree().quit(codigo)
