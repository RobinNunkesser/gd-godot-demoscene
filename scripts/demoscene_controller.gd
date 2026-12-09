class_name DemosceneController
extends Node3D

## Interaktive Demoscene-Technik-Demo ("Copper Odyssey") mit Playable Hidden Part.
## Demonstriert die Live-Integration extern generierter CLI-Assets:
## - Audio: .mod (openmpt123), MIDI (FluidSynth) & Logic Pro DAW-Bounce + DSP-SFX
## - 2D/UI: SVG (rsvg-convert) & Normal-Maps / C64-Dithering (ImageMagick)
## - 3D: Binary glTF 2.0 (.glb) Meshes

const PATH_MOD_WAV := "res://assets/audio/demo_chiptune.ogg"
const PATH_MID_WAV := "res://assets/audio/demo_modern.ogg"
const PATH_MID_DSP_MP3 := "res://assets/audio/demo_modern_mastered.mp3"
const PATH_LOGIC_MP3 := "res://assets/audio/demo_modern_logic.mp3"
const PATH_SFX_LASER := "res://assets/audio/sfx_laser.wav"
const PATH_SFX_EXPLOSION := "res://assets/audio/sfx_explosion.wav"
const PATH_SFX_POWERUP := "res://assets/audio/sfx_powerup.wav"

const PATH_GLB_BOING := "res://assets/models/boing_icosahedron.glb"
const PATH_GLB_SHIP := "res://assets/models/viper_ship.glb"

const PATH_TEX_ALBEDO := "res://assets/textures/hull_albedo.png"
const PATH_TEX_NORMAL := "res://assets/textures/hull_normal.png"
const PATH_TEX_C64 := "res://assets/textures/hull_c64.png"

const PATH_SPRITE_HUD := "res://assets/sprites/hud_frame.png"
const PATH_SPRITE_CROSSHAIR := "res://assets/sprites/crosshair.png"

const SCROLLER_TEXT := "   *** COPPER ODYSSEY 2026 ***   ASSET PIPELINE: OPENMPT123 (.MOD) + FLUIDSYNTH (.MID) + NUMPY DSP + LOGIC PRO (DAW) + PYTHON DSP (SFX) + RSVG-CONVERT (SVG) + IMAGEMAGICK (C64 DITHER & NORMAL MAPS) + GLTF 2.0 (.GLB)   ---   [SPACE] HIDDEN PART   [M] MOD/MIDI/DSP/LOGIC   [TAB] C64/PBR   "

enum MusicMode {
	CHIPTUNE_MOD = 0,
	FLUIDSYNTH_MIDI = 1,
	MIDI_NUMPY_DSP = 2,
	LOGIC_PRO = 3,
}

var is_hidden_part: bool = false
var music_mode: int = MusicMode.CHIPTUNE_MOD
var is_retro_mode: bool = false

var elapsed_time: float = 0.0
var score: int = 0
var spawn_timer: float = 0.0

var centerpiece: Node3D
var player_ship: Node3D
var spectrum_bars: Array[MeshInstance3D] = []
var stars: Array[MeshInstance3D] = []
var explosion_flashes: Array[Dictionary] = []
var lasers: Array[MeshInstance3D] = []
var asteroids: Array[Node3D] = []

var mat_modern: StandardMaterial3D
var mat_c64: StandardMaterial3D

var music_player: AudioStreamPlayer
var sfx_player: AudioStreamPlayer
var spectrum_analyzer: AudioEffectSpectrumAnalyzerInstance

var stream_chiptune: AudioStream
var stream_modern: AudioStream
var stream_midi_dsp: AudioStream
var stream_logic: AudioStream
var stream_laser: AudioStream
var stream_explosion: AudioStream
var stream_powerup: AudioStream

var shader_bg: ColorRect
var hud_mode_label: Label
var hud_audio_label: Label
var hud_render_label: Label
var hud_score_label: Label
var scroller_label: Label
var crosshair_sprite: TextureRect

func _ready() -> void:
	_setup_audio_and_fft()
	_setup_materials()
	_setup_environment()
	_setup_3d_stage()
	_setup_ui()
	_apply_render_mode()
	_play_current_music()

