// O fundo espacial: nebulosa roxa, azul e rosa, estrelas e alguns planetas ao longe.
// Tudo procedural (docs/VISUAL.md). O céu também ilumina a cena: no passe do cubemap
// (luz ambiente e reflexos) entra só a nebulosa, sem estrelas nem planetas.
shader_type sky;

#include "res://shaders/ruido.gdshaderinc"

uniform vec3 cor_fundo : source_color = vec3(0.006, 0.003, 0.02);
uniform vec3 cor_roxa : source_color = vec3(0.42, 0.12, 0.62);
uniform vec3 cor_azul : source_color = vec3(0.08, 0.42, 0.85);
uniform vec3 cor_rosa : source_color = vec3(0.95, 0.28, 0.62);
uniform float brilho_nebulosa = 1.9;
// Normal do plano da faixa da galáxia; a nebulosa se concentra perto desse plano.
uniform vec3 eixo_galaxia = vec3(0.35, 0.8, -0.45);
uniform float largura_faixa = 0.65;
uniform float densidade_estrelas : hint_range(0.0, 1.0) = 0.12;
uniform float brilho_estrelas = 6.0;
// De onde vem a luz que ilumina os planetas.
uniform vec3 direcao_luz = vec3(-0.5, 0.6, 0.6);

vec3 nebulosa(vec3 d) {
	vec3 p = d * 2.2;
	vec3 q = vec3(
		fbm(p + vec3(1.7, 9.2, 3.1)),
		fbm(p + vec3(8.3, 2.8, 5.5)),
		fbm(p + vec3(4.1, 6.3, 0.7))
	);
	float n = fbm(p + 2.5 * q);
	float faixa = exp(-pow(dot(d, normalize(eixo_galaxia)) / largura_faixa, 2.0));
	float densidade = smoothstep(0.42, 0.9, n) * (0.06 + 0.94 * faixa);
	// Poeira escura recortando a nebulosa.
	float poeira = smoothstep(0.5, 0.75, fbm(p * 2.3 + vec3(11.0)));
	densidade *= 1.0 - 0.7 * poeira;
	vec3 cor = mix(cor_azul, cor_rosa, smoothstep(0.35, 0.65, q.x));
	cor = mix(cor, cor_roxa, smoothstep(0.4, 0.7, q.y) * 0.7);
	float nucleo = densidade * densidade;
	return cor * densidade * brilho_nebulosa + vec3(1.0, 0.85, 0.95) * nucleo * 0.9;
}

// Uma camada de estrelas: cada célula de uma grade 3D tem no máximo uma estrela.
vec3 estrelas(vec3 d, float escala, float densidade, float tamanho) {
	vec3 c = d * escala;
	vec3 id = floor(c);
	vec3 h = hash33(id);
	if (h.x > densidade) {
		return vec3(0.0);
	}
	vec3 centro = id + 0.5 + (hash33(id + vec3(17.0)) - 0.5) * 0.7;
	float distancia = length(c - centro);
	float brilho = smoothstep(tamanho, 0.0, distancia) * (0.25 + 0.75 * h.y * h.y);
	vec3 tom = mix(vec3(0.7, 0.8, 1.0), vec3(1.0, 0.82, 0.85), h.z);
	return tom * brilho;
}

// Um planeta visto de longe: disco com sombreado de esfera, faixas e um halo de atmosfera.
vec4 planeta(vec3 d, vec3 direcao, float raio, vec3 cor, vec3 cor_halo) {
	vec3 centro = normalize(direcao);
	float cos_angulo = dot(d, centro);
	float halo = smoothstep(cos(raio * 1.25), cos(raio), cos_angulo) * 0.35;
	if (cos_angulo < cos(raio * 1.25)) {
		return vec4(0.0);
	}
	vec3 deslocamento = (d - centro * cos_angulo) / sin(raio);
	float l = min(length(deslocamento), 1.0);
	vec3 normal = normalize(deslocamento - centro * sqrt(max(0.0, 1.0 - l * l)));
	float luz = smoothstep(-0.15, 0.85, dot(normal, normalize(direcao_luz)));
	float faixas = 0.75 + 0.5 * fbm(vec3(deslocamento.y * 6.0, deslocamento.x * 1.5, raio * 40.0));
	vec3 superficie = cor * faixas * (0.04 + luz) + cor_halo * pow(l, 5.0) * 0.6 * luz;
	float dentro = smoothstep(cos(raio), cos(raio * 0.97), cos_angulo);
	vec3 resultado = mix(cor_halo * halo * luz, superficie, dentro);
	return vec4(resultado, max(dentro, halo * luz));
}

void sky() {
	vec3 d = EYEDIR;
	vec3 cor = cor_fundo + nebulosa(d);
	if (!AT_CUBEMAP_PASS) {
		vec3 e = estrelas(d, 260.0, densidade_estrelas, 0.3);
		e += estrelas(d, 90.0, densidade_estrelas * 0.3, 0.18) * 2.5;
		cor += e * brilho_estrelas;
		vec4 p1 = planeta(d, vec3(-0.75, 0.35, -0.55), 0.09, vec3(0.55, 0.35, 0.8), vec3(0.6, 0.4, 1.0));
		cor = mix(cor, p1.rgb, p1.a);
		vec4 p2 = planeta(d, vec3(0.8, 0.22, -0.4), 0.035, vec3(0.3, 0.55, 0.85), vec3(0.4, 0.7, 1.0));
		cor = mix(cor, p2.rgb, p2.a);
		vec4 p3 = planeta(d, vec3(0.2, 0.5, 0.85), 0.05, vec3(0.85, 0.45, 0.55), vec3(1.0, 0.5, 0.7));
		cor = mix(cor, p3.rgb, p3.a);
	}
	COLOR = cor;
}
