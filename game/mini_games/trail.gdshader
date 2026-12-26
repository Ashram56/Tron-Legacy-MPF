shader_type spatial; render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
void fragment(){ float a = COLOR.a; float top = exp(-(1.0 - UV.y) * 16.0);
	ALBEDO = (vec3(0.14, 0.80, 0.92) * (0.22 + 0.5 * UV.y * UV.y) + vec3(0.8, 1.0, 1.0) * top * 0.9) * a; ALPHA = 1.0; }
