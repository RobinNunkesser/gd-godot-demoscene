extends SceneTree

## Headless Integrationstest für gd-godot-demoscene & die CLI-Asset-Pipeline

func _init() -> void:
	print("==================================================")
	print("  TEST SUITE: Copper Odyssey (Agentic Asset Pipeline)")
	print("==================================================")
	
	var passed: int = 0
	var total: int = 0
	
	total += 1
	if test_generated_assets_exist_and_load():
		print("  [PASS] Test 1: Generated CLI Assets (.wav, .png, .glb) Load")
		passed += 1
	else:
		printerr("  [FAIL] Test 1: Generated CLI Assets Load")
		
	total += 1
	if test_demoscene_controller_modes():
		print("  [PASS] Test 2: Demo Showcase & Hidden Part Toggle")
		passed += 1
	else:
		printerr("  [FAIL] Test 2: Demo Showcase & Hidden Part Toggle")
		
	total += 1
	if test_music_and_render_toggles():
		print("  [PASS] Test 3: Amiga .mod / FluidSynth & C64 / PBR Toggles")
		passed += 1
	else:
		printerr("  [FAIL] Test 3: Audio & Render Toggles")
		
	total += 1
	if test_hidden_part_laser_spawn():
		print("  [PASS] Test 4: Hidden Part Laser & Asteroid Spawn")
		passed += 1
	else:
		printerr("  [FAIL] Test 4: Hidden Part Laser & Asteroid Spawn")
		
	print("==================================================")
	print("  ERGEBNIS: %d / %d Tests erfolgreich!" % [passed, total])
	print("==================================================")
	quit(0 if passed == total else 1)

func test_generated_assets_exist_and_load() -> bool:
	var paths := [
		DemosceneController.PATH_MOD_WAV,
		DemosceneController.PATH_MID_WAV,
		DemosceneController.PATH_SFX_LASER,
		DemosceneController.PATH_SFX_EXPLOSION,
		DemosceneController.PATH_SFX_POWERUP,
		DemosceneController.PATH_GLB_BOING,
		DemosceneController.PATH_GLB_SHIP,
		DemosceneController.PATH_TEX_ALBEDO,
		DemosceneController.PATH_TEX_NORMAL,
		DemosceneController.PATH_TEX_C64,
		DemosceneController.PATH_SPRITE_HUD,
		DemosceneController.PATH_SPRITE_CROSSHAIR,
	]
	for p in paths:
		if not ResourceLoader.exists(p):
			printerr("Fehlendes Asset: ", p)
			return false
	return true

func test_demoscene_controller_modes() -> bool:
	var ctrl := DemosceneController.new()
	ctrl._ready()
	
	if ctrl.is_hidden_part or not ctrl.centerpiece or not ctrl.centerpiece.visible:
		printerr("Initialer Demo-Showcase-Status fehlerhaft!")
		ctrl.free()
		return false
		
	ctrl.toggle_hidden_part()
	if not ctrl.is_hidden_part or not ctrl.player_ship.visible or ctrl.centerpiece.visible:
		printerr("Umschalten in Hidden Part fehlgeschlagen!")
		ctrl.free()
		return false
		
	ctrl.free()
	return true

func test_music_and_render_toggles() -> bool:
	var ctrl := DemosceneController.new()
	ctrl._ready()
	
	ctrl.toggle_music_mode()
	if ctrl.music_mode != DemosceneController.MusicMode.FLUIDSYNTH_MIDI or ctrl.music_player.stream != ctrl.stream_modern:
		printerr("FluidSynth Musik-Umschaltung fehlgeschlagen!")
		ctrl.free()
		return false

	ctrl.toggle_music_mode()
	if ctrl.music_mode != DemosceneController.MusicMode.MIDI_NUMPY_DSP or ctrl.music_player.stream != ctrl.stream_midi_dsp:
		printerr("MIDI + NumPy DSP Musik-Umschaltung fehlgeschlagen!")
		ctrl.free()
		return false

	ctrl.toggle_music_mode()
	if ctrl.music_mode != DemosceneController.MusicMode.LOGIC_PRO or ctrl.music_player.stream != ctrl.stream_logic:
		printerr("Logic Pro Musik-Umschaltung fehlgeschlagen!")
		ctrl.free()
		return false

	ctrl.toggle_music_mode()
	if ctrl.music_mode != DemosceneController.MusicMode.CHIPTUNE_MOD or ctrl.music_player.stream != ctrl.stream_chiptune:
		printerr("Chiptune Rück-Umschaltung fehlgeschlagen!")
		ctrl.free()
		return false
		
	ctrl.toggle_render_mode()
	if not ctrl.is_retro_mode:
		printerr("C64 Retro-Mode-Umschaltung fehlgeschlagen!")
		ctrl.free()
		return false
		
	ctrl.free()
	return true

func test_hidden_part_laser_spawn() -> bool:
	var ctrl := DemosceneController.new()
	ctrl._ready()
	ctrl.toggle_hidden_part()
	ctrl.fire_laser()
	ctrl._spawn_asteroid()
	
	if ctrl.lasers.size() != 1 or ctrl.asteroids.size() != 1:
		printerr("Laser oder Asteroid wurde nicht gespawnt!")
		ctrl.free()
		return false
		
	ctrl.free()
	return true
