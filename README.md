# Boîte à outils de montage Opti' FITNESS

Installation : `bash setup.sh` (crée `~/opti`).

| Outil | Rôle |
|---|---|
| `opti.py` | voix, bruitages, mixage, finition image, ralentis, rythme, contrôle qualité |
| `listen.py` | écoute locale : sons reconnus, défauts, équilibre voix/musique |
| `gem.py` | critique Gemini (clé fournie dans la conversation, jamais enregistrée ici) |
| `bank.py` | banque de sons libres de droits : `sync`, `find`, `stats` |
| `studio.py` | 24 looks, 59 transitions, musique originale, profil de style |
| `amelio.py` | amélioration vidéo automatique avec la carte graphique du PC |
| `musique.py` | choisit une musique selon le contexte parmi 15 morceaux maison et en extrait le bon passage, calé sur un temps fort |
| `acestep.sh`, `acestep.py` | créent de nouveaux morceaux avec ACE-Step 1.5 (gratuit, sans carte graphique). Installation à part : `bash acestep.sh` |
| `clips.py` | recherche et téléchargement de clips Pixabay (clé fournie dans la conversation) |
| `mascotte.py` | mascotte 3D « Le Rider » (coloris A : veste teal, casque blanc, masque violet) : poses squat, squat 1 jambe (genou qui rentre, bassin qui s'affaisse), chaise 1 jambe, montée sur marche, rendues sur fond transparent avec Blender. Installation à part : `bash mascotte.sh` |

Sons : Kenney, Sonic Pi et uisfx sous licence CC0. Transitions shader : gl-transitions sous licence MIT.

Musiques : `musiques/`, créées avec ACE-Step 1.5 (licence MIT) à partir de descriptions originales, sans voix ni morceau de référence.
