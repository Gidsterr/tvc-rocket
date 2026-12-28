"""Draw a half-section (cut on the XZ plane, y=0) of the exported assembly. Usage: python section_view.py"""
import os, trimesh, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon
from shapely.geometry import Polygon as SPoly
D = os.path.join(os.path.dirname(__file__), "exports", "render")
COL = {"nose": "#f07020", "fin_can": "#f07020", "tube": "#c8b080", "motor": "#333", "pcb": "#1a7a2a", "battery": "#2850d0",
       "pitch_servo": "#3060a0", "yaw_servo": "#3060a0", "sg90": "#3060a0", "inner_ring": "#d03030", "motor_mount": "#666",
       "outer_ring": "#e0c010", "retainer": "#666", "pitch_rod": "#999", "yaw_rod": "#999",
       "spring_stack": "#a0a0a0", "shock_cord": "#e0d040", "chute_30in": "#e04080"}
fig, axes = plt.subplots(2, 1, figsize=(16, 9), gridspec_kw={"height_ratios": [1, 1.4]})
for ax, (zlo, zhi), title in ((axes[0], (-720, 10), "TVC v1.1, section at y = 0 (nose left)"),
                              (axes[1], (-700, -500), "gimbal + servo bay, section at y = 0 (yaw servo at +X)")):
    for f in sorted(os.listdir(D)):
        m = trimesh.load(os.path.join(D, f))
        s = m.section(plane_origin=[0, 0, 0], plane_normal=[0, 1, 0])
        if s is None:
            continue
        region = None                                   # even-odd: inner loops become holes
        for path in s.discrete:
            p = SPoly(list(zip(-path[:, 2], path[:, 0]))).buffer(0)
            region = p if region is None else region.symmetric_difference(p)
        for g in getattr(region, "geoms", [region]):
            if g.is_empty:
                continue
            ax.add_patch(Polygon(list(g.exterior.coords), closed=True, fc=COL.get(f[:-4], "#bbb"), ec="k", lw=0.3))
            for hole in g.interiors:
                ax.add_patch(Polygon(list(hole.coords), closed=True, fc="white", ec="k", lw=0.3))
    ax.set_xlim(-zhi, -zlo); ax.set_ylim(-95, 95); ax.set_aspect("equal"); ax.set_title(title)
    ax.set_xlabel("station, mm from nose tip"); ax.grid(alpha=0.3)
axes[1].axvline(621, ls="--", c="r", lw=0.8); axes[1].text(622, 80, "pivot 621", color="r")
plt.tight_layout(); out = os.path.join(os.path.dirname(__file__), "exports", "tvc_v1.1_section.png")
plt.savefig(out, dpi=110); print(out)
