shader_type spatial; render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
// what a low block bars on the floor: a soft pool with a thin ring
varying vec4 k; void vertex(){ k = INSTANCE_CUSTOM; }
void fragment(){ float r = length(UV - 0.5) * 2.0; float w = fwidth(r);
	ALBEDO = vec3(0.12, 0.78, 0.90) * ((1.0 - smoothstep(0.0, 1.0, r)) * 0.38 + (1.0 - smoothstep(0.03, 0.03 + w * 1.5, abs(r - 0.86))) * 0.55) * k.a; ALPHA = 1.0; }
