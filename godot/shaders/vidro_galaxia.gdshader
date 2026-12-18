// As peças: vidro por fora e uma galáxia azul e rosa por dentro (docs/VISUAL.md).
//
// A galáxia é um raymarching curto no espaço do objeto: da superfície da frente, o raio
// anda para dentro da peça somando nebulosa e estrelas. Como é 3D, ela tem profundidade
// e muda quando a câmera gira. As brancas e as pretas usam este mesmo shader com
// parâmetros diferentes (scripts/pecas.gd).
//
// Alfa pré-multiplicado: ALPHA é quanto o vidro esconde do fundo; a galáxia (EMISSION)
// e o brilho do vidro somam por cima sem serem apagados pela transparência.
shader_type spatial;
render_mode blend_premul_alpha, depth_draw_always, cull_back;

#include "res://shaders/ruido.gdshaderinc"

uniform vec3 cor_vidro : source_color = vec3(0.85, 0.9, 1.0);
// Quanto o vidro esconde do fundo no centro (as bordas escondem mais, pelo fresnel).
uniform float opacidade : hint_range(0.0, 1.0) = 0.2;
uniform vec3 cor_borda : source_color = vec3(0.7, 0.8, 1.0);
uniform float brilho_borda = 1.0;
uniform vec3 cor_azul : source_color = vec3(0.1, 0.45, 1.0);
uniform vec3 cor_rosa : source_color = vec3(1.0, 0.3, 0.7);
uniform float brilho_galaxia = 2.0;
uniform float densidade_galaxia = 1.0;
uniform float brilho_estrelas = 3.0;
uniform float escala_galaxia = 3.0;
uniform float velocidade = 0.03;
uniform float rugosidade : hint_range(0.0, 1.0) = 0.04;
// Cada peça tem a sua, para as galáxias não saírem iguais (pecas.gd).
instance uniform float semente = 0.0;

// Estrelas de dentro: tamanho das células da grade (em unidades do objeto) e chance de
// cada célula ter uma estrela. As finas são muitas e fracas; as fortes, poucas por peça.
uniform float celula_fina = 0.07;
uniform float chance_fina = 0.2;
uniform float celula_forte = 0.26;
uniform float chance_forte = 0.07;

const int PASSOS = 20;

varying vec3 pos_obj;
varying vec3 cam_obj;
varying vec3 cima_obj;