func _setup_audio_and_fft() -> void:
	# SpectrumAnalyzer auf dem Master-Bus registrieren
	var idx := AudioServer.get_bus_index("Master")
	if AudioServer.get_bus_effect_count(idx) == 0:
		var effect := AudioEffectSpectrumAnalyzer.new()
		effect.buffer_length = 0.1
		AudioServer.add_bus_effect(idx, effect, 0)
	spectrum_analyzer = AudioServer.get_bus_effect_instance(idx, 0) as AudioEffectSpectrumAnalyzerInstance

	stream_chiptune = load(PATH_MOD_WAV)
	stream_modern = load(PATH_MID_WAV)
	stream_midi_dsp = load(PATH_MID_DSP_MP3)
	stream_logic = load(PATH_LOGIC_MP3)
	stream_laser = load(PATH_SFX_LASER)
	stream_explosion = load(PATH_SFX_EXPLOSION)
	stream_powerup = load(PATH_SFX_POWERUP)

	music_player = AudioStreamPlayer.new()
	music_player.volume_db = -6.0
	music_player.finished.connect(_play_current_music)
	add_child(music_player)

	sfx_player = AudioStreamPlayer.new()
	sfx_player.volume_db = -3.0
	add_child(sfx_player)

func _setup_materials() -> void:
	var tex_albedo: Texture2D = load(PATH_TEX_ALBEDO)
	var tex_normal: Texture2D = load(PATH_TEX_NORMAL)
	var tex_c64: Texture2D = load(PATH_TEX_C64)

	mat_modern = StandardMaterial3D.new()
	mat_modern.albedo_texture = tex_albedo
	mat_modern.normal_enabled = true
	mat_modern.normal_texture = tex_normal
	mat_modern.metallic = 0.75
	mat_modern.roughness = 0.25

	mat_c64 = StandardMaterial3D.new()
	mat_c64.albedo_texture = tex_c64
	mat_c64.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	mat_c64.metallic = 0.0
	mat_c64.roughness = 0.9

func _setup_environment() -> void:
	var world_env := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.02, 0.03, 0.07)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.35, 0.4, 0.55)
	env.glow_enabled = true
	env.glow_intensity = 0.8
	world_env.environment = env
	add_child(world_env)

	var light := DirectionalLight3D.new()
	light.rotation_degrees = Vector3(-40, 35, 0)
	light.light_energy = 1.6
	add_child(light)

	var cam := Camera3D.new()
	add_child(cam)
	cam.look_at_from_position(Vector3(0, 1.2, 6.5), Vector3.ZERO, Vector3.UP)

func _setup_3d_stage() -> void:
	# Centerpiece (.glb Icosahedron)
	var boing_scene: PackedScene = load(PATH_GLB_BOING)
	if boing_scene:
		centerpiece = boing_scene.instantiate()
		centerpiece.scale = Vector3(1.5, 1.5, 1.5)
		add_child(centerpiece)

	# Playable Viper Ship (.glb)
	var ship_scene: PackedScene = load(PATH_GLB_SHIP)
	if ship_scene:
		player_ship = ship_scene.instantiate()
		player_ship.position = Vector3(0, -0.6, 2.2)
		player_ship.visible = false
		add_child(player_ship)

	# 16 FFT Spectrum Bars
	var bar_mesh := BoxMesh.new()
	bar_mesh.size = Vector3(0.32, 1.0, 0.32)
	for i in range(16):
		var bar := MeshInstance3D.new()
		bar.mesh = bar_mesh
		bar.position = Vector3((i - 7.5) * 0.45, -2.1, -1.5)
		var bar_mat := StandardMaterial3D.new()
		bar_mat.albedo_color = Color.from_hsv(float(i) / 16.0 * 0.75 + 0.45, 0.85, 1.0)
		bar_mat.emission_enabled = true
		bar_mat.emission = bar_mat.albedo_color * 0.6
		bar.material_override = bar_mat
		add_child(bar)
		spectrum_bars.append(bar)

	# 60 3D-Starfield Sterne
	var star_mesh := BoxMesh.new()
	star_mesh.size = Vector3(0.05, 0.05, 0.25)
	var star_mat := StandardMaterial3D.new()
	star_mat.albedo_color = Color(0.85, 0.95, 1.0)
	star_mat.emission_enabled = true
	star_mat.emission = Color(0.85, 0.95, 1.0)
	for i in range(60):
		var st := MeshInstance3D.new()
		st.mesh = star_mesh
		st.material_override = star_mat
		st.position = Vector3(randf_range(-9.0, 9.0), randf_range(-5.5, 5.5), randf_range(-28.0, 4.0))
		add_child(st)
		stars.append(st)

