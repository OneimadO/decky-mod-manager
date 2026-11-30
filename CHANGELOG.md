# Historique

## v0.4.0
- Mises à jour depuis les versions GitHub, notification Decky, SHA-256 et validation du paquet avant confirmation native. Copie de secours de la version précédente.
- Tailles disque des dossiers des jeux (Steam et non-Steam), taille des mods suivis, téléchargements et archives, espace libre sur le disque du jeu et du cache.
- Suppression par mod (avec ou sans copie), purge des téléchargements et archives, auto-nettoyage facultatif après installation réussie.
- Réparation Proton alignée sur la commande win10 validée par Damien.
- Workflow de publication automatique des versions testées.

## v0.3.1 bêta
- Réparation ciblée Wine AppDefaults de GTA IV et Rockstar, copie du registre et contrôle de version 10.0 via le runtime.
- Démarrage de test : archivage des mods suivis, sauvegardes préservées, signalement des modules externes.
- Nettoyage limité aux fichiers suivis et dossiers vides; protection en cas de conflit de création.
- Protontricks installable avant que le préfixe soit prêt; tests de réparation négatifs et positifs.

## v0.3.0 bêta
- Bibliothèque locale Steam / non-Steam : manifestes, raccourcis, Heroic, Legendary, Lutris, dossiers autonomes.
- Fiche avec chemin, source et statut; activation persistante; recherche, filtres, pagination.
- Ajout manuel / association de dossier; aucune modification des jeux non pris en charge.
- Protection de l'installation GTA IV sélectionnée, blocage des doublons, journal historique préservé.
- Tests de découverte et d'activation intégrés au CI.

## v0.2.0 bêta
- Gestionnaire multi-jeux, module GTA IV Steam, contrôle SHA-256 et confirmation manuelle en jeu.
- Suppression de l'installation .NET du catalogue.

## v0.1.1
- Plugin GTA IV d'origine et journal d'installation réversible.
