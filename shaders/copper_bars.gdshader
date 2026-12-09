shader_type canvas_item;

uniform float time_sec = 0.0;
uniform float bass_energy = 0.0;
uniform bool retro_crt = false;

void fragment() {
	vec2 uv = UV;
	
	// Klassische Amiga/C64 Copper-Bars (horizontale Raster-Farbbalken)
	float bar1 = smoothstep(0.06, 0.0, abs(uv.y - (0.28 + sin(time_sec * 2.2) * 0.14)));
	float bar2 = smoothstep(0.06, 0.0, abs(uv.y - (0.50 + cos(time_sec * 1.7 + 1.0) * 0.18)));
	float bar3 = smoothstep(0.06, 0.0, abs(uv.y - (0.72 + sin(time_sec * 2.8 + 2.1) * 0.12)));
	
	vec3 bg = vec3(0.02, 0.03, 0.07);
	vec3 c1 = vec3(0.0, 0.85, 1.0) * bar1 * (0.5 + bass_energy * 0.9);
	vec3 c2 = vec3(1.0, 0.18, 0.55) * bar2 * (0.5 + bass_energy * 0.9);
	vec3 c3 = vec3(0.45, 0.25, 1.0) * bar3 * (0.5 + bass_energy * 0.9);
	
	vec3 col = bg + c1 + c2 + c3;
	
	// Optionale C64/CRT-Scanlines
	if (retro_crt) {
		float scan = 0.82 + 0.18 * sin(uv.y * 480.0 * 3.14159);
		col *= scan;
	}
	
	COLOR = vec4(col, 0.55);
}
