import glob, json, os, subprocess, sys, time, threading
T0 = time.time()
W = "/kaggle/working"
TMP = "/kaggle/tmp"
os.makedirs(TMP, exist_ok=True)
MM = f"{TMP}/mm/bin/micromamba"
ENV = f"{TMP}/py310"
PY = f"{ENV}/bin/python"
PIP = f"{PY} -m pip install -q"

def sh(c, check=True, env=None):
    print(">>", c[:400], f"[t={round(time.time() - T0)}]", flush=True)
    r = subprocess.run(c, shell=True, env=env)
    if check and r.returncode:
        raise SystemExit(f"failed: {c}")
    return r.returncode

def envvars(gpu=None):
    e = dict(os.environ)
    tgt = f"{ENV}/targets/x86_64-linux"
    e.update({
        "CUDA_HOME": ENV, "CUDA_PATH": ENV,
        "PATH": f"{ENV}/bin:" + e["PATH"],
        "CPATH": f"{tgt}/include:{ENV}/include",
        "LIBRARY_PATH": f"{tgt}/lib:{ENV}/lib:{tgt}/lib/stubs",
        "LD_LIBRARY_PATH": f"{ENV}/lib:{tgt}/lib:" + e.get("LD_LIBRARY_PATH", ""),
        "TORCH_CUDA_ARCH_LIST": "7.5", "MAX_JOBS": "4",
        "NUMBA_CACHE_DIR": f"{TMP}/numba", "HF_HOME": f"{TMP}/hf",
        "PYTHONUNBUFFERED": "1", "PYTHONNOUSERSITE": "1",
        "PYTHONPATH": "", "TOKENIZERS_PARALLELISM": "false",
    })
    if gpu is not None:
        e["CUDA_VISIBLE_DEVICES"] = str(gpu)
    return e

def make_env(extra_conda=""):
    sh("nvidia-smi --query-gpu=index,name,memory.total,driver_version --format=csv; df -h /kaggle/tmp | tail -1; nproc; free -g | head -2")
    sh(f"mkdir -p {TMP}/mm && curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj -C {TMP}/mm bin/micromamba")
    sh(f"{MM} create -y -q -p {ENV} -c conda-forge python=3.10 cuda-version=12.4 cuda-nvcc cuda-cudart-dev cuda-libraries-dev cuda-nvrtc-dev cuda-nvtx-dev cuda-profiler-api {extra_conda} > {TMP}/mm.log 2>&1; tail -3 {TMP}/mm.log")
    sh(f"{PIP} torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu124 2>&1 | tail -2", env=envvars())
    sh(f"{PY} -c 'import torch;print(torch.__version__,torch.version.cuda,torch.cuda.is_available())'; {ENV}/bin/nvcc --version | tail -2", env=envvars())
    os.makedirs(f"{TMP}/numba", exist_ok=True)
    print("env ready", round(time.time() - T0), flush=True)

RT = r'''
import json, os, subprocess, threading, time
import torch
GPU = os.environ.get("CUDA_VISIBLE_DEVICES", "0")
class Meter:
    def __enter__(self):
        torch.cuda.synchronize()
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
        self.peak = 0
        self.stop = False
        self.t = time.time()
        threading.Thread(target=self.poll, daemon=True).start()
        return self
    def poll(self):
        while not self.stop:
            try:
                v = int(subprocess.check_output(["nvidia-smi", "-i", GPU, "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).decode().split()[0])
                self.peak = max(self.peak, v)
            except Exception:
                pass
            time.sleep(0.5)
    def __exit__(self, *a):
        torch.cuda.synchronize()
        self.dt = round(time.time() - self.t, 1)
        self.stop = True
        self.alloc = round(torch.cuda.max_memory_allocated() / 2**20)
        self.res = round(torch.cuda.max_memory_reserved() / 2**20)
def log(**k):
    with open("/kaggle/working/runs.jsonl", "a") as f:
        f.write(json.dumps(k) + "\n")
    print("RUN", json.dumps(k), flush=True)
def stats(v, f):
    return {"verts": int(len(v)), "faces": int(len(f))}
def decimate_export(v, f, base, targets):
    import pymeshlab, trimesh
    ms = pymeshlab.MeshSet()
    ms.add_mesh(pymeshlab.Mesh(vertex_matrix=v.astype("float64"), face_matrix=f.astype("int32")))
    ms.meshing_merge_close_vertices()
    out = {}
    for n in sorted(targets, reverse=True):
        if ms.current_mesh().face_number() > n:
            ms.meshing_decimation_quadric_edge_collapse(targetfacenum=n, preservenormal=True, planarquadric=True, qualitythr=0.3, optimalplacement=True, autoclean=True)
        m = ms.current_mesh()
        tm = trimesh.Trimesh(m.vertex_matrix(), m.face_matrix(), process=False)
        p = f"{base}_{n // 1000}k.glb"
        tm.export(p)
        out[n] = p
    return out
'''

