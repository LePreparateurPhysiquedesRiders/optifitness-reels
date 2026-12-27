#!/usr/bin/env python3
"""Crée un morceau instrumental avec ACE-Step 1.5 : acestep.py "style en anglais" sortie.wav [--bpm 150] [--ton "F minor"] [--dur 80] [--seed 1]"""
import argparse, os, sys, tempfile
p = argparse.ArgumentParser(); p.add_argument("style"); p.add_argument("output"); p.add_argument("--bpm", type=int); p.add_argument("--ton", default=""); p.add_argument("--dur", type=float, default=80); p.add_argument("--seed", type=int, default=1); a = p.parse_args()
out = os.path.abspath(a.output); A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ace"); sys.path.insert(0, A); os.chdir(A); os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
from loguru import logger
logger.remove(); logger.add(sys.stderr, level="ERROR")
import numpy as np, soundfile as sf, torch
from acestep.handler import AceStepHandler
from acestep.llm_inference import LLMHandler
from acestep.inference import GenerationParams, GenerationConfig, generate_music
AceStepHandler._ensure_models_present = lambda self, **k: None   # modèle de langage non utilisé


def decode(self, latents, *_, **__):   # décodage par blocs, adapté au processeur
    v = self.vae; dt = next(v.parameters()).dtype; hop, C, O, N, out = 1920, 512, 16, latents.shape[-1], []
    with torch.inference_mode():
        for s in range(0, N, C):
            b, e = max(0, s - O), min(N, s + C + O); y = v.decode(latents[..., b:e].to(dt)).sample.float()
            out.append(y[..., (s - b) * hop:(s - b) * hop + (min(N, s + C) - s) * hop])
    return torch.cat(out, -1)


cuda = torch.cuda.is_available()
if not cuda: AceStepHandler.tiled_decode = decode
h = AceStepHandler(); msg, ok = h.initialize_service(project_root=A, config_path="acestep-v15-turbo", device="cuda" if cuda else "cpu", offload_to_cpu=cuda)
if not ok: sys.exit(msg)
r = generate_music(h, LLMHandler(), GenerationParams(caption=a.style + ", no vocals", lyrics="[Instrumental]", instrumental=True, bpm=a.bpm, keyscale=a.ton, timesignature="4", duration=a.dur, inference_steps=8, shift=3.0, seed=a.seed, thinking=False, use_cot_metas=False, use_cot_caption=False, use_cot_language=False), GenerationConfig(batch_size=1, use_random_seed=False, seeds=[a.seed], audio_format="wav"), save_dir=tempfile.mkdtemp())
if not r.success: sys.exit(r.error)
x, sr = sf.read(r.audios[0]["path"]); n = sr // 10; e = np.array([np.sqrt((x[i:i + n] ** 2).mean()) for i in range(0, len(x), n)]); k = np.where(e > np.median(e[e > 1e-4]) * .03)[0]
x = x[k[0] * n:(k[-1] + 1) * n].copy(); n = int(1.5 * sr); x[-n:] *= np.linspace(1, 0, n)[:, None]; sf.write(out, x * .84 / np.abs(x).max(), sr); print(f"{out} ({len(x) / sr:.0f} s)")
