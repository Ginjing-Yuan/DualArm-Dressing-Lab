"""Bake and check C's observed dressing motion using Blender and the files in this kit.
Run blender -b --factory-startup --python-exit-code 1 -P tools/scene_build/build.py
Add -- --help for input or preview options.
"""
from pathlib import Path
import argparse
import json
import sys
import math
import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1]
SCENE = PACKAGE / "scenes"
FRONT = "Front | Dressing"
JACKET = "C | Jacket"
N = 262
FPS = 30
S = .033
MARKERS = ((1, "01 接近"), (97, "02 触发提拉"), (112, "03 双手入袖"),
           (167, "04 贯通袖筒"), (243, "05 保持双肩覆盖"))


def cli():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--template", type=Path, default=SCENE / "Stereo_C.blend")
    p.add_argument("--trajectory", type=Path, default=PACKAGE / "project" / "curve6")
    p.add_argument("--output", type=Path, default=SCENE / "C_Dressing.blend")
    p.add_argument("--report", type=Path, default=HERE / "check.json")
    p.add_argument("--verify-only", action="store_true")
    p.add_argument("--previews", type=Path, help="Optional destination for front-view samples")
    a = p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    if a.output.resolve() == a.template.resolve():
        p.error("Use a separate output name")
    return a


def data(source):
    result = json.loads((source / "C_result.json").read_text(encoding="utf-8-sig"))
    assert [result[k] for k in ("frames", "trigger", "entry", "thread", "success")] == [N,97,112,167,True]
    q = np.load(source / "C_q.npy", allow_pickle=False)
    with np.load(source / "C.npz", allow_pickle=False) as z:
        v, track = z["v"], z["track"]
        assert int(z["fps"]) == 90 and len(v) == len(track) == len(q) == N
    return v, track, q


