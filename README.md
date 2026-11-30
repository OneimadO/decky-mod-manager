# Decky Mod Manager · v0.4.0

Gestionnaire de mods multi-jeux pour SteamOS / Decky Loader, en français, avec GTA IV Complete Edition Steam (12210, 1.2.0.59) comme premier adaptateur. Aucun Nexus, aucun abonnement, aucune distribution de jeu ni de mods tiers.

## Installer sur le Steam Deck

**Mises à jour** : à partir de v0.4.0, le panneau Mises à jour consulte la dernière [release GitHub](https://github.com/OneimadO/decky-mod-manager/releases/latest) au chargement puis toutes les quatre heures. Une notification et un point vert signalent une nouvelle version. Le bouton télécharge le ZIP, compare le SHA-256 publié par GitHub, contrôle le manifeste, l'identité, les privilèges et les chemins du ZIP, puis crée une copie installable de la version actuelle. Decky Loader affiche sa demande de confirmation native. Aucun mod n'est appliqué ni supprimé par la mise à jour du gestionnaire. Si le routeur interne Decky n'est pas disponible, mettre Decky Loader à jour; une installation native manuelle reste possible. Après mise à jour fermer/réouvrir le panneau si l'ancien affichage est resté chargé.

Le retour de version propose une copie locale contrôlée dans `~/.local/share/decky-mod-manager/updates`; si le plugin ne démarre plus, sélectionner le fichier `backup-...zip` dans l'installateur natif Decky. Ne supprime pas les données de jeu. Le SHA-256 atteste l'intégrité du téléchargement, pas une signature indépendante du compte GitHub : ne pas utiliser une release compromise. Cette intégration s'appuie sur une route non documentée de Decky Loader 3.3.x, à vérifier sur console; aucun contournement de privilèges.



1. Attendre la fin de toute opération de l'ancien plugin; fermer GTA IV et Rockstar.
2. Si Decky Mod Manager v0.2 est déjà installé, mettre simplement à jour le plugin par ZIP. Si tu as toujours l’ancien plugin GTA IV – Liberty City RP, désinstalle **uniquement** ce plugin (pas son bouton Nettoyage). Le journal et les fichiers installés restent en place. Ne pas utiliser l’ancien installateur bureau en parallèle.
3. Télécharger le ZIP de Decky Mod Manager, sans le décompresser, dans Téléchargements.
4. Mode Gaming > bouton … > Decky > roue dentée > Général > Mode développeur. Dans Développeur > Install Plugin from ZIP File, sélectionner le ZIP. Redémarrer Steam/Deck si le plugin n'apparaît pas.
5. Ouvrir Decky Mod Manager > Grand Theft Auto IV > Activer la gestion des mods > Ouvrir le catalogue de mods. Le plugin relit ~/.local/share/gtaiv-deck-rp/etat.json et la bibliothèque Steam, y compris sur carte SD. Si aucun préfixe, installer et lancer GTA IV une fois, connecter Rockstar, puis quitter.
6. Installer Protontricks si nécessaire. Si erreur XP/Vista, **Réparer Windows / Proton** : copie les registres Wine, corrige les anciennes exceptions Rockstar, puis interroge réellement Wine pour confirmer la version annoncée. Si le jeu ne démarre toujours pas, **Isoler les mods · démarrage test** archive seulement les modules suivis, remet Windows 10 et conserve tes parties. Les mods extérieurs restent en place. Le pack principal prépare d3dx9_43 et Windows 10, puis les modules. Ne pas relancer le jeu pendant une installation.
7. Si nécessaire, ajouter une seule fois dans Steam > Propriétés du jeu > Général > Options de lancement :
   `WINEDLLOVERRIDES="dinput8=n,b" %command%`
8. Après installation, relancer le jeu; les mods ne sont pas injectés à chaud. Vérifier visuellement chaque mod, quitter, et utiliser Détails / confirmer les tests en jeu.

## Bibliothèque de jeux (v0.3)

- **Steam** : lecture des manifestes ACF et libraryfolders.vdf (stockage interne et bibliothèques externes montées). Les configurations Flatpak Steam courantes sont également parcourues. Certaines applications et outils Steam peuvent apparaître, car un manifeste local n'identifie pas toujours le type du contenu.
- **Non-Steam** : lecture seule des raccourcis binaires Steam, de Legendary et Heroic (Epic/GOG et manifestes Amazon compatibles), de la base SQLite Lutris (mode lecture seule). Les dossiers `~/Games`, `~/games` et `Games` des cartes/disques montés sont aussi parcourus avec limites strictes pour détecter des exécutables autonomes. Un dossier candidat n'est pas une preuve d'installation complète ; les raccourcis de lanceurs sans dossier fiable ne sont pas devinés.
- **Fiche du jeu** : nom, plateforme, chemin détecté, provenance du chemin, exécutable si disponible, support / configuration / non-support, activation. Les jeux avec chemins indéterminés peuvent être associés manuellement. Les fiches ajoutées manuellement ne modifient jamais le jeu. Aucun autre catalogue de mods n’est activable tant qu’un adaptateur correspondant à l’édition n’a pas été développé.
- **Recherche et filtres** : tous, Steam, non-Steam, compatibles, activés ; 16 installations par page. Le catalogue GTA IV est accessible via la fiche après activation de gestion.
- Activer la gestion n'installe rien et ne lance pas le jeu. Désactiver la gestion masque le catalogue sans retirer les mods. Il faut retirer les mods depuis leur catalogue pour les désinstaller.
- Le moteur GTA IV reste limité à la version Steam 12210 / 1.2.0.59. Les versions non-Steam détectées peuvent être affichées mais ne sont pas activables. Un doublon réel d'installation bloque les écritures jusqu'à résolution. Les commandes valident à nouveau le chemin et le journal sélectionnés.
- Jeux installés hors des chemins connus : Ajouter manuellement, saisir un titre et le chemin. La bibliothèque ne scrute pas tout le disque ni les comptes en ligne. Les préférences sont dans `~/.local/share/decky-mod-manager/library.json`, séparées du journal historique GTA IV.
- L'expérience est inspirée de la simplicité du Workshop ; aucune intégration réelle d'abonnement au Steam Workshop n'est implémentée.

Sources des conventions de métadonnées : [Heroic Troubleshooting](https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/wiki/Troubleshooting), [Legendary](https://github.com/legendary-gl/legendary), [Lutris](https://github.com/lutris/lutris), [Decky SteamClient](https://github.com/SteamDeckHomebrew/decky-frontend-lib/blob/main/src/globals/steam-client/App.ts).

## Catalogue GTA IV

| Module | Fonction | État de validation |
|---|---|---|
| FusionFix 5.1.2 | Correctifs graphiques, options, ASI loader | Cible 1.2.0.59 |
| Liberty Unlocked | Intérieurs supplémentaires | À tester sur Deck |
| Higher Resolution Miscellaneous 3.1 | Textures diverses | À tester sur Deck |
| GCU Car Pack 1.3 | Voitures de marques réelles | À tester sur Deck; budget véhicules ajusté |
| Population | +15 / +25 / +40 % plafonds piétons; 0 rétablit l'origine | Patch de données réversible; pas un gain garanti |
| Mode libre | Import de sauvegarde 100 % dans un emplacement libre, profil sélectionnable | Test synthétique d'import et préservation |
| Liberty's Legacy 2.4.1 | Trainer natif (personnages, véhicules et options libres) | Archive auteur à déposer dans Téléchargements, aucune dépendance .NET ajoutée |
| DayL Natural Timecycle | Éclairage naturel, option de données sans ENB | Expérimental, analyse de l'archive et conflits bloquants |
| Various Pedestrian Actions | Animations de PNJ, variante standard | Expérimental, analyse de l'archive et conflits bloquants |

Liens directs publics dans games/gtaiv/engine.py. Trainer : https://gtaforums.com/topic/973091-gta-iv-12043-libertys-legacy-trainer/ . Les deux nouveaux modules de données sont facultatifs, exclus du pack principal tant que les archives réelles et la compatibilité combinée n'ont pas été validées; l'importeur refuse toute variante ambiguë ou conflit. Le trainer n'est pas un vrai simulateur RP ni une création de personnage équivalente à GTA Online, et aucun mod de gameplay nouveau n'est développé ici. Les anciens Overhaul / ScriptHookDotNet / Activities / Survival sont uniquement détectés et retirable(s); aucune nouvelle installation .NET n'est proposée.

## Vérification et statut

- Chaque nouveau fichier (y compris partagé) est associé à son SHA-256 calculé depuis la source extraite, puis contrôlé après copie. La signature locale (taille, dates et inode) est comparée à chaque actualisation. Le bouton **Vérifier tous les mods** relit intégralement les fichiers; il peut être lent.
- Vert : contenu conforme à sa source d'installation. Orange : empreinte manquante (journal historique), cache de vérification périmé ou configuration modifiée. Rouge : fichier absent, non conforme, installation interrompue. Un module absent du journal n'est pas déclaré actif. Les journaux plus anciens ne sont pas certifiés en prenant leurs fichiers actuels comme références; réinstaller individuellement pour obtenir des empreintes, si nécessaire.
- Vérifié ne signifie pas que la DLL est chargée ni que le mod fonctionne réellement. Le test en jeu est une confirmation manuelle séparée; aucun FPS ou chargement n'est inventé. Steam peut nécessiter une configuration Proton/ASI.
- SHA-256 protège contre les différences de fichiers par rapport à la source téléchargée, pas contre une source tierce elle-même malveillante. Aucun mod ou binaire n'est redistribué dans ce ZIP.
- Les fichiers d'origine ou différents sont refusés. Un retrait enlève seulement les fichiers suivis (partagés conservés) et les archive sous .deck-rp-recovery. Le nettoyage complet efface les archives, caches du pack, shaders du seul GTA IV et dossiers de mods créés par le pack seulement s'ils sont vides. Les fichiers non suivis sont préservés. Les sauvegardes personnelles ne sont pas effacées. Les copies du préfixe sont retirées après sauvegarde des parties; sans snapshot valide, le préfixe actif est conservé. Le bouton Retirer la partie importée retire seulement une copie importée inchangée.

## Stockage et nettoyage

- Taille déclarée Steam immédiate lorsque disponible, puis mesure en lecture seule des fichiers réels du dossier installé (sur disque, avec déduplication des liens physiques internes; mesure partielle indiquée par ≥). Non-Steam : mesure automatique de la page visible si dossier reconnu, ou bouton de mesure dans la fiche. Préfixes Proton et shaders externes ne sont pas inclus dans la taille de dossier.
- Chaque mod installé présente les octets alloués à ses fichiers, et distingue les fichiers propres et partagés, les téléchargements et les archives de récupération. Un téléchargement partagé peut apparaître dans deux fiches ; le total de dossier cache n'est pas leur somme. La taille d'un mod non téléchargé est inconnue et n'est pas inventée.
- Désactiver garde une copie locale; **Désinstaller + libérer** retire le mod et ses archives reconnues et son cache. La suppression exige confirmation. Les fichiers de jeu et sauvegardes ne sont pas ciblés. **Supprimer les téléchargements** conserve les mods, les shaders et les sources manuelles; **Purger les archives** conserve les mods actifs et les dossiers non reconnus. L'option auto-nettoyage (off par défaut) efface le téléchargement du mod après installation réussie uniquement.
- L'espace annoncé est une estimation (liens physiques, reprise de fichiers compressés, montages et espace réellement libéré peuvent différer). Les tailles sont recalculées à la demande ou mises en cache cinq minutes pour limiter les accès disque.

## Réglages LCD

1280×800 si disponible, objectif 30 FPS, ombres moyennes/basses, textures élevées si stables, distance de vue 25, détails 30, circulation 30. 30 FPS à 60 Hz, un seul limiteur. Ni ENB ni ReShade par défaut. Test en conduite et dans les zones peuplées. Pas de garantie de performances ni de compatibilité complète.

## Structure

- `main.py` : interface Decky (RPC et lancement de workers non-root).
- `games/registry.py` : catalogue statique avec identifiant, plateforme, chemin de données, adaptateur et actions autorisées.
- `core/integrity.py` : contrôle commun d'intégrité.
- `core/library.py` : détection locale, préférences, chemins et activation; `core/test_library.py` : tests du catalogue.
- `games/gtaiv/` : détection du jeu, Proton, catalogue, gestion réversible, sauvegardes, cache et tests.
- `src/index.tsx` : accueil multi-jeux; `src/common.ts` : types/RPC; `src/games/gtaiv.tsx` : écran GTA IV.
- Pour ajouter un autre jeu Steam ou non-Steam : enregistrer un identifiant fixe, écrire l'adaptateur de détection/version/installation/rollback et les tests, puis ajouter sa vue. Le catalogue n'autorise ni commandes arbitraires ni chemins fournis par le frontend. Aucun autre jeu n'est pris en charge pour l'instant.

## Développement / historique

Node.js 22, Python 3.9+, npm. `npm ci && npm run build`; `npx tsc --noEmit`; `python3 games/gtaiv/test_worker.py`; `python3 -m unittest core.test_library -v`. Le workflow teste les commits, construit le runtime et publie automatiquement une release sur main si la version est nouvelle. Pour publier un ajout : incrémenter package.json et package-lock.json (npm version X.Y.Z --no-git-tag-version), compléter CHANGELOG.md, tester, commit/push main. Ne jamais écraser une release existante. `python3 scripts/package_release.py` construit le ZIP installable localement.

Validation : compilation et tests synthétiques réussis (détection Steam, chemins, import/retour de sauvegarde, rétablissement Windows 10, contrôle des fichiers, refus .NET et actions non reconnues, cache et restauration). Pas d'essai sur un Steam Deck physique, pas de validation des archives tierces réelles pour les deux options nouvelles. En cas de problème, ouvrir le journal du module.
