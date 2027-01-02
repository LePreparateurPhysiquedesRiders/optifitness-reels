#!/usr/bin/env python3
"""Finition commune des formats Opti' FITNESS : musique + bruitages + voix CTA, -14 LUFS, couverture intégrée.
Usage en module : finition.finish(video_muette, sortie, dur, musique, voix, voix_at, sfx=[(t, fichier, gain_dB)], cover_jpg=None)
"""
import os, subprocess, json

HERE = os.path.dirname(os.path.abspath(__file__))

def probe_dur(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", p], capture_output=True, text=True)
    return float(json.loads(r.stdout)["format"]["duration"])

def finish(video, out, dur, music, voice, voice_at, sfx=(), cover_jpg=None, music_db=-17, contexte=""):
    if voice is None:      # sans voix (stories) : une piste muette prend sa place
        voice = out + ".muet.wav"; voice_at = max(0, dur - 0.3)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "0.1", voice], check=True)
        try: return finish(video, out, dur, music, voice, voice_at, sfx, cover_jpg, music_db, contexte)
        finally: os.remove(voice)
    import musique_auto      # garde la musique prévue si elle est assez longue
    music = musique_auto.choisir(music, dur, contexte, "exos")
    ins = ["-i", video, "-stream_loop", "-1", "-i", music, "-i", voice]
    parts = [f"[1:a]aformat=channel_layouts=stereo,atrim=0:{dur},asetpts=N/SR/TB,volume={music_db}dB,"
             f"volume='if(between(t,{voice_at - 0.2:.2f},{voice_at + probe_dur(voice) + 0.1:.2f}),0.35,1)':eval=frame,"
             f"afade=t=out:st={dur - 0.6:.2f}:d=0.6[m]",
             f"[2:a]aformat=channel_layouts=stereo,adelay={int(voice_at * 1000)}|{int(voice_at * 1000)}[v]"]
    labels = ["[m]", "[v]"]
    for k, (t, f, g) in enumerate(sfx):
        ins += ["-i", f]; idx = 3 + k
        parts.append(f"[{idx}:a]aformat=channel_layouts=stereo,adelay={int(t * 1000)}|{int(t * 1000)},volume={g}dB[s{k}]"); labels.append(f"[s{k}]")
    fc = ";".join(parts) + f";{''.join(labels)}amix=inputs={len(labels)}:duration=longest:normalize=0,apad,atrim=0:{dur},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
    tmp = out + ".noc.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-t", str(dur),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", tmp], check=True)
    if cover_jpg:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-i", cover_jpg, "-map", "0", "-map", "1", "-c", "copy",
                        "-c:v:1", "mjpeg", "-disposition:v:1", "attached_pic", "-movflags", "+faststart", out], check=True)
        os.remove(tmp)
    else:
        os.replace(tmp, out)
    return out


def limite(path, mo=3.8):
    """Garde une story vidéo sous `mo` Mo (elle est aussi déposée dans la page Validation, 4 Mo max)."""
    if os.path.getsize(path) <= mo * 1e6: return
    br = int(mo * 1e6 * 8 / probe_dur(path) * 0.93) - 160000; t = path + ".l.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-c:v", "libx264", "-preset", "medium", "-b:v", str(br), "-maxrate", str(int(br * 1.3)), "-bufsize", str(br), "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", t], check=True)
    os.replace(t, path)


def insecables(x):
    """Espace insécable avant : ; ? ! % pour ne jamais commencer une ligne par un signe."""
    if isinstance(x, str):
        for c in ":;?!%": x = x.replace(" " + c, "\u00a0" + c).replace("*\u00a0" + c, "\u00a0" + c + "*")
        return x
    return [insecables(v) for v in x] if isinstance(x, list) else {k: (v if k in ("clip", "music") else insecables(v)) for k, v in x.items()} if isinstance(x, dict) else x