def add_camera(sc):
    lens = bpy.data.cameras.new(FRONT)
    cam = bpy.data.objects.new(FRONT, lens)
    sc.collection.objects.link(cam)
    lens.type = "ORTHO"
    lens.ortho_scale = 3.57/S
    lens.clip_start = .01/S
    lens.clip_end = 14/S
    cam.location = Vector((.82,-5.7,1.65))/S
    cam.rotation_euler = (Vector((0.,-.42,.95))/S - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                space = area.spaces.active
                space.use_local_camera = False
                space.camera = cam
                space.region_3d.view_perspective = "CAMERA"
                space.region_3d.view_camera_zoom = 5
                space.overlay.show_overlays = False
                space.shading.type = "SOLID"
                space.shading.color_type = "TEXTURE"
                space.shading.light = "STUDIO"


def rig_objects(sc):
    axes = ["X", "Z"]+["J"+str(j) for j in range(1,8)]
    rig = [[sc.objects[p+"  |  "+k] for k in axes] for p in "AB"]
    dots = [sc.objects[f"Seam {s} {j:02d}"] for s in "RL" for j in range(32)]
    return rig, dots


def set_channel(ob, path, index, values):
    """Add one linear fcurve, with one value per original physics sample."""
    prop = getattr(ob, path)
    prop[index] = float(values[0])
    ob.keyframe_insert(path, index=index, frame=1)
    curve = ob.animation_data.action.fcurves.find(path, index=index)
    curve.keyframe_points.add(N-1)
    a = np.column_stack((np.arange(1,N+1), values)).astype('f')
    curve.keyframe_points.foreach_set("co",a.ravel())
    for k in curve.keyframe_points:
        k.interpolation = "LINEAR"
    curve.update()


def create(a, v, q):
    bpy.ops.wm.open_mainfile(filepath=str(a.template.resolve()), load_ui=False)
    sc = bpy.context.scene
    assert abs(sc.unit_settings.scale_length-S)<1e-6
    sc.name = "C | Curve tracking"
    rig, dots = rig_objects(sc)
    coat = sc.objects[JACKET]
    for obj in [*dots,*rig[0],*rig[1]]:
        obj.animation_data_clear()
    coat.data.shape_keys.animation_data_clear()
    coat.shape_key_clear()
    coat.data.vertices.foreach_set("co",np.ascontiguousarray(v[0]/S, dtype="f").ravel())
    coat.data.update()
    coat.shape_key_add(name="Basis 001", from_mix=False)
    for n in range(2,N+1):
        key = coat.shape_key_add(name=f"Frame {n:03d}", from_mix=False)
        key.data.foreach_set("co",np.ascontiguousarray(v[n-1]/S,dtype="f").ravel())
        for step,value in [(-1,0),(0,1),(1,0)]:
            key.value = value
            key.keyframe_insert("value",frame=n+step)
    for curve in coat.data.shape_keys.animation_data.action.fcurves:
        for k in curve.keyframe_points:
            k.interpolation = "LINEAR"
        curve.update()
    for ob,idx in zip(dots,sc["seam_vertex_indices"]):
        p = v[:,idx]/S
        for j in range(3):
            set_channel(ob,"location",j,p[:,j])
    for side,seq in enumerate(rig):
        set_channel(seq[0],"location",0,.001*q[:,side,0])
        set_channel(seq[1],"location",2,.001*q[:,side,1])
        for j,ob in enumerate(seq[2:],2):
            set_channel(ob,"rotation_euler",2,np.deg2rad(q[:,side,j]))
    # Retain marker geometry and the two calibrated cameras unmodified.
    add_camera(sc)
    sc.frame_start,sc.frame_end = 1,N
    sc.use_preview_range = False
    sc.render.fps, sc.render.fps_base = FPS,1.
    sc.sync_mode = "NONE"
    sc.render.filepath = "//renders/C_"
    sc["source_hz"] = 90
    sc["trial"] = "C2 / CL"
    sc["playback"] = "1/3 speed. Frame numbers match the 90 Hz simulation."
    sc.timeline_markers.clear()
    for n,name in MARKERS:
        sc.timeline_markers.new(name,frame=n)
    for t in list(bpy.data.texts):
        if t.name.startswith("说明"):
            bpy.data.texts.remove(t)
    bpy.data.texts.new("说明 | C 组穿衣").write(
        "C 组完整穿衣回放。按空格播放，按 Shift + 左箭头回到第 1 帧。\n"
        "262 帧来自 90 Hz 的仿真。以 30 帧/秒回放，速度为原动作的三分之一。\n"
        "第 97 帧触发，第 112 帧双手入袖，第 167 帧贯通，第 243–262 帧双肩保持覆盖。\n"
        "末帧仍夹住前襟，左手没有完全露出袖口。场景采用烘焙轨迹，播放时不重新计算布料。\n"
        "默认相机 Front | Dressing 用于展示。Stereo_L 和 Stereo_R 是原双目相机。\n"
        "双目分辨率 1600 × 960，焦距 1500 px，基线 120 mm，离地 1.70 m，俯角 65°。\n"
        "1 Blender 单位 = 0.033 m。外套和两侧共 64 个袖窿色标逐帧保留。\n")
    sc.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = coat
    coat.select_set(True)
    bpy.ops.file.pack_all()
    for im in bpy.data.images:
        if im.packed_file:
            im.filepath = "//textures/" + Path(im.filepath).name
    bpy.context.preferences.filepaths.save_version=0
    a.output.parent.mkdir(exist_ok=True,parents=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(a.output.resolve()), compress=True, check_existing=False)


def verify(a, v, track, q):
    bpy.ops.wm.open_mainfile(filepath=str(a.output.resolve()),load_ui=False)
    sc=bpy.context.scene
    assert (sc.frame_start,sc.frame_end,sc.frame_current) == (1,N,1)
    assert sc.render.fps == FPS and sc.camera.name == FRONT
    assert sc.render.resolution_x == 1600 and sc.render.resolution_y == 960
    assert all(m.frame==f for m,(f,_) in zip(sorted(sc.timeline_markers,key=lambda m:m.frame),MARKERS))
    for side,x in zip("LR",(-.06,.06)):
        cam=sc.objects["Stereo_"+side]
        np.testing.assert_allclose(np.array(cam.matrix_world.translation)*S,(x,-1.,1.7),atol=1e-6)
        np.testing.assert_allclose(cam.matrix_world.to_quaternion()@Vector((0,0,-1)),
                                   (0.,math.cos(math.radians(65)),-math.sin(math.radians(65))),atol=1.e-6)
        assert abs(cam.data.lens*1600/cam.data.sensor_width-1500)<.001
    images=[im for im in bpy.data.images if im.source=="FILE" and im.users]
    assert images and all(im.packed_file for im in images)
    assert not bpy.data.libraries
    rig,dots=rig_objects(sc)
    tips=[sc.objects[s] for s in sc["tips"]]
    ids=np.array(sc["seam_vertex_indices"])
    coat=sc.objects[JACKET]
    graph=bpy.context.evaluated_depsgraph_get()
    points=np.empty_like(v[0],dtype="f")
    errors=dict(jacket=0.,seam=0.,tcp=0.)
    def check(name,p,truth):
        err=float(np.linalg.norm(p*S-truth,axis=1).max()*1000)
        errors[name]=max(err,errors[name])
        assert err<.01,(name,n,err)
    for i in range(N):
        n=i+1
        sc.frame_set(n)
        obj=coat.evaluated_get(graph)
        obj.data.vertices.foreach_get("co",points.ravel())
        matrix=np.array(obj.matrix_world)
        check("jacket",points@matrix[:3,:3].T+matrix[:3,3],v[i])
        check("seam",np.array([ob.matrix_world.translation for ob in dots]),v[i,ids])
        check("tcp",np.array([ob.matrix_world.translation for ob in tips]),track[i])
        for j,seq in enumerate(rig):
            actual=[seq[0].location.x*1000,seq[1].location.z*1000,*[math.degrees(o.rotation_euler.z) for o in seq[2:]]]
            np.testing.assert_allclose(actual,q[i,j],rtol=1e-6,atol=.001)
    sc.frame_set(1)
    report=dict(blender=bpy.app.version_string,frames_checked=N,source_hz=90,playback_fps=FPS,
                max_deviation_mm=errors,packed_images=len(images),linked_libraries=0,
                cameras=[sc.camera.name,"Stereo_L","Stereo_R"],scene_bytes=a.output.stat().st_size)
    a.report.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print("VERIFIED",report,flush=True)
    return sc


def preview(sc,folder):
    folder.mkdir(exist_ok=True,parents=True)
    sc.eevee.taa_render_samples=48
    sc.eevee.shadow_ray_count=3
    sc.eevee.shadow_step_count=6
    sc.render.resolution_percentage=120
    sc.view_settings.exposure=-.65
    for n in (97,167,262,1):
        sc.frame_set(n)
        sc.render.filepath=str((folder/f"C_{n:03d}.png").resolve())
        bpy.ops.render.render(write_still=True)


if __name__=="__main__":
    args=cli()
    v,track,q=data(args.trajectory)
    if not args.verify_only:
        create(args,v,q)
    sc=verify(args,v,track,q)
    if args.previews:
        preview(sc,args.previews)
