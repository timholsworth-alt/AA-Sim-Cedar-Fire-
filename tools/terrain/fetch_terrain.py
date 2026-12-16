#!/usr/bin/env python3
"""Bake real terrain and aerial imagery for each fire in the trainer.

Sources (both public domain, no key or account needed):
  * Elevation: USGS 3D Elevation Program (3DEP), The National Map
      https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer
  * Imagery:   USDA NAIP aerial photography via The National Map
      https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer

Every request is made in a local transverse-Mercator projection centred on the
fire's point of origin, so the trainer's world (metres, +x east, +z south, fire
at 0,0) lines up with true north and needs no reprojection in the browser.

Outputs per fire in terrain/<id>/:
  height.bin  N*N little-endian uint16, decimetres above `base` (row 0 = north)
  ground.jpg  natural-colour imagery for the whole 12 km world (2048 px)
  zone.jpg    sharper imagery for the 2.6 km fire zone (1024 px)
  veg.png     vegetation map, 512 px: R = tree canopy, G = green cover
  meta.json   sizes, base elevation, sources, NAIP year
"""
import io, json, math, os, sys, time, urllib.parse, urllib.request
import numpy as np
from PIL import Image

DEM = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
NAIP_SERVICES = [
    "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPPlus/ImageServer",
    "https://imagery.nationalmap.gov/arcgis/rest/services/USGSNAIPImagery/ImageServer",
]
UA = {"User-Agent": "atgs-trainer-terrain-bake/1.0"}
LOG = []

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True); LOG.append(s)

def wkt_tm(lat, lon):
    return ('PROJCS["fire_local_tm",GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",'
            'SPHEROID["WGS_1984",6378137.0,298.257223563]],PRIMEM["Greenwich",0.0],'
            'UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
            'PARAMETER["False_Easting",0.0],PARAMETER["False_Northing",0.0],'
            f'PARAMETER["Central_Meridian",{lon}],PARAMETER["Scale_Factor",1.0],'
            f'PARAMETER["Latitude_Of_Origin",{lat}],UNIT["Meter",1.0]]')

