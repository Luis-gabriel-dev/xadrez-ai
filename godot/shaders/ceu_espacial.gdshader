// O fundo espacial, no estilo das fotos do Hubble e de astrofotografia (docs/VISUAL.md):
// - céu quase preto; a nebulosa só em algumas regiões, com borda irregular;
// - nebulosas com estrutura: corpo, filamentos e faixas de poeira escura que cortam a luz
//   e escondem as estrelas de trás;
// - estrelas numa lei de potência: muitas fracas e minúsculas, poucas fortes com halo e
//   picos de difração; cor pela temperatura (laranja, amarela, branca, azul).
// No passe do cubemap (luz ambiente e reflexos) entra só a nebulosa, sem estrelas.
shader_type sky;

#include "res://shaders/ruido.gdshaderinc"

uniform vec3 cor_fundo : source_color = vec3(0.004, 0.003, 0.006);
// Nebulosa de emissão (hidrogênio): carmim, puxado para o magenta.
uniform vec3 cor_emissao : source_color = vec3(0.7, 0.05, 0.2);
uniform vec3 cor_emissao_clara : source_color = vec3(1.0, 0.4, 0.55);
// Nuvem de poeira iluminada: caramelo e laranja.
uniform vec3 cor_poeira : source_color = vec3(0.8, 0.42, 0.2);
// Nebulosa de reflexão: o azul em volta das estrelas fortes.
uniform vec3 cor_reflexao : source_color = vec3(0.22, 0.45, 1.0);
uniform float brilho_nebulosa = 1.0;
uniform float brilho_estrelas = 1.0;
uniform float densidade_estrelas = 1.0;
// O ângulo que um pixel cobre (radianos). principal.gd acerta pelo FOV e pela altura da janela.
uniform float tamanho_pixel = 0.0009;
// As duas regiões de nebulosa: a carmim fica atrás das pretas (vista pelas brancas) e a
// caramelo atrás das brancas.
uniform vec3 centro_carmim = vec3(-0.15, 0.3, -1.0);
uniform float raio_carmim = 0.95;
uniform vec3 centro_caramelo = vec3(0.35, 0.35, 1.0);
uniform float raio_caramelo = 0.8;

float ridged(vec3 p) {
	return 1.0 - abs(2.0 * fbm(p) - 1.0);
}

// Máscara de uma região: 1 perto do centro, some na borda, com a borda recortada pelo ruído.
float regiao(vec3 d, vec3 centro, float raio, float recorte) {
	float c = dot(d, normalize(centro));
	float m = smoothstep(cos(raio), cos(raio * 0.25), c);
	return m * smoothstep(0.25, 0.65, recorte + m * 0.35);
}

vec3 cor_estrela(float t) {
	vec3 c = mix(vec3(1.0, 0.52, 0.28), vec3(1.0, 0.84, 0.62), smoothstep(0.0, 0.35, t));
	c = mix(c, vec3(0.95, 0.96, 1.0), smoothstep(0.35, 0.7, t));
	return mix(c, vec3(0.58, 0.74, 1.0), smoothstep(0.7, 1.0, t));
}

// Uma camada de estrelas pequenas: uma por célula, no máximo, perto do centro da célula
// (para o brilho não ser cortado pela borda). O tamanho vem do pixel, não do mundo.
vec3 estrelas_pequenas(vec3 d, float escala, float chance, float b_min, float b_max,
		float expoente, float quente, float pixel, float halo) {
	vec3 c = d * escala;
	vec3 id = floor(c);
	vec3 h = hash33(id);
	if (h.x > chance) {
		return vec3(0.0);
	}
	vec3 h2 = hash33(id + vec3(31.7));
	vec3 direcao = normalize(id + 0.5 + (h2 - 0.5) * 0.45);
	// Projetada no céu, a estrela tem que cair na própria célula, longe da borda: só a
	// célula do pixel é olhada, então um brilho perto da borda sairia cortado.
	vec3 dentro = direcao * escala - id;
	if (any(lessThan(dentro, vec3(0.2))) || any(greaterThan(dentro, vec3(0.8)))) {
		return vec3(0.0);
	}
	float angulo = length(d - direcao);
	float brilho = mix(b_min, b_max, pow(h.y, expoente));
	float sigma = pixel * 0.75;
	float luz = exp(-(angulo * angulo) / (sigma * sigma)) + exp(-angulo / (pixel * 2.5)) * halo;
	return cor_estrela(h.z * (1.0 - quente) + quente * h.z * h.z) * brilho * luz;
}

// As estrelas fortes: poucas, com halo, picos de difração e às vezes um brilho azul em
// volta. Olham as células vizinhas, porque o brilho passa da própria célula.
// Até onde o brilho de uma estrela forte vai (radianos). Precisa ser menor que uma célula
// (1/escala), para as vizinhas olhadas bastarem.
const float ALCANCE_FORTE = 0.13;

