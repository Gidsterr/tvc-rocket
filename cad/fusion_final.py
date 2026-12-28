"""Runs INSIDE Fusion on the open TVC Rocket v2: rebuilds the body rigid group, reports health, takes the picture, exports, saves."""
import adsk, math, adsk.core as ac, adsk.fusion as af
app = ac.Application.get(); des = af.Design.cast(app.activeProduct); root = des.rootComponent; vp = app.activeViewport
D = r'D:\Claude\TVCRocket\cad\exports_v2'
occ = {o.component.name.split(' (')[0]: o for o in root.occurrences}
for g in [g for g in root.rigidGroups if g.name in ('Rocket body', 'Nose to body')]: g.deleteMe()
c = ac.ObjectCollection.create()
for n in ("gimbal_frame body_tube nose nose_base latch_ring latch_servo fwd_lug fc_sled flight_computer battery pitch_servo yaw_servo bearing_x1 bearing_x2 fin_can").split(): c.add(occ[n])
root.rigidGroups.add(c, False).name = 'Rocket body'
out = open(D + r'\fusion_final.txt', 'w')
print('parts', len(occ), 'groups', [(g.name, g.occurrences.count) for g in root.rigidGroups], file=out)
print('problems', [(i.name, i.healthState, i.errorOrWarningMessage) for i in des.timeline if not i.isGroup and i.healthState != 0], file=out)
J = {j.name: j for j in root.asBuiltJoints}
pj = next(j for n, j in J.items() if 'PITCH' in n); yj = next(j for n, j in J.items() if 'YAW' in n)
pj.jointMotion.rotationValue = yj.jointMotion.rotationValue = math.radians(5); adsk.doEvents()
z = occ['motor'].transform2.getAsCoordinateSystem()[3].z; n = occ['nose'].transform2.getAsCoordinateSystem()[3].z
print('at 5/5: motor tilt', round(math.degrees(math.acos(z)), 2), 'nose tilt', round(math.degrees(math.acos(min(1, n))), 2), file=out)
pj.jointMotion.rotationValue = yj.jointMotion.rotationValue = 0.0; adsk.doEvents()
cam = vp.camera; cam.isSmoothTransition = False; cam.isFitView = True; vp.camera = cam; vp.refresh(); adsk.doEvents()
vp.saveAsImageFile(D + r'\shot_full.png', 1000, 1400)
em = des.exportManager
print('f3d', em.execute(em.createFusionArchiveExportOptions(D + r'\TVC Rocket v2.f3d', root)), file=out)
print('saved', app.activeDocument.save('Smooth nose cone'), file=out); out.close()
