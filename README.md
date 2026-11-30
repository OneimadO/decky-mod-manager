# Decky Mod Manager · v0.2.0 bêta

Gestionnaire de mods multi-jeux pour SteamOS / Decky Loader, en français, avec GTA IV Complete Edition Steam (12210, 1.2.0.59) comme premier adaptateur. Aucun Nexus, aucun abonnement, aucune distribution de jeu ni de mods tiers.

## Installer sur le Steam Deck

1. Attendre la fin de toute opération de l'ancien plugin; fermer GTA IV et Rockstar.
2. Dans Decky > Paramètres > Plugins, désinstaller **uniquement** l'ancien plugin GTA IV – Liberty City RP (pas son bouton Nettoyage). Le journal et les fichiers installés restent en place. Ne pas utiliser l'ancien installateur bureau en parallèle.
3. Télécharger le ZIP de Decky Mod Manager, sans le décompresser, dans Téléchargements.
4. Mode Gaming > bouton … > Decky > roue dentée > Général > Mode développeur. Dans Développeur > Install Plugin from ZIP File, sélectionner le ZIP. Redémarrer Steam/Deck si le plugin n'apparaît pas.
5. Ouvrir Decky Mod Manager > Grand Theft Auto IV. Le plugin relit ~/.local/share/gtaiv-deck-rp/etat.json et la bibliothèque Steam, y compris sur carte SD. Si aucun préfixe, installer et lancer GTA IV une fois, connecter Rockstar, puis quitter.
6. Installer Protontricks si nécessaire. Si erreur XP/Vista, **Réparer Windows / Proton**. Le pack principal prépare d3dx9_43 et Windows 10, puis les modules. Ne pas relancer le jeu pendant une installation.
7. Si nécessaire, ajouter une seule fois dans Steam > Propriétés du jeu > Général > Options de lancement :
   `WINEDLLOVERRIDES="dinput8=n,b" %command%`
8. Après installation, relancer le jeu; les mods ne sont pas injectés à chaud. Vérifier visuellement chaque mod, quitter, et utiliser Détails / confirmer les tests en jeu.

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
- Les fichiers d'origine ou différents sont refusés. Un retrait enlève seulement les fichiers suivis (partagés conservés) et les archive sous .deck-rp-recovery. Le nettoyage complet efface les archives, caches du pack, shaders du seul GTA IV et dossiers de mods créés par le pack (y compris leurs résidus, voir confirmation). Les sauvegardes personnelles ne sont pas effacées. Les copies du préfixe sont retirées après sauvegarde des parties; sans snapshot valide, le préfixe actif est conservé. Le bouton Retirer la partie importée retire seulement une copie importée inchangée.

## Réglages LCD

1280×800 si disponible, objectif 30 FPS, ombres moyennes/basses, textures élevées si stables, distance de vue 25, détails 30, circulation 30. 30 FPS à 60 Hz, un seul limiteur. Ni ENB ni ReShade par défaut. Test en conduite et dans les zones peuplées. Pas de garantie de performances ni de compatibilité complète.

## Structure

- `main.py` : interface Decky (RPC et lancement de workers non-root).
- `games/registry.py` : catalogue statique avec identifiant, plateforme, chemin de données, adaptateur et actions autorisées.
- `core/integrity.py` : contrôle commun d'intégrité.
- `games/gtaiv/` : détection du jeu, Proton, catalogue, gestion réversible, sauvegardes, cache et tests.
- `src/index.tsx` : accueil multi-jeux; `src/common.ts` : types/RPC; `src/games/gtaiv.tsx` : écran GTA IV.
- Pour ajouter un autre jeu Steam ou non-Steam : enregistrer un identifiant fixe, écrire l'adaptateur de détection/version/installation/rollback et les tests, puis ajouter sa vue. Le catalogue n'autorise ni commandes arbitraires ni chemins fournis par le frontend. Aucun autre jeu n'est pris en charge pour l'instant.

## Développement / historique

Node.js 22, Python 3.9+, npm. `npm ci && npm run build`; `npx tsc --noEmit`; `python3 games/gtaiv/test_worker.py`. Workflow GitHub Actions inclus. Le ZIP contient le frontend compilé et les sources. Si le dépôt n'est pas encore synchronisé, `source-history.bundle` contient l'historique Git local et le tag bêta; récupérer le dépôt avec `git clone source-history.bundle decky-mod-manager` après extraction.

Validation : compilation et tests synthétiques réussis (détection Steam, chemins, import/retour de sauvegarde, rétablissement Windows 10, contrôle des fichiers, refus .NET et actions non reconnues, cache et restauration). Pas d'essai sur un Steam Deck physique, pas de validation des archives tierces réelles pour les deux options nouvelles. En cas de problème, ouvrir le journal du module.