func _setup_ui() -> void:
	var canvas := CanvasLayer.new()
	add_child(canvas)

	# Copper-Bars Shader Background Overlay
	shader_bg = ColorRect.new()
	shader_bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	shader_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var sh_mat := ShaderMaterial.new()
	sh_mat.shader = load("res://shaders/copper_bars.gdshader")
	shader_bg.material = sh_mat
	canvas.add_child(shader_bg)

	# Top SVG HUD Frame
	var hud_tex: Texture2D = load(PATH_SPRITE_HUD)
	var hud_rect := TextureRect.new()
	hud_rect.texture = hud_tex
	hud_rect.position = Vector2(24, 16)
	hud_rect.size = Vector2(460, 110)
	hud_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	canvas.add_child(hud_rect)

	var vbox := VBoxContainer.new()
	vbox.position = Vector2(42, 26)
	canvas.add_child(vbox)

	hud_mode_label = Label.new()
	hud_mode_label.add_theme_font_size_override("font_size", 18)
	hud_audio_label = Label.new()
	hud_render_label = Label.new()
	hud_score_label = Label.new()
	vbox.add_child(hud_mode_label)
	vbox.add_child(hud_audio_label)
	vbox.add_child(hud_render_label)
	vbox.add_child(hud_score_label)

	# Crosshair SVG (only visible in Hidden Part)
	crosshair_sprite = TextureRect.new()
	crosshair_sprite.texture = load(PATH_SPRITE_CROSSHAIR)
	crosshair_sprite.position = Vector2(608, 328)
	crosshair_sprite.visible = false
	canvas.add_child(crosshair_sprite)

	# Bottom Sinus Scroller
	scroller_label = Label.new()
	scroller_label.text = SCROLLER_TEXT
	scroller_label.position = Vector2(0, 675)
	scroller_label.add_theme_font_size_override("font_size", 22)
	scroller_label.add_theme_color_override("font_color", Color(0.0, 0.95, 1.0))
	canvas.add_child(scroller_label)

	_update_hud_labels()

