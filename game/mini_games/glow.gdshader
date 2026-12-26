shader_type spatial; render_mode unshaded, blend_add, depth_draw_never, cull_disabled, shadows_disabled;
// billboard of light; INSTANCE_CUSTOM = colour, strength
varying vec4 k;
void vertex(){ k = INSTANCE_CUSTOM; float s = length(MODEL_MATRIX[0].xyz);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * s, INV_VIEW_MATRIX[1] * s, INV_VIEW_MATRIX[2] * s, MODEL_MATRIX[3]); }
void fragment(){ float r = length(UV - 0.5) * 2.0; float g = max(1.0 - r, 0.0);
	vec2 q = abs(UV - 0.5) * 2.0; float star = max(1.0 - q.x, 0.0) * exp(-q.y * 45.0) + max(1.0 - q.y, 0.0) * exp(-q.x * 45.0);
	ALBEDO = k.rgb * (g * g * g * 0.8 + star * g * 0.6) * k.a + vec3(1.0) * smoothstep(0.80, 0.87, g) * k.a * step(0.45, k.a); ALPHA = 1.0; }
