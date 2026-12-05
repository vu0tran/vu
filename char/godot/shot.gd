extends SceneTree
# loads a glb, prints what it holds, plays the walk, and saves renders from the front and the side
var frames := 0
var info := {}
var model: Node3D
var cam: Camera3D
var ap: AnimationPlayer
var shots := []
var out_prefix := ""
var look_y := 0.95

func scan(n: Node) -> void:
	if n is Skeleton3D:
		info["bones"] = n.get_bone_count()
	if n is MeshInstance3D:
		var mesh: Mesh = n.mesh
		var arr = mesh.surface_get_arrays(0)
		info["verts"] = arr[Mesh.ARRAY_VERTEX].size()
		info["tris"] = arr[Mesh.ARRAY_INDEX].size() / 3
		info["tangents"] = arr[Mesh.ARRAY_TANGENT] != null
		info["skinned"] = arr[Mesh.ARRAY_BONES] != null and n.skin != null
		var mat = mesh.surface_get_material(0)
		if mat is BaseMaterial3D:
			info["albedo_tex"] = mat.albedo_texture != null
			info["normal_tex"] = mat.normal_enabled and mat.normal_texture != null
			info["rough_tex"] = mat.roughness_texture != null
			info["metal_tex"] = mat.metallic_texture != null
	if n is AnimationPlayer:
		ap = n
		info["anims"] = n.get_animation_list()
	for c in n.get_children():
		scan(c)

func _initialize() -> void:
	var args = OS.get_cmdline_user_args()
	out_prefix = args[1]
	var doc = GLTFDocument.new()
	var st = GLTFState.new()
	st.handle_binary_image = GLTFState.HANDLE_BINARY_EMBED_AS_UNCOMPRESSED
	var err = doc.append_from_file(args[0], st)
	if err != OK:
		print("LOAD FAILED ", err)
		quit(1)
		return
	model = doc.generate_scene(st)
	root.add_child(model)
	scan(model)
	var env = WorldEnvironment.new()
	var e = Environment.new()
	var sky = Sky.new()
	var sm = ProceduralSkyMaterial.new()
	sm.ground_bottom_color = Color(0.25, 0.22, 0.2)
	sm.ground_horizon_color = Color(0.55, 0.55, 0.6)
	sky.sky_material = sm
	e.sky = sky
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.32, 0.33, 0.37)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	root.add_child(env)
	var sun = DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-40, -35, 0)
	sun.light_energy = 1.6
	root.add_child(sun)
	var fill = DirectionalLight3D.new()
	fill.rotation_degrees = Vector3(-15, 140, 0)
	fill.light_energy = 0.5
	root.add_child(fill)
	cam = Camera3D.new()
	cam.projection = Camera3D.PROJECTION_ORTHOGONAL
	var height = float(args[2]) if args.size() > 2 else 1.85
	cam.size = height * 1.2
	look_y = height * 0.5
	root.add_child(cam)
	root.size = Vector2i(600, 800)
	# front, three quarters, side at rest; then the walk from the side
	shots = [[0.0, -1.0], [40.0, -1.0], [90.0, -1.0], [180.0, -1.0], [90.0, 0.0], [90.0, 0.25], [90.0, 0.5], [90.0, 0.75]]

func place(yaw: float) -> void:
	var a = deg_to_rad(yaw)
	cam.position = Vector3(sin(a) * 4.0, look_y + 0.05, cos(a) * 4.0)
	cam.look_at(Vector3(0, look_y, 0), Vector3.UP)

func _process(_d: float) -> bool:
	frames += 1
	var k = frames / 6
	if frames == 1:
		print(JSON.stringify(info))
	if k < shots.size():
		var s = shots[k]
		if frames % 6 == 1:
			place(s[0])
			if s[1] >= 0.0 and ap:
				ap.play("walk")
				ap.seek(s[1], true)
				ap.pause()
		if frames % 6 == 5:
			var img = root.get_texture().get_image()
			img.save_png("%s_%d.png" % [out_prefix, k])
		return false
	return true
