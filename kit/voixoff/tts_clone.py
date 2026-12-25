#!/usr/bin/env python3
"""Voix off d'Etienne, étape 1 : OmniVoice en mode clonage à partir d'un VRAI extrait de sa voix.

Usage : python3 tts_clone.py script_tts.txt ref.wav ref.txt sortie.wav [vitesse]
- ref.wav : 10 à 30 s de sa vraie voix off, propre (dépôt privé optifitness-voix, dossier ref/).
- ref.txt : transcription exacte de ref.wav.
Le modèle recopie parfois la fin de la référence au début du résultat : on coupe tout ce qui
précède le premier mot du script (repéré avec faster-whisper).
Étape 2 ensuite : bash voix.sh convert (modèle etienne_voix), puis opti.py voice.
"""
import sys, time, re, unicodedata
import torch, soundfile as sf, librosa, numpy as np
from omnivoice import OmniVoice, OmniVoiceGenerationConfig


def n(w):
    w = unicodedata.normalize("NFD", w.lower())
    return re.sub(r"[^a-z]", "", "".join(c for c in w if unicodedata.category(c) != "Mn"))


def main():
    txt_f, ref, ref_txt_f, out = sys.argv[1:5]
    speed = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
    torch.set_num_threads(2)
    txt = open(txt_f, encoding="utf-8").read().strip()
    ref_txt = open(ref_txt_f, encoding="utf-8").read().strip()
    # 0,5 s de silence après la référence : limite la recopie de sa fin
    a, sr = librosa.load(ref, sr=24000, mono=True)
    a = np.concatenate([a, np.zeros(int(0.5 * sr), np.float32)])
    sf.write("/tmp/ref_pad.wav", a, sr)
    m = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cpu", dtype=torch.float32, load_asr=False)
    p = m.create_voice_clone_prompt(ref_audio="/tmp/ref_pad.wav", ref_text=ref_txt)
    cfg = OmniVoiceGenerationConfig(num_step=32, guidance_scale=2.0, denoise=True,
                                    preprocess_prompt=True, postprocess_output=True)
    t = time.time()
    y = m.generate(text=txt, language="French", generation_config=cfg, voice_clone_prompt=p, speed=speed)[0]
    print("generation", round(time.time() - t), "s", flush=True)
    sr = m.sampling_rate
    # coupe ce qui précède le premier mot du script
    from faster_whisper import WhisperModel
    wm = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=2)
    segs, _ = wm.transcribe(librosa.resample(y, orig_sr=sr, target_sr=16000), language="fr", word_timestamps=True)
    words = [w for s in segs for w in s.words]
    first = n(txt.split()[0])
    start = 0.0
    alias = {first, "rider", "raider", "rideur", "raideur", "ider", "ouideur"}
    for w in words[:8]:
        if n(w.word) in alias or (first and n(w.word).endswith(first[-4:])):
            start = max(0.0, w.start - 0.1); break
    # fin : sur l'énergie du signal (faster-whisper coupe parfois le dernier mot trop tôt)
    yy = np.abs(np.asarray(y)); thr = yy.max() * 10 ** (-45 / 20)
    idx = np.nonzero(yy > thr)[0]
    end = min(len(y) / sr, (idx[-1] / sr + 0.25) if len(idx) else len(y) / sr)
    sf.write(out, y[int(start * sr):int(end * sr)], sr)
    print({"coupe_debut_s": round(start, 2), "duree_s": round(end - start, 2)})


if __name__ == "__main__":
    main()