PREP = r'''
import glob, os, sys
import numpy as np, torch
from PIL import Image
from scipy import ndimage
from torchvision import transforms
from transformers import AutoModelForImageSegmentation
refs = sys.argv[1:]
os.makedirs("/kaggle/working/cuts", exist_ok=True)
m = AutoModelForImageSegmentation.from_pretrained("ZhengPeng7/BiRefNet", trust_remote_code=True).cuda().eval().float()
tf = transforms.Compose([transforms.Resize((1024, 1024)), transforms.ToTensor(), transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
for p in refs:
    name = os.path.splitext(os.path.basename(p))[0]
    im = Image.open(p).convert("RGB")
    with torch.no_grad():
        pred = m(tf(im)[None].cuda())[-1].sigmoid()[0, 0].cpu().numpy()
    a = np.asarray(Image.fromarray((pred * 255).astype(np.uint8)).resize(im.size, Image.BILINEAR)).astype(np.float32) / 255
    lab, n = ndimage.label(a > 0.5)
    sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= 0.05 * sizes.max()])
    keep = ndimage.binary_dilation(keep, iterations=4)
    a = a * keep
    a[a < 0.03] = 0
    ys, xs = np.where(a > 0.5)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    rgba = np.dstack([np.asarray(im), (a * 255).astype(np.uint8)])[y0:y1, x0:x1]
    h, w = rgba.shape[:2]
    side = int(max(h, w) * 1.1)
    can = np.zeros((side, side, 4), np.uint8)
    oy, ox = (side - h) // 2, (side - w) // 2
    can[oy:oy + h, ox:ox + w] = rgba
    Image.fromarray(can).resize((1024, 1024), Image.LANCZOS).save(f"/kaggle/working/cuts/{name}.png")
    print("cut", name, (w, h), flush=True)
'''

def write(path, text):
    with open(path, "w") as f:
        f.write(text)

write(f"{TMP}/rt.py", RT)
write(f"{TMP}/prep.py", PREP)
REFS = sorted(glob.glob("/kaggle/input/**/*.png", recursive=True) + glob.glob("/kaggle/input/**/*.jpg", recursive=True))
ONLY = [os.path.splitext(os.path.basename(r))[0] for r in REFS]
print("refs", REFS, flush=True)

def prep():
    sh(f"{PIP} timm kornia einops scipy 'transformers==4.46.3' 'huggingface_hub==0.26.5' 2>&1 | tail -1", env=envvars())
    sh(f"cd {TMP} && {PY} prep.py " + " ".join(REFS), env=envvars(0))

def cuts():
    return sorted(glob.glob(f"{W}/cuts/*.png"))

def gpu_usage_note():
    print("TOTAL_WALL", round(time.time() - T0), flush=True)

OCTREE = int(os.environ.get("OCTREE", "384"))
LODS = [int(x) for x in os.environ.get("LODS", "30000,10000").split(",")]

SHAPE = r"""
import os, sys, glob, json
sys.path.insert(0, "/kaggle/tmp")
sys.path.insert(0, "/kaggle/tmp/h21/hy3dshape")
import numpy as np, torch, trimesh
from PIL import Image
from rt import Meter, log, decimate_export
from hy3dshape.pipelines import Hunyuan3DDiTFlowMatchingPipeline
octree, lods, names = int(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], sys.argv[3].split(",")
pipe = Hunyuan3DDiTFlowMatchingPipeline.from_pretrained("tencent/Hunyuan3D-2.1")
os.makedirs("/kaggle/working/assets", exist_ok=True)
for name in names:
    cp = f"/kaggle/working/cuts/{name}.png"
    rec = dict(stage="shape", asset=name, model="hunyuan3d-2.1", octree=octree)
    try:
        with Meter() as m:
            mesh = pipe(image=Image.open(cp).convert("RGBA"), num_inference_steps=50, octree_resolution=octree, num_chunks=20000, mc_algo="mc", generator=torch.manual_seed(42))[0]
        parts = mesh.split(only_watertight=False)
        keep = [p for p in parts if len(p.faces) >= 0.002 * len(mesh.faces)]
        mesh = trimesh.util.concatenate(keep)
        v, f = np.asarray(mesh.vertices, np.float32), np.asarray(mesh.faces)
        rec.update(ok=True, sec=m.dt, alloc_mb=m.alloc, reserved_mb=m.res, smi_mb=m.peak, raw_faces=int(len(f)), parts_kept=len(keep), parts_dropped=len(parts) - len(keep))
        decimate_export(v, f, f"/kaggle/working/assets/{name}_geo", lods)
    except Exception as e:
        import traceback; traceback.print_exc()
        rec.update(ok=False, err=repr(e)[:300])
        torch.cuda.empty_cache()
    log(**rec)
"""

