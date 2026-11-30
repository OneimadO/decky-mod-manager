# GTA IV – Liberty City RP · Decky 0.1.1 beta

Plugin privé, en français, destiné au Steam Deck LCD et à GTA IV Complete Edition Steam (appid 12210, version ciblée 1.2.0.59), uniquement en solo. Aucun compte Nexus, aucun abonnement, aucune distribution d'archives de mods ou de jeu.

## Installation

1. Télécharge le ZIP **sans le décompresser** dans Téléchargements sur le Deck.
2. Dans Gaming Mode : bouton … > Decky > roue dentée > Général > Mode développeur.
3. Développeur > Install Plugin from ZIP File : sélectionne le ZIP.
4. Ouvre GTA IV - Liberty City RP depuis Decky. Si absent, redémarre Steam ou le Deck.
5. Installe GTA IV sur Steam, lance-le une fois, connecte Rockstar et quitte le jeu et son launcher. Si aucun profil de sauvegarde n'est détecté, démarre jusqu'au premier moment jouable, puis quitte.
6. Dans le plugin, installe Protontricks si nécessaire. Puis "Installer / reprendre le pack".
7. FusionFix nécessite le chargement de dinput8.dll. Dans Steam > GTA IV > Propriétés > Compatibilité, Proton Experimental peut déjà le charger. Sinon, ajoute dans Général > Options de lancement :
   ```
   WINEDLLOVERRIDES="dinput8=n,b" %command%
   ```
   Ne remplace pas d'autres options utiles ; adapte-les si présentes. Le plugin ne ferme pas Steam et n'écrase pas localconfig.vdf.
8. Ne lance pas GTA IV tant que le panneau affiche une opération en cours. Après installation, Pause > Jeu > Charger une partie : sélectionne l'histoire terminée à 100 %. Si plusieurs profils Rockstar sont détectés, utilise le bouton d'import dans le profil désiré. Aucun slot existant n'est écrasé. La sauvegarde n'est pas une nouvelle histoire ou un mode multijoueur ; c'est une partie terminée pour explorer librement.

## Modules

- Pack principal : FusionFix, Liberty Unlocked, Higher Resolution Misc Pack 3.1, GCU Car Pack 1.3, population +25 % (réglable +15/+25/+40 %). Les archives sont téléchargées depuis GitHub et GTAinside (sources fixées dans engine.py). Les liens d'auteurs peuvent devenir indisponibles. Un échec ou un conflit est affiché ; relance ou installe individuellement.
- Overhaul + ScriptHookDotNet : expérimental et facultatif, .NET 4.7.2 + Visual C++ x86. Tester séparément après validation du pack de base. Pas de promesse de compatibilité ni de FPS. GTA IV ne propose pas la création de personnage complète de GTA Online ; le mode libre utilise Niko.
- Liberty's Legacy : facultatif, nécessite une archive 2.4.1 de l'auteur sur GTAForums dans Téléchargements ; pas d'automatisation d'une source publique directe non vérifiée.
- Désactivation : retire les fichiers gérés vers une archive récupérable .deck-rp-recovery. Réactivation depuis les archives publiques mises en cache, ou nouveau téléchargement. Les réglages personnalisés sont conservés dans les archives de récupération jusqu'au nettoyage complet.
- Si les fichiers existants ne correspondent pas, le module refuse de les écraser. Ne mélange pas d'autres installateurs.
- Ce plugin partage le journal de notre installateur bureau V4. Ne lance pas les deux en même temps.

## Erreur Windows XP / Vista après Overhaul

La version 0.1.1 remet Windows 10 après les installations de dépendances, y compris lorsque .NET échoue. Un échec de .NET reste un échec : inutile de réinstaller à répétition. Si le jeu refuse de démarrer, ferme GTA IV et Rockstar puis utilise **Réparer Windows / Proton**. Ce bouton ne réinitialise pas le préfixe et ne retire aucun mod ni sauvegarde. Alternative Konsole (Protontricks Flatpak) :

```bash
flatpak run com.github.Matoking.protontricks 12210 -q win10
```

Si le message persiste, vérifie la version dans Protontricks > GTA IV > Select the default wineprefix > Run winecfg > Applications. Sélectionne Windows 10 pour Default Settings et vérifie les éventuelles exceptions GTAIV.exe / Launcher.exe / PlayGTAIV.exe. Ne supprime pas le dossier compatdata.

Mise à jour : installe le ZIP de cette version dans le menu développeur Decky, après la fin de toute opération du plugin. Le nom du plugin et son journal de données restent identiques ; inutile de désinstaller les mods.

## Libérer l'espace

* **Estimer l'espace récupérable** : taille approximative des mods suivis, téléchargements, archives et shaders de GTA IV.
* **Vider le cache** : supprime les téléchargements du pack, ses extractions temporaires et les shaders de GTA IV exclusivement ; les shaders peuvent revenir automatiquement. Les mods restent actifs.
* **Désinstaller + libérer l'espace** : retire les mods suivis, dossiers créés par le pack et leurs résidus (y compris ajouts ultérieurs dans ces dossiers lorsque la version du jeu est inchangée), archives de récupération, téléchargements, shaders et copies Proton du pack. Si un snapshot du préfixe d'origine existe, restaure celui-ci après sauvegarde vérifiée des parties puis réinjecte les fichiers SGTA4 récents dans les chemins internes sûrs. Les anciennes copies sont supprimées après vérification. Les sauvegardes externes ne sont pas effacées. Sans snapshot valide, le préfixe actif et ses dépendances restent en place. Les dossiers non suivis ne sont pas supprimés.
* **Retirer la partie importée** : enlève uniquement le fichier SGTA4 importé par ce plugin si son SHA-256 est inchangé. Conserve une partie qui a été jouée ou n'est pas identifiée avec certitude.
* Les copies de sécurité de sauvegardes (petits fichiers SGTA4), l'état et le journal sont conservés sous ~/.local/share/gtaiv-deck-rp/. N'efface pas ces copies sans les avoir vérifiées ! Le jeu Steam d'origine reste intact. Si tu veux aussi effacer le jeu, désinstalle-le via Steam APRÈS le nettoyage. Si tu avais ajouté WINEDLLOVERRIDES manuellement, retire cette option après désinstallation des mods. Si des mods externes ont été ajoutés, ils peuvent nécessiter une désinstallation manuelle.
* Ne désinstalle pas le plugin Decky avant que le nettoyage du pack ne soit terminé.

## Validation

Compilation Rollup avec le preset officiel Decky, vérification syntaxique Python/JS, tests synthétiques de détection Steam, import en emplacement libre sans écrasement, retrait d'une sauvegarde importée intacte uniquement, désactivation et réactivation, blocage dépendants, suppression des caches ciblés, restauration de préfixe, conservation des sauvegardes plus récentes, refus de liens symboliques, rétablissement Windows 10 après succès/échec simulé de .NET et commande de réparation indépendante. Aucun Steam Deck physique ni session GTA IV réelle n'a été testé ici ; la version est une bêta à tester sur ton matériel. Les téléchargements publics sont nécessaires au premier lancement de chaque module ; leur disponibilité et les performances réelles ne sont pas garanties. En cas d'échec, ouvre le journal dans le plugin.
