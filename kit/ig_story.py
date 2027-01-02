#!/usr/bin/env python3
"""Publie UNE story vidéo sur Instagram. IG_TOKEN=... python3 kit/ig_story.py --url URL [--file video.mp4]
- Essaie d'abord l'URL publique (si elle répond 200) ; sinon envoie le fichier directement à Instagram (envoi « resumable »), sans passer par GitHub.
- stderr : {"containerId": ...} dès la création. stdout : {"ok": true, "id": ..., "containerId": ..., "via": "url"|"fichier"} ou {"ok": false, "step", "error"} (erreur brute, jamais le token).
"""
import argparse, json, os, sys, time, urllib.request, urllib.parse, urllib.error
IG, API = "17841402643449604", "https://graph.facebook.com/v23.0"
TOK = os.environ["IG_TOKEN"]
def call(url, data=None, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers or {}), timeout=180) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        b = e.read().decode("utf8", "replace")
        try: return json.loads(b)
        except ValueError: return {"error": {"code": e.code, "message": b[:300]}}
    except Exception as e: return {"error": {"message": f"réseau : {type(e).__name__}", "is_transient": True}}
post = lambda path, **k: call(f"{API}/{path}", urllib.parse.urlencode({**k, "access_token": TOK}).encode())
get = lambda path, **k: call(f"{API}/{path}?" + urllib.parse.urlencode({**k, "access_token": TOK}))
def end(d, code): print(json.dumps(d, ensure_ascii=False).replace(TOK, "***")); sys.exit(code)
def reachable(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, method="HEAD"), timeout=20) as r: return r.status == 200
    except Exception: return False
def main():
    a = argparse.ArgumentParser(); a.add_argument("--url", default=""); a.add_argument("--file", default=""); a = a.parse_args()
    via = "url" if a.url and reachable(a.url) else "fichier"
    if via == "fichier" and not os.path.isfile(a.file): end({"ok": False, "step": "source", "error": {"message": "ni URL valide ni fichier"}}, 1)
    c = post(f"{IG}/media", media_type="STORIES", **({"video_url": a.url} if via == "url" else {"upload_type": "resumable"}))
    if "id" not in c: end({"ok": False, "step": "container", "error": c.get("error", c)}, 1)
    cid = c["id"]; print(json.dumps({"containerId": cid}), file=sys.stderr, flush=True)
    if via == "fichier":
        b = open(a.file, "rb").read()
        up = call(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/v23.0/{cid}", b, {"Authorization": "OAuth " + TOK, "offset": "0", "file_size": str(len(b)), "Content-Type": "application/octet-stream"})
        if not up.get("success"): end({"ok": False, "step": "upload", "containerId": cid, "error": up.get("error") or up.get("debug_info") or up}, 1)
    st = {}
    for _ in range(40):
        st = get(cid, fields="status_code,status")
        if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"): break
        time.sleep(8)
    if st.get("status_code") != "FINISHED": end({"ok": False, "step": "processing", "containerId": cid, "error": st}, 1)
    p = post(f"{IG}/media_publish", creation_id=cid)
    if "id" not in p: end({"ok": False, "step": "publish", "containerId": cid, "error": p.get("error", p)}, 1)
    end({"ok": True, "id": p["id"], "containerId": cid, "via": via}, 0)
if __name__ == "__main__": main()