PAINT = r"""
import os, sys, glob, json
sys.path.insert(0, "/kaggle/tmp")
sys.path.insert(0, "/kaggle/tmp/h3d")
import torch, trimesh
from PIL import Image
from rt import Meter, log
from hy3dgen.texgen import Hunyuan3DPaintPipeline
lod, names = int(sys.argv[1]), sys.argv[2].split(",")
paint = Hunyuan3DPaintPipeline.from_pretrained("tencent/Hunyuan3D-2")
paint.enable_model_cpu_offload()
for name in names:
    glb = f"/kaggle/working/assets/{name}_geo_{lod // 1000}k.glb"
    rec = dict(stage="paint", asset=name, model="hunyuan3d-2.0-paint", lod=lod)
    if not os.path.exists(glb):
        continue
    try:
        mesh = trimesh.load(glb, force="mesh")
        with Meter() as m:
            out = paint(mesh, image=Image.open(f"/kaggle/working/cuts/{name}.png"))
        out.export(f"/kaggle/working/assets/{name}_{lod // 1000}k_tex.glb")
        rec.update(ok=True, sec=m.dt, alloc_mb=m.alloc, reserved_mb=m.res, smi_mb=m.peak, faces=int(len(mesh.faces)))
    except Exception as e:
        import traceback; traceback.print_exc()
        rec.update(ok=False, err=repr(e)[:300])
    log(**rec)
"""


make_env()
prep()
sh("git clone -q --depth 1 https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 /kaggle/tmp/h21")
sh("git clone -q --depth 1 https://github.com/Tencent-Hunyuan/Hunyuan3D-2 /kaggle/tmp/h3d")
sh(f"{PIP} 'diffusers==0.31.0' 'transformers==4.46.3' 'huggingface_hub==0.26.5' 'numpy<2' einops opencv-python-headless trimesh omegaconf scikit-image pymeshlab accelerate ninja pybind11 rembg onnxruntime-gpu pytorch-lightning==1.9.5 timm torchdiffeq pyyaml safetensors pygltflib xatlas networkx 2>&1 | tail -1", env=envvars())
sh(f"cd /kaggle/tmp/h3d/hy3dgen/texgen/custom_rasterizer && {PY} -m pip install -q --no-build-isolation . 2>&1 | tail -2", env=envvars())
sh(f"cd /kaggle/tmp/h3d/hy3dgen/texgen/differentiable_renderer && {PY} setup.py build_ext --inplace 2>&1 | tail -1", env=envvars())
sh(f"{PY} -c 'from huggingface_hub import snapshot_download as d;d(\"tencent/Hunyuan3D-2.1\",allow_patterns=[\"hunyuan3d-dit-v2-1/*\"]);d(\"tencent/Hunyuan3D-2\",allow_patterns=[\"hunyuan3d-paint-v2-0/*\",\"hunyuan3d-delight-v2-0/*\"])'", env=envvars())
write(f"{TMP}/shape.py", SHAPE)
write(f"{TMP}/paint.py", PAINT)
print("setup done", round(time.time() - T0), flush=True)
halves = [ONLY[0::2], ONLY[1::2]]
procs = []
for gpu, names in enumerate(halves):
    if names:
        cmd = f"cd {TMP} && {PY} shape.py {OCTREE} {','.join(map(str, LODS))} {','.join(names)} > {W}/shape_gpu{gpu}.log 2>&1; {PY} paint.py {LODS[0]} {','.join(names)} > {W}/paint_gpu{gpu}.log 2>&1"
        procs.append(subprocess.Popen(cmd, shell=True, env=envvars(gpu)))
for p in procs:
    p.wait()
recs = [json.loads(l) for l in open(f"{W}/runs.jsonl")] if os.path.exists(f"{W}/runs.jsonl") else []
print("SUMMARY", json.dumps(recs, indent=1), flush=True)
sh(f"ls -la {W}/assets; du -sh {W}")
gpu_usage_note()
