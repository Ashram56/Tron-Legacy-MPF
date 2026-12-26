shader_type spatial; render_mode unshaded, cull_disabled;
#include "world.gdshaderinc"
// Towers: UV.x = round it, UV.y = height, CUSTOM0 = seed, seams of light, height, width. on = the memory level it holds.
uniform float t; uniform float haze = 0.3; uniform float on = 0.0; uniform float life = 1.0;
varying vec3 w; varying vec3 n; varying flat vec4 own;
void vertex(){ own = CUSTOM0; w = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz; n = normalize(mat3(MODEL_MATRIX) * NORMAL); }
void fragment(){
	float seed = own.x, seams = own.y, tall = own.z, wide = own.w;
	vec3 v = normalize(w - CAMERA_POSITION_WORLD); vec3 N = normalize(n); if (dot(N, v) > 0.0) N = -N;
	float h = UV.y, u = UV.x; vec3 r = reflect(v, N);
	vec3 tint = mix(TEAL, vec3(1.0, 0.66, 0.24), on);
	vec3 c = vec3(0.004, 0.020, 0.028) + sky_light(vec3(r.x, abs(r.y) * 0.7 + 0.05, r.z), t) * 0.7 + vec3(0.012, 0.085, 0.10) * max(N.x * 0.8 + 0.35, 0.0);
	float rim = pow(1.0 - abs(dot(v, N)), 3.0);
	c += tint * rim * (0.35 + on * 0.5);
	float pu = fwidth(u), ph = fwidth(h);
	// light seams that follow the tower's own curve
	float a = fract(u * seams + 0.18 * sin(h * 5.0 + seed * 9.0)); float da = abs(a - 0.5) / seams;
	c += tint * (1.0 - smoothstep(0.0016, 0.0016 + pu * 1.5, da)) * (0.22 + on * 0.55) * smoothstep(1.0, 0.75, h);
	c += tint * exp(-da * 90.0) * (0.10 + 0.30 * on);
	// storeys: hair lines of light, broken, thicker in lit quarters
	vec2 g = vec2(u * wide * 2.2, h * tall / 2.1); vec2 gi = floor(g);
	float quarter = smoothstep(0.45, 0.75, vn(vec2(u * 7.0 + seed * 13.0, h * 9.0)));
	float lamp = step(0.62 - quarter * 0.30, h21(gi + seed * 71.0)) * step(abs(fract(g.y) - 0.5), 0.20) * step(abs(fract(g.x) - 0.5), 0.42);
	c += tint * on * 0.05;
	float fine = clamp(1.0 - ph * tall / 2.1, 0.0, 1.0);
	vec3 warm = mix(tint, vec3(1.0, 0.72, 0.40), step(0.93, h21(gi.yx + seed)));
	c += warm * mix(0.08 * quarter, lamp * (0.30 + 1.1 * quarter), fine) * life;
	// collars of light at the setbacks, one light climbing
	float col = abs(fract(h * 3.0 + seed) - 0.5) / 3.0;
	c += tint * (1.0 - smoothstep(0.0025, 0.0025 + ph * 1.5, col)) * (0.22 + on * 0.4);
	float up = fract(t * 0.16 + seed * 7.0); c += vec3(0.7, 1.0, 1.0) * exp(-abs(h - up) * 60.0) * exp(-da * 160.0) * 0.9;
	c *= life * (1.0 + on * 0.9);
	float fog = clamp(haze + 0.75 * exp(-h * tall / 16.0), 0.0, 0.97);
	ALBEDO = mix(HAZE * 1.35 + TEAL * 0.16 * exp(-abs(v.x) * 3.0), c, 1.0 - fog);
}
