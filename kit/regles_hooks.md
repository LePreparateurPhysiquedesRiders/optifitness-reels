version: 1798913076-1dd7
# Règles de hooks Opti' FITNESS (résumé du Content Studio)

## OBJECTIF N°1 (Etienne, 2026-12-30, tous formats ; à garder à chaque mise à jour)
Dans l'ordre : le plus de VUES, puis d'ENREGISTREMENTS, puis de LIKES, pour gagner des ABONNÉS. Entre deux idées justes et conformes, on prend toujours celle qui sert le mieux cet objectif.
- Vues : hook compris en 1 s par n'importe quel skieur ou snowboardeur, rider en action dès la 1re image. Cible : skip < 40 %.
- Enregistrements : la description contient quelque chose à refaire (3 exos avec séries et consignes, test, routine) et le hook ou la voix l'annonce.
- Likes et abonnés : le rider se reconnaît (« c'est moi ») et comprend que ce compte l'aide pour son ride.
- Jamais au prix de la vérité : science vérifiée, aucune promesse fausse, règle CTA respectée.

## Exigence 2027 (Etienne, 2027-01-02, tous formats ; à garder à chaque mise à jour, fait partie de la PRIORITÉ ABONNÉS)
Etienne demande de monter le niveau de CHAQUE vidéo (hook, montage, rétention). Ces règles priment sur les plus anciennes.
- Hooks : en écrire au moins 8 par reel type1 (12 pour une voix off), en garder 1. Éliminer d'office tout hook qui rate un de ces 5 tests :
  1. Télésiège : un skieur moyen le dirait à un pote, avec ces mots-là. Une phrase de coach ou de manuel échoue.
  2. Masse : 8 skieurs sur 10 ont déjà vécu la scène.
  3. Image : la scène se voit sur la 1re image du rush choisi (poudreuse dans le hook = poudreuse à l'écran).
  4. 5 premiers mots : le mot fort y est (cuisses, cramé, poudreuse, genou, chute).
  5. Manque : on ne peut pas deviner la réponse, mais on sait exactement ce qu'on va apprendre.
  Puis duel : les 3 survivants comparés deux à deux, « lequel m'arrête le plus vite ? ». Comparer aussi le gagnant aux 4 cartons : s'il est nettement plus faible, recommencer.
- Montage type1 : TOUJOURS 2 ou 3 rushs différents : render_type1.py --clip A --start S --clip2 B --start2 S2 [--clip3 C --start3 S3]. Le plus spectaculaire en premier, rider en plein effort à la seconde S. Même sport, lumières ou terrains différents. Incrémenter uses sur chaque rush utilisé.
- Contrôle obligatoire après CHAQUE rendu (remplace la planche à faire soi-même) : python3 kit/controle_retention.py VIDEO --format court|exos|voixoff|masterclass --planche planche.png. Verdict « A CORRIGER » = reel refait, jamais déposé tel quel.
- Description : 1re ligne = hook ; juste après, ce qu'on gagne à enregistrer (« Garde ce post pour ta prochaine séance : … »).
- Série « Sauve tes cuisses » : lire et appliquer kit/cartons.md (lundi, mercredi, vendredi), avec ses exceptions à la variété.
- Voix off : 7 par semaine, dont 4 masterclass (mardi, jeudi, samedi, dimanche) : lire kit/voixoff/LISEZMOI.md AVANT d'écrire le script.

## Règles de base
- Une seule idée, 8 à 14 mots idéalement (20 max), comprise en 1 seconde.
- Sujet précis : un sport, un geste, un moment (réception, 3e descente, virage, take-off, fin de journée).
- Tension dès les premiers mots : problème, contradiction ou défi. Tutoiement, phrase parlée, pas de jargon non expliqué.
- Le hook promet, la vidéo livre. Aucun chiffre sans étude. Aucun vécu, client ni résultat inventé.
- Varier les zones et gestes (pas toujours genou + squat).

## Formules (familles)
Appel d'identité (« Si tu [situation précise], regarde ça. ») · Frappe contre-intuitive (« [Idée reçue] : c'est faux. ») · Boucle ouverte (résultat nommé, cause cachée, jamais la réponse dans le hook) · Résultat d'abord · Alerte erreur (« Cette erreur te coûte [conséquence concrète]. ») · Liste teasée (« [N] exos avant [objectif précis] ») · Question défi (« Tu tiens [durée] ? ») · POV (scène vécue par le rider) · À envoyer à un pote · Chiffre d'abord (uniquement sourcé) · Promesse en temps court · Savoir caché (seulement si vraiment peu connu).
Structures qui ont le mieux marché chez Etienne : « 3 astuces pour poser tes [figure] comme un boss » (record) ; contraste force/résultat (« Ton [exo] est à [niveau] mais tu [échec en ride]. Le problème ? ») ; question symptôme (« TES [ZONE] [DÉFAUT] EN [MOMENT] ? ») ; liste diagnostic (« [N] erreurs qui sabotent tes réceptions »).
Flops : citer plusieurs sports d'un coup ; annonce personnelle sans sport ni enjeu ; formules interdites : « Le secret que », « Tu ne devineras jamais », « Game changer », « Spoiler : ».

## Passe anti-IA
Pas de tiret cadratin, pas de mots creux (« game changer », « booster », « ultime », « incroyable »), pas de tournure « Et voilà », « Pas de magie », « C'est brutal ». Phrases courtes, concrètes, orales. Pas de caractères invisibles. Relire comme Etienne le dirait.

## Description : 125 premiers caractères
Hook + mots-clés recherchés (2-3 expressions placées telles quelles : ex « préparation physique ski », « renforcement genoux ski »). Puis corps, CTA unique « Commente "ATHLETE" » + fin qui vend le programme / l'accompagnement personnalisé (voir règle CTA), 4 hashtags du sport (ski-snow : #skier #snowboard #skiperformance #preparationphysique).

## Barrière 5 000 vues (critères)
Un hook passe s'il : arrête le scroll hors niche (situation ou douleur très répandue), est compris sans contexte, crée une tension immédiate, donne envie d'envoyer à un pote, et laisse l'impression « ce compte est fait pour moi ». Carton = ≥ max(5 000, 2 × médiane) ; flop = < 0,6 × médiane ou skip > 50 %.

## Hooks de SITUATION d'abord (règle d'Etienne du 2026-12-25, à garder à chaque mise à jour de ce résumé)
- Au moins 3 reels sur 4 ont un hook de situation : une scène que le rider vit, un objectif de ride ou une liste utile. Modèles : « 3 astuces pour poser ton premier cork » · « 3 exos pour ne plus finir assis en réception » · « Tes cuisses lâchent à la 3e descente ? Fais ça » · « POV : 3e pillow et tes jambes disent stop » · « L'erreur qui te fait sortir du rail de travers » · « Envoie ça au pote qui finit cramé à midi ».
- La réponse reste 100 % préparation physique (exercices, force, prévention), sans conseil de technique de ski. Si le hook promet 3 astuces ou 3 exos, la description les donne toutes, avec séries et consignes.
- Les chiffres d'étude (« 56 études », « chez 501 sportifs », « +17 % ») vont dans la description et la voix, plus dans le hook. Exception : 1 hook chiffré sur 4 au maximum, si le chiffre parle à n'importe quel rider.
- Constat sur le compte (13 au 24 décembre 2026) : skip < 40 % = 1 672 vues médianes, skip > 60 % = 311. Les questions de salle (repos, séries, surcharge) font fuir.
- PRIORITÉ ABONNÉS (demande d'Etienne du 2026-12-30, prime pour choisir et classer les hooks de tous les formats, voix off comprise) : au moins 3 trial reels sur 5, 2 classiques nouveaux sur 3 et la voix off partent d'une galère que TOUT skieur connaît (cuisses cramées, assis en arrière, poudreuse qui brûle, dernière descente). Modèles des 4 cartons : « Ce qui sauve tes cuisses en poudreuse » (65 000 vues) · « Cramé après 2 descentes, même avec un bon niveau » (26 000) · « Presque tout le monde skie les fesses en arrière » (15 500) · « 3 erreurs qui te cuisent les cuisses en poudreuse » (9 500). Le thème change chaque jour (règle VARIÉTÉ), la porte d'entrée reste cette galère. VARIANTES DE CARTONS : 2 fois par semaine (reels du jeudi et du dimanche, 17:30), la Fournée décline un reel qui a percé ; lire et appliquer kit/cartons.md (règle, exceptions à la variété, liste, suivi).
- Interdit en hook : matériel ou débat de salle (Smith machine, BOSU, échec, rouleau), « N semaines / N personnes ». Penser aussi « 3 erreurs qui… » (2 400 vues médianes).

## Logique par format
- ~10 s (type1) : objectif portée (vues + abonnés), viralité forte/tension maximale mais promesse tenable ; 15 % de hooks coaching.
- Exos : 1 par jour maximum ; hook de situation, jamais un nom d'exercice.
- Quiz : ARRÊTÉ en reel depuis le 2026-12-25 (skip moyen 67 %). Il vit seulement en story vidéo de 5 s (render_quiz.py, "story": true).
- Voix off : vues + clients (50 % coaching). Facecam : clients (70 % coaching), rigueur maximale.
- Saison déc.-fév. : pleine saison (fatigue cumulée, prévention, tenir toute la journée).

## Règle CTA « ATHLETE » (Etienne, 2026-12-13, éliminatoire)
Commenter ATHLETE mène à SON PROGRAMME / accompagnement 100 % personnalisé construit avec le rider, jamais à un cadeau. Exemples à varier : « Commente "ATHLETE" et on construit ensemble ton programme » ; « … pour un programme taillé pour ton ride, ton niveau et tes objectifs » ; « … et on adapte ta prépa à toi, pas à un plan copié-collé ». INTERDIT partout (description, écran, voix) : « je te donne/envoie/prépare ton plan », « pour obtenir ton plan d'entraînement », « reçois ton programme », toute promesse de plan, PDF ou conseils gratuits.

## BILAN DU COMPTE (2027-01-02, Windsor 21/12-01/01, publiés depuis 24 h+)
- Médianes de vues : trial 971 (52) · classiques 1 154 (36) · voix off 1 351 (12).
- Top vues : « Opéré du croisé, ta cuisse opérée reste plus faible ? » 2 728 (trial) · « La poudreuse te crame les cuisses ? » 2 694 (variante carton, 12 enr.) · « Essoufflé dès la première descente ? » 2 610 · « 0 sport en novembre, puis 6 jours de ski ? » 2 593 · VO « un muscle que presque personne n'entraîne » 2 343.
- Top enregistrements : exos « Snowboard : tes cuisses brûlent dès la 3e piste ? » 14 (628 v) · « La poudreuse te crame les cuisses ? » 12 · « 3 exos pour un pop plus explosif » 9, 56 likes.
- Flops : « POV : 4e jour de snow et lacer tes boots… » 45 · « Cuisses fléchies tout le run en poudreuse ? » 55 · « Même programme, 585 personnes » 135 · « Squat sur bosu… » 138 · « Envoie ça au pote… pause de midi » 144.
- À refaire : galère de ride vécue en question directe (cuisses cramées, souffle, genou opéré), skip < 40 % ; variantes de cartons ; « 3 exos » pour les enregistrements.
- À éviter : POV de vie quotidienne hors ski, débat de salle ou chiffre d'étude dans le hook, « Envoie ça au pote » sur un sujet abstrait.
