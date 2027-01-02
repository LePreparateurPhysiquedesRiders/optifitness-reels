# Banque d'exercices 3D : règles de biomécanique (2026-12-25)
- `exos.py` : poses clés. `flat(x, y, h, yaw, phi)` = pied planté, `phi` = talon levé (l'avant-pied reste à plat, la basket plie).
- Sauts : flexion → `toff`/`off1` (extension complète sur l'avant-pied) → vol → `land` (avant-pied puis talon) → amorti.
- Réception sur une jambe : genou ~70-80° de flexion, genou au-dessus du pied, tronc légèrement penché.
- Fentes : tibia avant vertical, genou arrière sous la hanche. Squats : cuisses à l'horizontale, bras en contrepoids.
- `dur` (catalogue) = durée réelle d'un cycle ; `loop: false` = exercice à sens unique, jamais lu à l'envers.
- Contrôle : `CHECK=1 JOBS=chk python3 exos.py 600 10 ALL` puis `python rider_mh.py chk/<id>.json` signale appuis décalés,
  amplitudes non humaines, objets traversés et centre de masse hors des appuis.
- Rendu : `python3 exos.py 600 10 ALL`, `rider_mh.py` sur chaque job, puis `pack.py OUT DST 600 catalog.json`.
