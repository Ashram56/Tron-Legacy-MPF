shader_type spatial; render_mode unshaded, cull_disabled, blend_mix, depth_draw_never, shadows_disabled;
#include "world.gdshaderinc"
// Floating data: glass that glows. INSTANCE_CUSTOM: the block's size, and its seed. `round_` = spheres.
uniform bool round_ = false; uniform float t; uniform vec3 tint = vec3(0.16, 0.86, 0.96);
varying vec3 p; varying vec3 on_; varying vec3 size; varying float seed; varying vec3 w; varying vec3 n;
void vertex(){ p = VERTEX; on_ = NORMAL; size = INSTANCE_CUSTOM.xyz; seed = INSTANCE_CUSTOM.w; w = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz; n = normalize(mat3(MODEL_MATRIX) * NORMAL); }
void fragment(){
	vec3 v = normalize(w - CAMERA_POSITION_WORLD); float d = length(w - CAMERA_POSITION_WORLD); float px = d * 0.0011;
	vec3 N = normalize(n); float face = abs(dot(v, N));
	float back = FRONT_FACING ? 1.0 : 0.45;
	float beat = 0.85 + 0.15 * sin(t * 2.4 + seed * 40.0);
	vec3 tone = mix(tint, mix(vec3(0.20, 0.55, 1.0), vec3(0.62, 1.0, 1.0), step(0.5, fract(seed * 7.0))), 0.45 * fract(seed * 13.0));
	vec3 c = vec3(0.0); float a = 0.05;
	float ink = 0.0; float edge_l = 0.0;
	if (round_) {
		float rim = pow(1.0 - face, 2.2); edge_l = rim * 1.1; a += rim * 0.35;
		float band = lit(p.y * size.y, size.y * 0.2, 0.016 + px * 0.4, 0.10, px);
		float an = atan(p.z, p.x) / 6.28318;
		ink = band * step(0.40, h21(vec2(floor(an * 16.0 + t * (seed - 0.5) * 4.0), floor(p.y * 5.0 + 0.5) + seed * 40.0))) * 0.8;
	} else {
		vec3 e = (0.5 - abs(p)) * size;
		float lo = min(e.x, min(e.y, e.z)), hi = max(e.x, max(e.y, e.z)); float edge = e.x + e.y + e.z - lo - hi;
		edge_l = (1.0 - smoothstep(0.035, 0.035 + px * 1.5, edge)) * 1.15 + 0.55 * exp(-edge * 4.5);
		vec2 f = abs(on_.x) > 0.5 ? p.zy * size.zy : (abs(on_.y) > 0.5 ? p.xz * size.xz : p.xy * size.xy);
		float ln = floor(f.y / 0.30); float lr = h21(vec2(ln, floor(seed * 90.0)));
		float at = f.x / 0.16 + t * (lr - 0.5) * 9.0 + lr * 50.0;
		ink = step(0.45, vn(vec2(at * 0.33, ln * 7.0 + seed * 30.0))) * step(abs(fract(f.y / 0.30) - 0.5), 0.16) * step(0.2, edge);
		ink *= (0.22 + 0.9 * step(0.80, lr)) * clamp(1.3 - px * 7.0, 0.12, 1.0);
	}
	// lit from within: a heart of light seen through the glass
	float heart = pow(face, 3.0) * (round_ ? 0.30 : 0.13);
	c = tone * (edge_l * 1.25 + ink + heart + 0.03) * beat * back + vec3(0.5, 0.95, 1.0) * heart * 0.5;
	vec3 r = reflect(v, N); c += sky_light(vec3(r.x, abs(r.y), r.z), t) * 0.16 * back;
	a = clamp(a + (edge_l * 0.8 + ink * 0.6 + heart) * back, 0.0, 0.95);
	float hz = exp(-d * 0.0055);
	ALBEDO = mix(HAZE * 1.8 + tint * 0.10, c / max(a, 0.12) * 1.05, hz);
	ALPHA = a * (0.22 * smoothstep(1.0, 4.0, d) + 0.78 * smoothstep(13.0, 21.0, d)) * smoothstep(178.0, 128.0, d);
}