func _process(delta: float) -> void:
	elapsed_time += delta

	# FFT Spectrum Update
	var bass_energy := 0.0
	if spectrum_analyzer:
		for i in range(16):
			var f_low := 40.0 * pow(2.0, float(i) * 0.5)
			var f_high := 40.0 * pow(2.0, float(i + 1) * 0.5)
			var mag := spectrum_analyzer.get_magnitude_for_frequency_range(f_low, f_high).length()
			var energy := clampf((linear_to_db(mag + 0.0001) + 60.0) / 60.0, 0.05, 1.0)
			if i < 3:
				bass_energy = maxf(bass_energy, energy)
			var target_h := 0.3 + energy * 3.2
			spectrum_bars[i].scale.y = lerpf(spectrum_bars[i].scale.y, target_h, 14.0 * delta)
			spectrum_bars[i].position.y = -2.3 + spectrum_bars[i].scale.y * 0.5

	# Update Copper-Bars Shader
	if shader_bg and shader_bg.material is ShaderMaterial:
		var sm := shader_bg.material as ShaderMaterial
		sm.set_shader_parameter("time_sec", elapsed_time)
		sm.set_shader_parameter("bass_energy", bass_energy)
		sm.set_shader_parameter("retro_crt", is_retro_mode)

	# Sinus Scroller Animation
	if scroller_label:
		var scroll_x := fmod(elapsed_time * 130.0, 2200.0)
		scroller_label.position.x = 1280.0 - scroll_x
		scroller_label.position.y = 665.0 + sin(elapsed_time * 4.5) * 14.0

	# 3D Starfield Animation
	var star_speed := 16.0 if is_hidden_part else (5.0 + bass_energy * 8.0)
	for st in stars:
		st.position.z += star_speed * delta
		if st.position.z > 5.0:
			st.position.z = -28.0
			st.position.x = randf_range(-9.0, 9.0)
			st.position.y = randf_range(-5.5, 5.5)

	# Explosions-Flashes animieren
	for i in range(explosion_flashes.size() - 1, -1, -1):
		var ef: Dictionary = explosion_flashes[i]
		ef["age"] += delta
		var mesh_node: MeshInstance3D = ef["node"]
		if ef["age"] >= 0.28:
			mesh_node.queue_free()
			explosion_flashes.remove_at(i)
		else:
			var sc: float = 1.0 + float(ef["age"]) * 8.0
			mesh_node.scale = Vector3(sc, sc, sc)

	if not is_hidden_part:
		if centerpiece:
			centerpiece.rotation.y += 1.1 * delta
			centerpiece.rotation.x += 0.5 * delta
			var pulse := 1.45 + bass_energy * 0.35
			centerpiece.scale = Vector3(pulse, pulse, pulse)
	else:
		_process_hidden_part(delta)

func _process_hidden_part(delta: float) -> void:
	if player_ship:
		var mx := Input.get_axis("move_left", "move_right")
		var my := Input.get_axis("move_down", "move_up")
		player_ship.position.x = clampf(player_ship.position.x + mx * 4.5 * delta, -3.5, 3.5)
		player_ship.position.y = clampf(player_ship.position.y + my * 3.0 * delta, -1.8, 1.8)
		player_ship.rotation.z = lerpf(player_ship.rotation.z, -mx * 0.45, 10.0 * delta)

	# Move Lasers
	for i in range(lasers.size() - 1, -1, -1):
		var las := lasers[i]
		las.position.z -= 18.0 * delta
		if las.position.z < -22.0:
			las.queue_free()
			lasers.remove_at(i)

	# Spawn & Move Asteroids
	spawn_timer += delta
	if spawn_timer >= 0.85:
		spawn_timer = 0.0
		_spawn_asteroid()

	for i in range(asteroids.size() - 1, -1, -1):
		var ast := asteroids[i]
		ast.position.z += 7.5 * delta
		ast.rotation.x += 1.5 * delta
		ast.rotation.y += 2.0 * delta

		var destroyed := false
		for j in range(lasers.size() - 1, -1, -1):
			if ast.position.distance_to(lasers[j].position) < 0.85:
				lasers[j].queue_free()
				lasers.remove_at(j)
				destroyed = true
				score += 100
				_spawn_explosion_flash(ast.position)
				_play_sfx(stream_explosion)
				_update_hud_labels()
				break

		if destroyed or ast.position.z > 5.0:
			ast.queue_free()
			asteroids.remove_at(i)

func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_hidden_part"):
		toggle_hidden_part()
	elif event.is_action_pressed("toggle_music"):
		toggle_music_mode()
	elif event.is_action_pressed("toggle_retro"):
		toggle_render_mode()
	elif is_hidden_part and event.is_action_pressed("fire"):
		fire_laser()

func toggle_hidden_part() -> void:
	is_hidden_part = not is_hidden_part
	if centerpiece:
		centerpiece.visible = not is_hidden_part
	if player_ship:
		player_ship.visible = is_hidden_part
	if crosshair_sprite:
		crosshair_sprite.visible = is_hidden_part
	_play_sfx(stream_powerup)
	_update_hud_labels()

func toggle_music_mode() -> void:
	music_mode = (music_mode + 1) % 4
	_play_current_music()
	_update_hud_labels()

func toggle_render_mode() -> void:
	is_retro_mode = not is_retro_mode
	_apply_render_mode()
	_update_hud_labels()

