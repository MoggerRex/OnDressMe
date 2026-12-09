"""Foto de un zapato -> malla 3D con textura (GLB crudo) con Stable Fast 3D.

Se ejecuta como proceso aparte con el Python del entorno de SF3D (no el de SAM 3D Body):
el servidor lo lanza bajo demanda desde services/shoe_from_photo.py, así el modelo solo
ocupa memoria mientras se genera un zapato.

    python sf3d_runner.py --image foto.avif --out-glb crudo.glb --out-json datos.json

Pasos: lee la foto (JPG/PNG/WEBP/AVIF...), recorta el zapato con el mismo ISNet que ya
usa la ropa (green_backdrop), lo centra y lo reconstruye con SF3D. La GPU de 6 GB está
ocupada por SAM 3D Body, por eso corre en CPU salvo que se pida --device cuda.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("ONDRESSME_SF3D_HOME", Path.home() / ".cache" / "ondressme-sf3d"))
FOREGROUND_RATIO = 0.85
PHOTO_SIDE = 1024


def _load_green_backdrop():
    spec = importlib.util.spec_from_file_location("green_backdrop", HERE / "green_backdrop.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cut_out_shoe(photo_path: Path):
    """RGBA con solo el zapato (alfa 0 fuera). Devuelve (imagen, fracción de la foto que es zapato)."""
    import numpy as np
    from PIL import Image, ImageOps

    try:  # AVIF: Pillow lo lee con este complemento
        import pillow_avif  # noqa: F401
    except ImportError:
        pass

    from scipy.ndimage import binary_fill_holes

    source = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGBA")
    source.thumbnail((PHOTO_SIDE, PHOTO_SIDE))
    rgba_in = np.array(source)
    own_alpha = rgba_in[..., 3]
    if (own_alpha < 250).mean() > 0.05:  # la foto ya viene con fondo transparente: se respeta
        shoe = binary_fill_holes(own_alpha > 128)
        photo = rgba_in[..., :3]
    else:  # foto con fondo: ISNet, y se queda con la mancha más grande (no se usa el filtro de prendas)
        import cv2

        photo = rgba_in[..., :3]
        mask = (_load_green_backdrop().garment_alpha(photo) > 0.5).astype(np.uint8)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        if count < 2:
            raise RuntimeError("No se encontró un zapato en la foto.")
        shoe = binary_fill_holes(labels == 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA])))
    if shoe.sum() < 0.02 * shoe.size:
        raise RuntimeError("No se encontró un zapato en la foto.")
    rgba = np.dstack([photo, (shoe * 255).astype(np.uint8)])
    return Image.fromarray(rgba, "RGBA"), float(shoe.mean())


def peak_ram_mb() -> int:
    """Pico de memoria RAM del proceso (MB); solo Windows, 0 en otros sistemas."""
    if os.name != "nt":
        return 0
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    counters = Counters()
    counters.cb = ctypes.sizeof(Counters)
    handle = ctypes.windll.kernel32.GetCurrentProcess()
    ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(handle), ctypes.byref(counters), counters.cb)
    return round(counters.PeakWorkingSetSize / 2**20)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", required=True)
    parser.add_argument("--out-glb", required=True)
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-cutout", help="guarda el recorte (PNG) para revisarlo")
    parser.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    parser.add_argument("--texture-resolution", type=int, default=1024)
    args = parser.parse_args()

    os.environ.setdefault("SF3D_USE_CPU", "1" if args.device == "cpu" else "0")
    sys.modules.setdefault("rembg", types.ModuleType("rembg"))  # SF3D lo importa, aquí el recorte es propio
    sys.path.insert(0, str(CACHE / "repo"))

    started = time.time()
    cutout, share = cut_out_shoe(Path(args.image))
    if args.out_cutout:
        cutout.save(args.out_cutout)
    cut_seconds = time.time() - started

    import torch
    from sf3d.system import SF3D
    from sf3d.utils import resize_foreground

    cutout = resize_foreground(cutout, FOREGROUND_RATIO)
    weights = CACHE / "weights"
    model = SF3D.from_pretrained(str(weights), config_name="config.yaml", weight_name="model.safetensors")
    model.to(args.device)
    model.eval()
    loaded = time.time()
    if args.device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    with torch.no_grad():
        mesh, _ = model.run_image(
            [cutout], bake_resolution=args.texture_resolution, remesh="none", vertex_count=-1
        )
    mesh.export(args.out_glb, include_normals=True)
    info = {
        "device": args.device,
        "photo_share": round(share, 3),
        "seconds_cutout": round(cut_seconds, 1),
        "seconds_load": round(loaded - started - cut_seconds, 1),
        "seconds_generate": round(time.time() - loaded, 1),
        "peak_vram_mb": round(torch.cuda.max_memory_allocated() / 2**20) if args.device == "cuda" else 0,
        "peak_ram_mb": peak_ram_mb(),
    }
    Path(args.out_json).write_text(json.dumps(info), encoding="utf-8")
    print(json.dumps(info))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
