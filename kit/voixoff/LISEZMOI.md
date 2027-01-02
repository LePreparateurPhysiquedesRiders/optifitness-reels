# Voix off : standard de montage (2026-12-25)

Référence visuelle : la voix off du 13 décembre (`kit/vo/2026-12-13/vo.mp4`, 25 000 vues). Etienne a trouvé que les
voix off automatiques suivantes avaient perdu en qualité : petites cartes sombres posées sur le rush, peu de rushs
différents, remontées mécaniques. Le moteur a été refait pour retrouver (et dépasser) la référence.

Ce fichier et l'en-tête de `motion.py` REMPLACENT les consignes plus anciennes sur les « cartes » et sur le nombre de
rushs (« 4 à 6 »). Le rendu s'arrête avec un message si ces règles ne sont pas respectées.

## DÉCISIONS D'ETIENNE DU 2027-01-02 (elles priment sur les consignes plus anciennes de la tâche)
- Une voix off CHAQUE jour, 7 sur 7, sans exception. Si aucun script n'atteint la note, on ne saute pas le jour : on
  retravaille le meilleur, puis on publie la meilleure version (vraie, CTA conforme, contrôles techniques OK) et on
  écrit sa note réelle dans qc. La science, la règle CTA et la qualité de la voix restent éliminatoires.
- 4 jours sont des MASTERCLASS : voix off PUBLIÉE le mardi, le jeudi, le samedi ou le dimanche (regarder le jour de D,
  la date de publication). Mettre `"niveau": "masterclass"` dans spec.json et niveau: "masterclass" dans le document db.

### Tous les jours
1. Écrire 3 scripts complets (3 angles différents, pas 3 hooks sur le même script), garder le meilleur.
2. Hook : règles de kit/regles_hooks.md, section « Exigence 2027 ». Porte d'entrée = une galère que tout skieur connaît.
3. Structure qui retient : 0-3 s hook ; 3-7 s on relance (« et ce n'est pas ton cardio ») sans donner la réponse ;
   la réponse arrive entre 35 et 50 % de la vidéo ; une nouvelle question ou un contraste toutes les 8 à 10 s ; à 70 %
   environ, le geste concret à refaire. Aucune phrase qu'on pourrait enlever sans perdre le sens.
4. Montage : 7 à 10 rushs. Après le rendu : `python3 kit/controle_retention.py vo.mp4 --format voixoff` doit donner OK.

### Masterclass (4 par semaine)
1. Écrire 5 scripts complets sur 5 angles. Les noter à froid, en rider qui scrolle : arrêt du scroll, envie de rester à
   chaque phrase, clarté, envie d'enregistrer, science. Réécrire le premier phrase par phrase, avec les meilleures idées
   des 4 autres. Viser 9,5 de moyenne.
2. Une idée forte et UNE image mentale qui reste (ex. « tes cuisses ne poussent pas, elles freinent »), dite et montrée.
3. Sujet : galère de masse (cuisses, arrière, poudreuse, dernière descente, genoux), ou angle neuf sur un carton de
   kit/cartons.md. Une masterclass sur deux au maximum sur les cuisses.
4. Montage : 9 à 12 rushs, le plus spectaculaire en premier ; 4 ou 5 scènes plein écran d'au moins 3 types ; chaque
   scène montre ce que dit la voix À CE MOMENT ; cover_clip choisi à la main. Le rendu refuse en dessous.
5. `python3 kit/controle_retention.py vo.mp4 --format masterclass` doit donner OK. Comparer la planche à celle de
   kit/vo/2026-12-13/vo.mp4 : si la référence reste plus belle, refaire. 4 essais de montage maximum au lieu de 3.

### Variété, version assouplie
L'interdiction « un thème pris par une voix off dans les 7 derniers jours » passe à 2 jours, et un sujet déjà traité peut
revenir après 10 jours si l'angle, le hook, l'étude ou les exos changent. Jamais le même thème deux jours de suite.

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