func fire_laser() -> void:
	if not player_ship:
		return
	var las := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(0.1, 0.1, 0.7)
	las.mesh = box
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(0.0, 1.0, 0.9)
	mat.emission_enabled = true
	mat.emission = Color(0.0, 1.0, 0.9) * 2.0
	las.material_override = mat
	las.position = player_ship.position + Vector3(0, 0, -0.9)
	add_child(las)
	lasers.append(las)
	_play_sfx(stream_laser)

func _spawn_asteroid() -> void:
	var boing_scene: PackedScene = load(PATH_GLB_BOING)
	if not boing_scene:
		return
	var ast: Node3D = boing_scene.instantiate()
	ast.scale = Vector3(0.55, 0.55, 0.55)
	ast.position = Vector3(randf_range(-3.2, 3.2), randf_range(-1.5, 1.5), -18.0)
	_apply_material_recursive(ast, mat_c64 if is_retro_mode else mat_modern)
	add_child(ast)
	asteroids.append(ast)

func _spawn_explosion_flash(pos: Vector3) -> void:
	var flash := MeshInstance3D.new()
	var sph := SphereMesh.new()
	sph.radius = 0.28
	sph.height = 0.56
	flash.mesh = sph
	var fmat := StandardMaterial3D.new()
	fmat.albedo_color = Color(1.0, 0.75, 0.2)
	fmat.emission_enabled = true
	fmat.emission = Color(1.0, 0.5, 0.1) * 3.0
	flash.material_override = fmat
	flash.position = pos
	add_child(flash)
	explosion_flashes.append({"node": flash, "age": 0.0})

func _apply_render_mode() -> void:
	var target_mat := mat_c64 if is_retro_mode else mat_modern
	if centerpiece:
		_apply_material_recursive(centerpiece, target_mat)
	if player_ship:
		# Im Modern-PBR-Modus bleiben die Blender-Multi-Materials (Cockpit-Glas, Emissive-Thruster) erhalten
		_apply_material_recursive(player_ship, mat_c64 if is_retro_mode else null)
	for ast in asteroids:
		_apply_material_recursive(ast, target_mat)

func _apply_material_recursive(node: Node, mat: Material) -> void:
	if node is MeshInstance3D:
		(node as MeshInstance3D).material_override = mat
	for child in node.get_children():
		_apply_material_recursive(child, mat)

func _play_current_music() -> void:
	if not music_player:
		return
	match music_mode:
		MusicMode.FLUIDSYNTH_MIDI:
			music_player.stream = stream_modern
		MusicMode.MIDI_NUMPY_DSP:
			music_player.stream = stream_midi_dsp
		MusicMode.LOGIC_PRO:
			music_player.stream = stream_logic
		_:
			music_player.stream = stream_chiptune
	if music_player.stream and music_player.is_inside_tree():
		music_player.play()

func _play_sfx(stream: AudioStream) -> void:
	if sfx_player and stream and sfx_player.is_inside_tree():
		sfx_player.stream = stream
		sfx_player.play()

func _update_hud_labels() -> void:
	if hud_mode_label:
		hud_mode_label.text = "[SPACE] HIDDEN PART: %s" % ("PLAYING SHOOTER" if is_hidden_part else "DEMO SHOWCASE")
	if hud_audio_label:
		var audio_label := "AMIGA .MOD (OPENMPT123)"
		match music_mode:
			MusicMode.FLUIDSYNTH_MIDI:
				audio_label = "FLUIDSYNTH MIDI (.SF2)"
			MusicMode.MIDI_NUMPY_DSP:
				audio_label = "FLUIDSYNTH + NUMPY DSP"
			MusicMode.LOGIC_PRO:
				audio_label = "LOGIC PRO DAW (BOUNCE)"
		hud_audio_label.text = "[M] AUDIO: %s" % audio_label
	if hud_render_label:
		hud_render_label.text = "[TAB] VISUALS: %s" % ("C64 16-COL DITHER + CRT" if is_retro_mode else "PBR + SOBEL NORMAL MAP")
	if hud_score_label:
		hud_score_label.text = "SCORE: %05d   [WASD] MOVE  [F/ENTER] FIRE" % score