def get(url, params, tries=5):
    q = url + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            req = urllib.request.Request(q, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                data = r.read(); ct = r.headers.get("Content-Type", "")
            if ct.startswith("application/json") or ct.startswith("text/"):
                raise RuntimeError("server said: " + data[:400].decode("utf8", "replace"))
            return data
        except Exception as e:
            log(f"  try {i+1} failed: {e}")
            time.sleep(4 * (i + 1))
    raise RuntimeError("giving up on " + url)

def export(url, lat, lon, half, w, h, **extra):
    sr = json.dumps({"wkt": wkt_tm(lat, lon)})
    # bbox y is northing: north is +y, so the image's top row is the north edge.
    p = {"bbox": f"{-half},{-half},{half},{half}", "bboxSR": sr, "imageSR": sr,
         "size": f"{w},{h}", "f": "image"}
    p.update(extra)
    return get(url, p)

def dem_grid(lat, lon, size, n):
    """n*n samples whose pixel centres sit exactly on the grid nodes."""
    cell = size / (n - 1)
    half = size / 2 + cell / 2
    raw = export(DEM, lat, lon, half, n, n, format="tiff", pixelType="F32",
                 interpolation="RSP_BilinearInterpolation", noData="-9999")
    im = Image.open(io.BytesIO(raw))
    a = np.array(im, dtype=np.float32)
    if a.shape != (n, n):
        raise RuntimeError(f"DEM came back {a.shape}, wanted {(n, n)}")
    bad = (a < -500) | (a > 9000) | ~np.isfinite(a)
    if bad.any():
        log(f"  {bad.sum()} DEM cells missing; filling from neighbours")
        a[bad] = np.nan
        for _ in range(50):
            m = np.isnan(a)
            if not m.any(): break
            pad = np.pad(a, 1, mode="edge")
            nb = np.nanmean(np.stack([pad[:-2,1:-1], pad[2:,1:-1], pad[1:-1,:-2], pad[1:-1,2:]]), axis=0)
            a[m] = nb[m]
    return a

def naip(lat, lon, half, px, bands, fmt="jpg"):
    last = None
    for svc in NAIP_SERVICES:
        try:
            raw = export(svc + "/exportImage", lat, lon, half, px, px, format=fmt,
                         bandIds=bands, interpolation="RSP_BilinearInterpolation",
                         compressionQuality="90")
            im = Image.open(io.BytesIO(raw)).convert("RGB")
            if im.size != (px, px):
                im = im.resize((px, px), Image.LANCZOS)
            return im, svc
        except Exception as e:
            last = e; log(f"  {svc} failed: {e}")
    raise last

def naip_year(lat, lon):
    for svc in NAIP_SERVICES:
        try:
            g = json.dumps({"x": lon, "y": lat, "spatialReference": {"wkid": 4326}})
            p = {"geometry": g, "geometryType": "esriGeometryPoint", "returnGeometry": "false",
                 "outFields": "*", "f": "json"}
            req = urllib.request.Request(svc + "/query?" + urllib.parse.urlencode(p), headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                j = json.load(r)
            feats = j.get("features", [])
            info = [f.get("attributes", {}) for f in feats][:6]
            log("  NAIP footprints here:", json.dumps(info)[:900])
            return info
        except Exception as e:
            log("  footprint query failed:", e)
    return []

def hillshade(a, cell):
    gy, gx = np.gradient(a, cell)
    slope = np.arctan(np.hypot(gx, gy)); aspect = np.arctan2(-gx, gy)
    az, alt = math.radians(315), math.radians(45)
    hs = np.sin(alt)*np.cos(slope) + np.cos(alt)*np.sin(slope)*np.cos(az - aspect)
    return np.clip(hs, 0, 1)

def survey(p, out):
    lat, lon, size = p["lat"], p["lon"], p["size"]
    log(f"Survey {p['id']} {lat},{lon} {size} m")
    n = 241
    a = dem_grid(lat, lon, size, n)
    log(f"  elevation {a.min():.0f}-{a.max():.0f} m, centre {a[n//2,n//2]:.0f} m")
    np.save(os.path.join(out, f"{p['id']}_dem.npy"), a)
    hs = (hillshade(a, size/(n-1))*255).astype(np.uint8)
    Image.fromarray(hs).resize((960, 960)).save(os.path.join(out, f"{p['id']}_hillshade.png"))
    if p.get("dem_only"):
        return
    global NAIP_SERVICES
    keep = NAIP_SERVICES
    for k, svc in enumerate(keep):
        NAIP_SERVICES = [svc]
        try:
            im, _ = naip(lat, lon, size/2, 1600, "0,1,2")
            im.save(os.path.join(out, f"{p['id']}_naip{k}.jpg"), quality=85)
            log(f"  imagery from {svc} saved as naip{k}")
        except Exception as e:
            log(f"  imagery from {svc} failed: {e}")
    NAIP_SERVICES = keep

def veg_map(cir, rgb, n=512):
    c = np.asarray(cir, dtype=np.float32); r = np.asarray(rgb, dtype=np.float32)
    nir, red = c[..., 0], c[..., 1]
    ndvi = (nir - red) / (nir + red + 1e-3)
    bright = r.mean(axis=2)
    green = np.clip((ndvi - 0.05) / 0.35, 0, 1)
    tree = green * np.clip((150 - bright) / 70, 0, 1)
    def down(x):
        return np.asarray(Image.fromarray(x.astype(np.float32), mode="F").resize((n, n), Image.BOX))
    out = np.zeros((n, n, 3), np.uint8)
    out[..., 0] = np.clip(down(tree) * 255, 0, 255)
    out[..., 1] = np.clip(down(green) * 255, 0, 255)
    return Image.fromarray(out)

def bake(f, root):
    fid, lat, lon = f["id"], f["lat"], f["lon"]
    size, n, zone = f.get("size", 12000), f.get("n", 401), f.get("zone", 2600)
    out = os.path.join(root, fid); os.makedirs(out, exist_ok=True)
    log(f"Bake {fid} at {lat},{lon}")
    a = dem_grid(lat, lon, size, n)
    base = math.floor(float(a.min()) - 20)
    q = np.clip(np.round((a - base) * 10), 0, 65535).astype("<u2")
    q.tofile(os.path.join(out, "height.bin"))
    log(f"  elevation {a.min():.1f}-{a.max():.1f} m; origin {a[n//2,n//2]:.1f} m ({a[n//2,n//2]*3.28084:.0f} ft)")
    rgb, svc = naip(lat, lon, size/2, 4000, "0,1,2")
    rgb.resize((2048, 2048), Image.LANCZOS).save(os.path.join(out, "ground.jpg"), quality=82, optimize=True, progressive=True)
    cir, _ = naip(lat, lon, size/2, 4000, "3,0,1")
    veg_map(cir, rgb).save(os.path.join(out, "veg.png"), optimize=True)
    zim, _ = naip(lat, lon, zone/2, 2048, "0,1,2")
    zim.resize((1024, 1024), Image.LANCZOS).save(os.path.join(out, "zone.jpg"), quality=84, optimize=True, progressive=True)
    meta = {"id": fid, "lat": lat, "lon": lon, "size": size, "n": n, "zone": zone,
            "base": base, "scale": 0.1, "origin": round(float(a[n//2, n//2]), 1),
            "min": round(float(a.min()), 1), "max": round(float(a.max()), 1),
            "imagery": svc,
            "credit": "Elevation: USGS 3DEP. Imagery: USDA NAIP via The National Map. Public domain."}
    json.dump(meta, open(os.path.join(out, "meta.json"), "w"), indent=1)
    for fn in sorted(os.listdir(out)):
        log(f"  {fn}: {os.path.getsize(os.path.join(out, fn))//1024} KB")

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.abspath(os.path.join(here, "..", ".."))
    cfg = json.load(open(os.path.join(here, "places.json")))
    ok = True
    if cfg.get("survey"):
        sd = os.path.join(here, "_survey"); os.makedirs(sd, exist_ok=True)
        for p in cfg["survey"]:
            try: survey(p, sd)
            except Exception as e: ok = False; log("SURVEY FAILED", p["id"], e)
    for f in cfg.get("fires", []):
        mp = os.path.join(repo, "terrain", f["id"], "meta.json")
        if os.path.exists(mp) and not f.get("rebake"):
            m = json.load(open(mp))
            if all(m.get(k) == f.get(k) for k in ("lat", "lon", "size", "n", "zone")):
                log(f"Skip {f['id']}: already baked for this spot"); continue
        try: bake(f, os.path.join(repo, "terrain"))
        except Exception as e: ok = False; log("BAKE FAILED", f["id"], e)
    open(os.path.join(here, "last-run.log"), "w").write("\n".join(LOG) + "\n")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