vec3 estrelas_fortes(vec3 d, float escala, float chance, float pixel, out float reflexao) {
	vec3 total = vec3(0.0);
	reflexao = 0.0;
	vec3 base = floor(d * escala);
	for (int x = -1; x <= 1; x++) {
		for (int y = -1; y <= 1; y++) {
			for (int z = -1; z <= 1; z++) {
				vec3 id = base + vec3(float(x), float(y), float(z));
				vec3 h = hash33(id);
				if (h.x > chance) {
					continue;
				}
				vec3 h2 = hash33(id + vec3(57.3));
				vec3 direcao = normalize(id + 0.5 + (h2 - 0.5) * 0.8);
				// Projetada no céu, a estrela pode cair fora da célula de onde saiu, e aí as
				// vizinhas olhadas não a achariam de todos os lados (o halo saía cortado em
				// cunha). Só vale a estrela que cai na própria célula.
				if (any(notEqual(floor(direcao * escala), id))) {
					continue;
				}
				vec3 desvio = d - direcao;
				float angulo = length(desvio);
				if (angulo > ALCANCE_FORTE) {
					continue;
				}
				// Tudo some antes do limite da busca, sem borda.
				float borda = 1.0 - smoothstep(ALCANCE_FORTE * 0.55, ALCANCE_FORTE, angulo);
				float brilho = mix(3.0, 20.0, pow(h.y, 3.0));
				// A maioria é azul-branca; uma em cada sete é uma gigante laranja.
				float temperatura = h2.y < 0.15 ? 0.05 : 0.65 + 0.35 * h.z;
				vec3 cor = cor_estrela(temperatura);
				float sigma = pixel * 1.1;
				float luz = exp(-(angulo * angulo) / (sigma * sigma));
				luz += exp(-angulo / (pixel * 4.0)) * 0.12;
				luz += exp(-angulo / (pixel * 16.0)) * 0.015;
				vec3 e1 = normalize(cross(direcao, vec3(0.0, 1.0, 0.0)));
				vec3 e2 = cross(direcao, e1);
				float a = abs(dot(desvio, e1));
				float b = abs(dot(desvio, e2));
				float comprimento = pixel * mix(3.0, 12.0, h.y * h.y);
				float picos = exp(-b / (pixel * 0.45)) * exp(-a / comprimento)
					+ exp(-a / (pixel * 0.45)) * exp(-b / comprimento);
				luz += picos * 0.25;
				total += cor * brilho * luz * borda;
				if (h2.z < 0.35) {
					reflexao += exp(-angulo / 0.025) * (0.5 + h.y) * borda;
				}
			}
		}
	}
	return total;
}

void sky() {
	vec3 d = EYEDIR;

	// Campos de ruído usados por todas as partes da nebulosa.
	vec3 p = d * 3.0;
	vec3 w = vec3(
		fbm(p + vec3(1.7, 9.2, 3.1)),
		fbm(p + vec3(8.3, 2.8, 5.5)),
		fbm(p + vec3(4.1, 6.3, 0.7))
	);
	float corpo = fbm(p * 1.5 + 3.0 * w);
	float filamentos = pow(ridged(p * 2.5 + 2.0 * w), 6.0);
	float poeira = smoothstep(0.44, 0.66, fbm(p * 3.2 + 1.5 * w + vec3(11.0)));
	// Variação em grande escala: partes da nebulosa fortes, outras quase apagadas.
	float intensidade = smoothstep(0.3, 0.75, fbm(d * 1.3 + 2.0 * w + vec3(2.0)));
	float recorte = fbm(d * 1.6 + vec3(7.0));

	float carmim = regiao(d, centro_carmim, raio_carmim, recorte);
	float caramelo = regiao(d, centro_caramelo, raio_caramelo, recorte);
	float alguma = max(carmim, caramelo);

	vec3 nebulosa = vec3(0.0);
	nebulosa += carmim * (
		cor_emissao * smoothstep(0.38, 0.85, corpo) * (0.08 + 0.4 * intensidade)
		+ cor_emissao_clara * filamentos * (0.15 + 0.9 * intensidade)
		+ cor_reflexao * smoothstep(0.55, 0.85, w.x) * smoothstep(0.4, 0.8, corpo) * 0.35
	);
	float denso = smoothstep(0.55, 0.9, corpo);
	nebulosa += caramelo * (
		cor_poeira * smoothstep(0.3, 0.8, corpo) * (0.15 + 0.7 * intensidade)
		+ vec3(1.0, 0.8, 0.6) * filamentos * intensidade * 0.6
		+ vec3(0.95, 0.85, 1.0) * denso * denso * 0.6
		+ cor_reflexao * filamentos * 0.1
	);
	// Um véu marrom bem fraco no resto do céu, como a poeira da Via Láctea.
	nebulosa += vec3(0.05, 0.03, 0.022) * smoothstep(0.35, 0.8, corpo) * (1.0 - alguma);
	// A poeira escura recorta a luz e esconde o que está atrás.
	float sombra = 1.0 - poeira * 0.92 * alguma;
	nebulosa *= sombra * brilho_nebulosa;

	vec3 cor = cor_fundo + nebulosa;
	if (!AT_CUBEMAP_PASS) {
		float pixel = tamanho_pixel;
		// Mais estrelas onde há nebulosa (aglomerados) e menos no vazio.
		float aglomerado = mix(0.6, 1.4, smoothstep(0.3, 0.7, ruido(d * 2.5 + vec3(3.0)) + alguma * 0.3));
		float chance = densidade_estrelas * aglomerado;
		vec3 e = estrelas_pequenas(d, 300.0, 0.3 * chance, 0.02, 0.4, 4.0, 0.6, pixel, 0.0);
		e += estrelas_pequenas(d, 90.0, 0.1 * chance, 0.3, 2.5, 5.0, 0.2, pixel, 0.06);
		float reflexao;
		e += estrelas_fortes(d, 7.0, 0.32 * densidade_estrelas, pixel, reflexao);
		cor += cor_reflexao * reflexao * 0.25 * brilho_nebulosa * sombra;
		cor += e * brilho_estrelas * (1.0 - poeira * 0.85 * alguma);
	}
	COLOR = cor;
}
