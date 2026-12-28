"""Runs INSIDE Fusion: imports exports_v2/*.step as named components, adds the gimbal + linkage joints, checks
interference at the gimbal limits, saves to the cloud project "TVC Mount" and exports a local .f3d.
Text Commands (Py):  exec(open(r'D:/Claude/TVCRocket/cad/fusion_build.py').read())   Log: exports_v2/fusion_log.txt"""
import math, os, traceback
import adsk.core as ac, adsk.fusion as af

D = r"D:\Claude\TVCRocket\cad\exports_v2"
NAME = "TVC Rocket v2"
FRAME = ["gimbal_frame", "body_tube", "nose", "nose_base", "latch_ring", "latch_servo", "fwd_lug", "fc_sled", "flight_computer",
         "battery", "pitch_servo", "yaw_servo", "bearing_x1", "bearing_x2", "fin_can"]
INNER = ["inner_ring", "bearing_y1", "bearing_y2", "spacer_x1", "spacer_x2", "screw_x1", "screw_x2"]
MOUNT = ["motor_mount", "retainer", "motor", "spacer_y1", "spacer_y2", "screw_y1", "screw_y2"]
LINK = ["pitch_horn", "yaw_horn", "pitch_rod", "yaw_rod"]


def main(log):
    app = ac.Application.get()
    doc = app.documents.add(ac.DocumentTypes.FusionDesignDocumentType)
    des = af.Design.cast(app.activeProduct)
    try:
        des.designIntent = af.DesignIntentTypes.HybridDesignIntentType
    except Exception as e:
        log(f"design intent left as is: {e}")
    des.designType = af.DesignTypes.ParametricDesignType
    root, im = des.rootComponent, app.importManager
    occ = {}
    for n in FRAME + INNER + MOUNT + LINK:
        before = root.occurrences.count
        im.importToTarget(im.createSTEPImportOptions(os.path.join(D, n + ".step")), root)
        assert root.occurrences.count == before + 1, f"{n}: import gave {root.occurrences.count - before} occurrences"
        o = root.occurrences.item(before)
        o.component.name = n
        occ[n] = o
    log(f"imported {len(occ)} components")

    def group(names):
        c = ac.ObjectCollection.create()
        for n in names:
            c.add(occ[n])
        return root.rigidGroups.add(c, False)
    for nm, names in (("Rocket body", FRAME), ("Inner ring", INNER), ("Motor mount", MOUNT)):
        group(names).name = nm
    occ["gimbal_frame"].isGrounded = True

    def faces(n, kind, test):
        fs = [f for b in occ[n].bRepBodies for f in b.faces if f.geometry.surfaceType == kind and test(f.geometry)]
        if not fs:
            fs = [f for o in occ[n].childOccurrences for b in o.bRepBodies for f in b.faces
                  if f.geometry.surfaceType == kind and test(f.geometry)]
        assert fs, f"no matching face on {n}"
        return fs[0]
    CYL, SPH = ac.SurfaceTypes.CylinderSurfaceType, ac.SurfaceTypes.SphereSurfaceType
    MID, CEN = af.JointKeyPointTypes.MiddleKeyPoint, af.JointKeyPointTypes.CenterKeyPoint

    def revolute(name, a, b, face, lim):
        ji = root.asBuiltJoints.createInput(occ[a], occ[b], af.JointGeometry.createByNonPlanarFace(face, MID))
        ji.setAsRevoluteJointMotion(af.JointDirections.ZAxisJointDirection)
        j = root.asBuiltJoints.add(ji)
        j.name = name
        if lim:
            L = j.jointMotion.rotationLimits
            L.isMinimumValueEnabled = L.isMaximumValueEnabled = True
            L.minimumValue, L.maximumValue = -math.radians(lim), math.radians(lim)
        return j

    def ball(name, a, b, face):
        ji = root.asBuiltJoints.createInput(occ[a], occ[b], af.JointGeometry.createByNonPlanarFace(face, CEN))
        ji.setAsBallJointMotion(af.JointDirections.ZAxisJointDirection, af.JointDirections.XAxisJointDirection)
        root.asBuiltJoints.add(ji).name = name

    along = lambda ax: lambda g: abs(getattr(g.axis, ax)) > 0.99
    near = lambda r, ax: lambda g: abs(g.radius - r) < 0.002 and abs(getattr(g.axis, ax)) > 0.99     # cm
    pitch = revolute("Gimbal PITCH (+-7 deg)", "inner_ring", "gimbal_frame", faces("inner_ring", CYL, near(0.125, "x")), 7)
    yaw = revolute("Gimbal YAW (+-7 deg)", "motor_mount", "inner_ring", faces("motor_mount", CYL, near(0.125, "y")), 7)
    log("gimbal joints ok")
    linked = False
    try:
        revolute("Pitch servo horn", "pitch_horn", "pitch_servo", faces("pitch_horn", CYL, along("x")), 0)
        revolute("Yaw servo horn", "yaw_horn", "yaw_servo", faces("yaw_horn", CYL, along("y")), 0)
        for ax, arm, st_arm in (("pitch", "inner_ring", 60.7), ("yaw", "motor_mount", 60.7)):
            end = faces(f"{ax}_rod", SPH, lambda g: abs(g.origin.z + st_arm) < 0.1)
            top = faces(f"{ax}_rod", SPH, lambda g: abs(g.origin.z + st_arm) > 1)
            ball(f"{ax} rod to horn", f"{ax}_rod", f"{ax}_horn", top)
            ball(f"{ax} rod to arm", f"{ax}_rod", arm, end)
        linked = True
        log("pushrod linkage joints ok")
    except Exception:
        log("LINKAGE JOINTS FAILED\n" + traceback.format_exc())

    bad_h = [f.name for f in des.timeline if f.healthState != af.FeatureHealthStates.HealthyFeatureHealthState]
    log(f"timeline items {des.timeline.count}, unhealthy: {bad_h or 'none'}")

    # Fusion's own interference check. Rod/horn/arm/servo touch on purpose.
    mates = [{"pitch_rod", "pitch_horn"}, {"yaw_rod", "yaw_horn"}, {"pitch_rod", "inner_ring"}, {"yaw_rod", "motor_mount"},
             {"pitch_horn", "pitch_servo"}, {"yaw_horn", "yaw_servo"}]
    use = ["gimbal_frame", "body_tube", "fin_can", "pitch_servo", "yaw_servo", "inner_ring", "motor_mount", "retainer", "motor",
           "screw_x1", "screw_x2", "screw_y1", "screw_y2"] + LINK
    top = lambda e: (e.assemblyContext.component.name if getattr(e, "assemblyContext", None) else getattr(getattr(e, "component", None), "name", "?"))
    for p, y in ((0, 0), (7, 7), (7, -7), (-7, 7), (-7, -7)):
        pitch.jointMotion.rotationValue, yaw.jointMotion.rotationValue = math.radians(p), math.radians(y)
        adsk.doEvents()
        c = ac.ObjectCollection.create()
        for n in use:
            c.add(occ[n])
        res = des.analyzeInterference(des.createInterferenceInput(c))
        hits = []
        for i in range(res.count):
            r = res.item(i)
            a, b, v = top(r.entityOne), top(r.entityTwo), r.interferenceBody.volume * 1000
            if v > 0.05 and {a, b} not in mates:
                hits.append((a, b, round(v, 2)))
        m = occ["motor"].transform2.getAsCoordinateSystem()[3]
        tilt = math.degrees(math.acos(max(-1, min(1, m.z))))
        horns = [round(math.degrees(math.acos(max(-1, min(1, occ[h].transform2.getAsCoordinateSystem()[3].z)))), 1) for h in LINK[:2]]
        log(f"pitch {p:+d} yaw {y:+d}: motor tilt {tilt:.2f} deg, horn turn {horns}, interference {hits or 'none'}")
    pitch.jointMotion.rotationValue = yaw.jointMotion.rotationValue = 0.0
    adsk.doEvents()

    occ["body_tube"].component.opacity = 0.35
    for n in ("nose", "fin_can"):
        occ[n].component.opacity = 0.8
    cam = app.activeViewport.camera
    cam.isFitView = True
    app.activeViewport.camera = cam
    em = des.exportManager
    log(f"f3d export: {em.execute(em.createFusionArchiveExportOptions(os.path.join(D, NAME + '.f3d'), root))}")
    proj = next((p for p in app.data.activeHub.dataProjects if p.name == "TVC Mount"), None) or app.data.activeProject
    log(f"cloud save to '{proj.name}': {doc.saveAs(NAME, proj.rootFolder, 'E16-0 TVC rocket, generated by fusion_build.py', '')}")
    log("DONE")


import adsk
_f = open(os.path.join(D, "fusion_log.txt"), "w", encoding="utf8")
def _log(s):
    _f.write(s + "\n"); _f.flush()
try:
    main(_log)
except Exception:
    _log("FAILED\n" + traceback.format_exc())
finally:
    _f.close()
