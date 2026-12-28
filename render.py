from pxr import Usd, UsdGeom, UsdLux, UsdRender, Gf
import sys
from fnmatch import fnmatchcase
import numpy as np
from PIL import Image
import ovrtx, yaml, tempfile
from pathlib import Path

config = Path(sys.argv[1] if len(sys.argv) > 1 else "overview.yaml")
output = (
    config.with_name("RPV_overview.png")
    if config.name == "overview.yaml"
    else config.with_suffix(".png")
)
cfg = yaml.safe_load(config.read_text())
w, h = cfg["resolution"]
scale = int(cfg.get("supersample", 1))
w, h = w * scale, h * scale
c = cfg["camera"]
s = Usd.Stage.Open("RPV.usdc")
rules = cfg.get("alpha") or {}
unused = set(rules)
meshes = {}
for p in s.Traverse():
    if p.IsA(UsdLux.DomeLight):
        p.SetActive(False)
    if p.IsA(UsdGeom.Mesh):
        alpha = 1.0
        for ancestor in p.GetPath().GetPrefixes():
            patterns = [k for k in rules if "*" in k and fnmatchcase(ancestor.name, k)]
            for key in (*patterns, ancestor.name, str(ancestor)):
                if key in rules:
                    unused.discard(key)
                    alpha = float(rules[key])
                    if not 0 <= alpha <= 1:
                        raise ValueError(key)
        meshes[p] = alpha
if unused:
    raise ValueError(f"Unknown Prim: {unused}")
Path("prims.txt").write_text("\n".join(str(p.GetPath()) for p in meshes))
cam = UsdGeom.Camera.Define(s, "/Overview")
a, e = np.radians([c["azimuth"], c["elevation"]])
t = Gf.Vec3d(*c["target"])
eye = t + 100 * Gf.Vec3d(np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e))
cam.AddTransformOp().Set(
    Gf.Matrix4d().SetLookAt(eye, t, Gf.Vec3d(0, 0, 1)).GetInverse()
)
cam.CreateProjectionAttr("orthographic")
cam.CreateHorizontalApertureAttr(c["height"] * 10 * w / h)
cam.CreateVerticalApertureAttr(c["height"] * 10)
UsdLux.DomeLight.Define(s, "/Sky").CreateIntensityAttr(305)
for i, (rot, power) in enumerate(
    [((44, 0, 42), 3), ((80, 0, -55), 1.5), ((-45, 0, 30), 4)]
):
    light = UsdLux.DistantLight.Define(s, f"/Light{i}")
    light.AddRotateXYZOp().Set(rot)
    light.CreateIntensityAttr(power * 365)
    light.CreateColorAttr(Gf.Vec3f(0.92, 0.94, 1))
    light.CreateAngleAttr(12)
product = "/Render/Product"
rp = UsdRender.Product.Define(s, product)
rp.CreateCameraRel().SetTargets(["/Overview"])
rp.CreateResolutionAttr(Gf.Vec2i(w, h))
for key in ["LdrColor", "DistanceToCameraSD"]:
    v = UsdRender.Var.Define(s, product + "/" + key)
    v.CreateSourceNameAttr(key)
    rp.CreateOrderedVarsRel().AddTarget(v.GetPath())


def read(frame, name):
    var = frame.render_vars[product + "/" + name].map(device=ovrtx.Device.CPU)
    arr = np.from_dlpack(var).copy()
    var.unmap()
    return arr


r = ovrtx.Renderer(ovrtx.RendererConfig(active_cuda_gpus="0", sync_mode=True))
layers = []
with tempfile.TemporaryDirectory() as tmp:
    for j, level in enumerate(sorted(set(meshes.values()) - {0})):
        for p, alpha in meshes.items():
            UsdGeom.Imageable(p).CreateVisibilityAttr().Set(
                "inherited" if alpha == level else "invisible"
            )
        path = f"{tmp}/{j}.usdc"
        s.Export(path)
        r.open_usd(path)
        for _ in range(12):
            out = r.step({product}, 1 / 60)
        f = out[product].frames[-1]
        col = read(f, "LdrColor")
        z = read(f, "DistanceToCameraSD").squeeze()
        print(f"Rendered alpha={level}")
        layers.append((z, col[:, :, :3], level))
        del f, out
        r.reset_stage()
r.destroy()

# Sort surfaces at each pixel and composite front to back.
rgb = np.zeros((h, w, 3), np.float32)
remaining = np.ones((h, w), np.float32)
if layers:
    order = np.argsort(np.stack([z for z, _, _ in layers]), axis=0)
    for indices in order:
        for i, (z, col, alpha) in enumerate(layers):
            mask = (indices == i) & np.isfinite(z) & (z > 0) & (z < 1e6)
            weight = remaining * mask * alpha
            rgb += weight[:, :, None] * col
            remaining -= weight
opacity = 1 - remaining
rgb /= np.maximum(opacity[:, :, None], 1e-8)
rgba = np.dstack((rgb, 255 * opacity)).round().clip(0, 255).astype("uint8")
Image.fromarray(rgba).resize(tuple(cfg["resolution"]), Image.Resampling.LANCZOS).save(
    output
)
