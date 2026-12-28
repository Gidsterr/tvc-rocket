"""Runs INSIDE Fusion on the open "TVC Rocket v2" document: names every interference and saves pictures. Leaves the model as it was."""
import math, os, traceback
import adsk, adsk.core as ac, adsk.fusion as af
D = r"D:\Claude\TVCRocket\cad\exports_v2"
f = open(os.path.join(D, "fusion_check.txt"), "w", encoding="utf8")
try:
    app = ac.Application.get(); des = af.Design.cast(app.activeProduct); root = des.rootComponent
    f.write(app.activeDocument.name + "\n")
    occ = {o.component.name.split(" (")[0]: o for o in root.occurrences}
    J = {j.name: j for j in root.asBuiltJoints}
    pj = next(j for n, j in J.items() if "PITCH" in n); yj = next(j for n, j in J.items() if "YAW" in n)
    c = ac.ObjectCollection.create()
    for n, o in occ.items():
        if n != "flight_computer":
            c.add(o)

    def nm(e):
        e = af.BRepBody.cast(e) or e
        x = getattr(e, "assemblyContext", None)
        return x.fullPathName.split("+")[0] if x else (getattr(e, "fullPathName", None) or e.parentComponent.name)
    for p, y in ((0, 0), (7, 7), (7, -7), (-7, 7), (-7, -7)):
        pj.jointMotion.rotationValue, yj.jointMotion.rotationValue = math.radians(p), math.radians(y)
        adsk.doEvents()
        r = des.analyzeInterference(des.createInterferenceInput(c))
        f.write(f"{p:+d},{y:+d}: " + "; ".join(sorted(f"{nm(r.item(i).entityOne)} x {nm(r.item(i).entityTwo)} {r.item(i).interferenceBody.volume*1000:.2f}"
                for i in range(r.count) if r.item(i).interferenceBody.volume * 1000 > .05)) + "\n")
    vp = app.activeViewport

    def shot(name, show, eye, tgt, ext, up=(0, 0, 1)):
        for n, o in occ.items():
            o.isLightBulbOn = show is None or n in show
        cam = vp.camera
        cam.isSmoothTransition = False
        cam.cameraType = ac.CameraTypes.OrthographicCameraType
        cam.target = ac.Point3D.create(*tgt)
        cam.eye = ac.Point3D.create(*(t + e * 60 for t, e in zip(tgt, eye)))
        cam.upVector = ac.Vector3D.create(*up)
        cam.viewExtents = ext
        vp.camera = cam; vp.refresh(); adsk.doEvents()
        vp.saveAsImageFile(os.path.join(D, name), 1400, 1000)
    gimbal = [n for n in occ if n not in ("nose", "nose_base", "body_tube", "fin_can", "fwd_lug", "latch_ring", "latch_servo", "fc_sled", "flight_computer", "battery")]
    pj.jointMotion.rotationValue, yj.jointMotion.rotationValue = math.radians(5), math.radians(-5); adsk.doEvents()
    shot("shot_gimbal_tilted.png", gimbal, (1, .75, .25), (0, 0, -60), 13)
    pj.jointMotion.rotationValue = yj.jointMotion.rotationValue = 0.0; adsk.doEvents()
    shot("shot_sled.png", ["fc_sled", "flight_computer", "battery"], (.7, 1, .3), (0, 0, -44.5), 9)
    shot("shot_battery_side.png", ["fc_sled", "flight_computer", "battery"], (.5, -1, .3), (0, 0, -44.5), 9)
    shot("shot_latch.png", ["latch_ring", "latch_servo", "nose_base"], (.6, -.6, -.7), (0, 0, -26), 5)
    shot("shot_module.png", gimbal + ["fc_sled", "flight_computer", "battery"], (.8, 1, .2), (0, 0, -54), 21)
    shot("shot_full.png", None, (1, .8, .15), (0, 0, -35), 42)
    f.write("DONE\n")
except Exception:
    f.write(traceback.format_exc())
f.close()
