"""Runs INSIDE Fusion (Text Commands, Py): exec(open(r'D:/Claude/TVCRocket/cad/fusion_gimbal.py').read(), globals())
Opens 'TVC gimbal only.step' in a new document, saves a local .f3d and pictures. Log: exports_v2/fusion_gimbal_log.txt"""
import os, traceback
import adsk, adsk.core as ac, adsk.fusion as af
D = r"D:\Claude\TVCRocket\cad\exports_v2"
f = open(os.path.join(D, "fusion_gimbal_log.txt"), "w")
try:
    app = ac.Application.get(); im = app.importManager
    app.documents.add(ac.DocumentTypes.FusionDesignDocumentType)
    des = af.Design.cast(app.activeProduct); root = des.rootComponent
    try: des.designIntent = af.DesignIntentTypes.HybridDesignIntentType
    except Exception as e: f.write(f"intent: {e}\n")
    im.importToTarget(im.createSTEPImportOptions(os.path.join(D, "TVC gimbal only.step")), root)
    adsk.doEvents()
    allo = list(root.allOccurrences)
    for o in allo: f.write(f"{o.fullPathName} | bodies {o.bRepBodies.count} | moveable {not o.isGrounded}\n")
    vp = app.activeViewport
    def shot(name, hide, eye):
        for o in allo:
            if o.component.name.split(" (")[0] in ("Assembled", "Pulled apart"): o.isLightBulbOn = o.component.name.split(" (")[0] != hide
        c = vp.camera; c.isSmoothTransition = False; c.cameraType = ac.CameraTypes.OrthographicCameraType
        c.target = ac.Point3D.create(0, 0, 0); c.eye = ac.Point3D.create(*[60 * e for e in eye]); c.upVector = ac.Vector3D.create(0, 0, 1)
        c.isFitView = True; vp.camera = c; vp.fit(); vp.refresh(); adsk.doEvents(); vp.saveAsImageFile(os.path.join(D, name), 1400, 1100)
    shot("shot_gimbal_assembled.png", "Pulled apart", (1, -.8, .35))
    shot("shot_gimbal_apart.png", "Assembled", (1, -.8, .35))
    shot("shot_gimbal_both.png", None, (.35, -1, .3))
    f.write(f"f3d {des.exportManager.execute(des.exportManager.createFusionArchiveExportOptions(os.path.join(D, 'TVC gimbal only.f3d'), root))}\n")
    proj = next(p for p in app.data.activeHub.dataProjects if p.name == "TVC Mount")
    f.write(f"cloud save {app.activeDocument.saveAs('TVC Gimbal Only', proj.rootFolder, 'Gimbal by itself, SG90 bench-test version', '')}\nDONE\n")
except Exception:
    f.write(traceback.format_exc())
f.close()
