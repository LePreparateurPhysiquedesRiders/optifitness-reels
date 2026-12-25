# Voix off : standard de montage (2026-12-25)

Référence visuelle : la voix off du 13 décembre (`kit/vo/2026-12-13/vo.mp4`, 25 000 vues). Etienne a trouvé que les
voix off automatiques suivantes avaient perdu en qualité : petites cartes sombres posées sur le rush, peu de rushs
différents, remontées mécaniques. Le moteur a été refait pour retrouver (et dépasser) la référence.

Ce fichier et l'en-tête de `motion.py` REMPLACENT les consignes plus anciennes sur les « cartes » et sur le nombre de
rushs (« 4 à 6 »). Le rendu s'arrête avec un message si ces règles ne sont pas respectées.

## Ce qui est obligatoire
- 3 premières secondes : titre « Rideur, Rideuse ? » + hook au centre, rush assombri (automatique).
- 3 à 5 scènes PLEIN ÉCRAN (exo, stat, compare, list) qui alternent avec les rushs : jamais plus de 2 d'affilée,
  entre 35 et 55 % de la durée totale. Au moins une scène `exo` si un exercice est cité.
- 1 ou 2 `chip` (mot géant de 1 à 4 mots) sur le rush, à un moment fort, et 1 `source`.
- `until` sur chaque scène plein écran (elle se termine avec la phrase) et `ats` sur les listes.
- 7 à 10 rushs DIFFÉRENTS, d'action uniquement (virage engagé, saut, poudreuse, rail). Le plus spectaculaire en premier.
  Interdits : télésiège, téléphérique, paysage vide, ski-spatules seuls, rider minuscule, sport qui n'est pas celui du sujet.
- `cover_clip` : choisir l'image de couverture (rider net, en pleine action).
- Deux plans du même rush ne se suivent jamais.

## Personnage 3D
Chaque exercice se joue à sa vraie vitesse et dans le bon sens. Choisir l'id qui montre EXACTEMENT ce que dit la voix ;
s'il n'existe pas, faire une scène `list` ou `stat`, jamais un exercice approchant.

## Voix : si `voix.sh convert` échoue (Applio récent), une fois après `setup`
```bash
cd ~/voix-etienne/applio && grep -rln "torch.jit.script" --include=*.py . | xargs sed -i 's/^\( *\)@torch\.jit\.script/\1# @torch.jit.script/; s/torch\.jit\.script(\([^()]*\))/\1/g'; mkdir -p models && cp -r rvc/models/* models/
```
Écouter le dernier mot (« programme ») : s'il est mal reconnu dans conv.wav mais bon dans omni.wav, recoller l'attaque du mot depuis omni.wav.

## Contrôle visuel
Sur la planche : les scènes 3D sont lisibles, aucun texte ne se chevauche, l'exercice montré est bien celui dont parle la voix,
le rider est visible dès la première image, la couverture montre un rider et pas une scène 3D.