void vertex() {
	pos_obj = VERTEX;
	mat4 para_objeto = inverse(MODEL_MATRIX);
	cam_obj = (para_objeto * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
	cima_obj = normalize((para_objeto * vec4(INV_VIEW_MATRIX[1].xyz, 0.0)).xyz);
}

vec3 cor_estrela(float t) {
	vec3 c = mix(vec3(1.0, 0.55, 0.3), vec3(1.0, 0.86, 0.66), smoothstep(0.0, 0.3, t));
	c = mix(c, vec3(0.96, 0.96, 1.0), smoothstep(0.3, 0.65, t));
	return mix(c, vec3(0.6, 0.76, 1.0), smoothstep(0.65, 1.0, t));
}

// Soma as estrelas de uma grade que ficam perto do raio. O raio anda de célula em célula
// (DDA) e cada estrela é medida pela distância até o raio, então ela nunca sai cortada:
// o brilho some antes da borda da célula (raio_max). pixel é o tamanho de um pixel, em
// unidades do objeto, a uma unidade da câmera; distancia, a distância da câmera até a
// superfície. transmissao diz quanto da estrela passa pela nebulosa da frente.
vec3 estrelas_no_raio(vec3 origem, vec3 dir, float alcance, float celula, float chance,
		float semente_grade, float pixel, float distancia, float forte, float transmissao[PASSOS],
		float passo, vec3 deslocamento) {
	vec3 o = origem / celula;
	float limite = alcance / celula;
	vec3 cel = floor(o);
	vec3 sentido = step(vec3(0.0), dir) * 2.0 - 1.0;
	vec3 inverso = 1.0 / max(abs(dir), vec3(1e-5));
	vec3 proximo = (sentido * (cel - o) + max(sentido, vec3(0.0))) * inverso;
	vec3 e1 = normalize(cross(dir, cima_obj));
	vec3 e2 = cross(e1, dir);
	vec3 total = vec3(0.0);
	int maximo = forte > 0.5 ? 8 : 24;
	// Nível de detalhe: de longe a peça tem poucos pixels e as mesmas estrelas cobririam
	// tudo. Pelo tamanho da célula em pixels, só uma parte delas fica (as outras somem
	// aos poucos, sem piscar); de perto, todas.
	float celula_px = celula / (pixel * distancia);
	float manter = forte > 0.5
		? clamp((celula_px - 10.0) / 30.0, 0.3, 1.0)
		: clamp((celula_px - 3.0) / 10.0, 0.06, 1.0);
	for (int i = 0; i < 24; i++) {
		if (i >= maximo) {
			break;
		}
		vec3 h = hash33(cel + vec3(semente_grade));
		if (h.x < chance) {
			vec3 h2 = hash33(cel + vec3(semente_grade + 71.3));
			vec3 centro = cel + 0.5 + (h2 - 0.5) * 0.3;
			vec3 v = centro - o;
			float t = dot(v, dir);
			// As estrelas moram dentro do gás, como nas regiões onde elas nascem: o brilho
			// segue a densidade da nebulosa no lugar da estrela.
			float gas = 1.0;
			if (t > 0.0 && t < limite) {
				vec3 q = centro * celula * escala_galaxia + deslocamento;
				float n = fbm3(q + vec3(fbm3(q * 0.7 + vec3(4.0)) * 1.6));
				gas = forte > 0.5 ? 0.4 + 0.6 * smoothstep(0.3, 0.7, n) : smoothstep(0.38, 0.75, n);
			}
			if (gas > 0.01 && t > 0.0 && t < limite) {
				vec3 lado = (v - dir * t) * celula;
				float r = length(lado);
				float t_obj = t * celula;
				float px = pixel * (distancia + t_obj);
				float raio_max = celula * 0.33;
				float fim = 1.0 - smoothstep(raio_max * 0.6, raio_max, r);
				float brilho;
				float luz;
				if (forte > 0.5) {
					brilho = mix(1.5, 5.0, h.y * h.y);
					float sigma = px * 1.1;
					luz = exp(-(r * r) / (sigma * sigma));
					luz += exp(-r / (px * 1.8)) * 0.12;
					float a = abs(dot(lado, e1));
					float b = abs(dot(lado, e2));
					float comprimento = px * mix(2.5, 5.0, h.y);
					luz += (exp(-b / (px * 0.35)) * exp(-a / comprimento)
						+ exp(-a / (px * 0.35)) * exp(-b / comprimento)) * 0.25;
				} else {
					brilho = mix(0.1, 1.8, pow(h.y, 5.0));
					float sigma = px * 0.8;
					luz = exp(-(r * r) / (sigma * sigma));
				}
				int indice = clamp(int(t_obj / passo), 0, PASSOS - 1);
				float detalhe = 1.0 - smoothstep(manter - 0.05, manter, h2.y);
				total += cor_estrela(h.z) * brilho * gas * luz * fim * transmissao[indice] * detalhe;
			}
		}
		// Próxima célula.
		if (proximo.x < proximo.y && proximo.x < proximo.z) {
			if (proximo.x > limite) {
				break;
			}
			cel.x += sentido.x;
			proximo.x += inverso.x;
		} else if (proximo.y < proximo.z) {
			if (proximo.y > limite) {
				break;
			}
			cel.y += sentido.y;
			proximo.y += inverso.y;
		} else {
			if (proximo.z > limite) {
				break;
			}
			cel.z += sentido.z;
			proximo.z += inverso.z;
		}
	}
	return total;
}

void fragment() {
	vec3 dir = normalize(pos_obj - cam_obj);
	// Um raio que entra a uma distância r do eixo atravessa no máximo 2r da peça.
	float alcance = clamp(length(pos_obj.xz) * 2.0, 0.08, 0.8);
	float passo = alcance / float(PASSOS);
	vec3 deslocamento = vec3(semente * 17.0, semente * 5.0 + TIME * velocidade, semente * 11.0);

	vec3 luz = vec3(0.0);
	float transmissao = 1.0;
	float transmissoes[PASSOS];
	for (int i = 0; i < PASSOS; i++) {
		vec3 p = pos_obj + dir * (passo * (float(i) + 0.5));
		vec3 q = p * escala_galaxia + deslocamento;
		// Nebulosa com redemoinho (o ruído deforma a própria entrada).
		float n = fbm3(q + vec3(fbm3(q * 0.7 + vec3(4.0)) * 1.6));
		float densidade = smoothstep(0.42, 0.85, n) * densidade_galaxia;
		// Filamentos: a borda das nuvens brilha mais, como nas fotos de nebulosas.
		float filamento = pow(1.0 - abs(n - 0.5) * 2.0, 6.0) * densidade_galaxia;
		float mistura = ruido(q * 0.6 + vec3(3.0));
		vec3 cor = mix(cor_azul, cor_rosa, smoothstep(0.35, 0.65, mistura));
		// Onde a nuvem é mais densa, o miolo fica quase branco.
		vec3 miolo = mix(cor, vec3(1.0, 0.88, 0.96), smoothstep(0.72, 0.95, n) * 0.7);
		transmissoes[i] = transmissao;
		luz += transmissao * (miolo * densidade + cor * filamento * 0.35) * passo * 6.0;
		transmissao *= exp(-densidade * passo * 5.0);
	}

	// Tamanho de um pixel, em unidades do objeto, a uma unidade da câmera. O abs é porque
	// a Godot inverte o eixo Y da projeção.
	float pixel = 2.0 / (abs(PROJECTION_MATRIX[1][1]) * VIEWPORT_SIZE.y);
	float distancia = length(pos_obj - cam_obj);
	vec3 estrelas = estrelas_no_raio(pos_obj, dir, alcance, celula_fina, chance_fina,
		semente * 131.0, pixel, distancia, 0.0, transmissoes, passo, deslocamento);
	estrelas += estrelas_no_raio(pos_obj, dir, alcance, celula_forte, chance_forte,
		semente * 131.0 + 47.0, pixel, distancia, 1.0, transmissoes, passo, deslocamento);
	luz += estrelas * brilho_estrelas / max(brilho_galaxia, 0.001);

	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float alfa = clamp(opacidade + fresnel * 0.55, 0.0, 1.0);
	// Vidro quase não tem luz difusa: o que aparece é o reflexo (especular) e o que está dentro.
	ALBEDO = cor_vidro * alfa * 0.5;
	ROUGHNESS = rugosidade;
	SPECULAR = 0.7;
	EMISSION = luz * brilho_galaxia + cor_borda * fresnel * brilho_borda;
	ALPHA = alfa;
}
