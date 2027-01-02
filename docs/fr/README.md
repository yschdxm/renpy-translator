<div align="center">

<img src="../../.github/assets/logo.png" width="96" height="96" alt="Logo de l’outil de traduction de jeux Ren'Py">

# Outil de traduction de jeux Ren'Py

**Atelier de traduction assistée par IA tout-en-un pour localiser les visual novels en chinois**
<br>
<sub>De l’importation avec extraction automatique à la traduction soignée grâce aux profils de personnages et à la reprise fluide entre versions, jusqu’à la correction automatique des erreurs de compilation et à la création du paquet en un clic</sub>

<br>

[![Dernière version](https://img.shields.io/github/v/release/yschdxm/renpy-translator?style=flat-square&color=2563eb&label=Derni%C3%A8re%20version)](https://github.com/yschdxm/renpy-translator/releases)
[![Nombre total de téléchargements](https://img.shields.io/github/downloads/yschdxm/renpy-translator/total?style=flat-square&color=334155&label=Nombre%20total%20de%20t%C3%A9l%C3%A9chargements)](https://github.com/yschdxm/renpy-translator/releases)
[![Plateformes prises en charge](https://img.shields.io/badge/Plateformes%20prises%20en%20charge-Windows%20%7C%20macOS%20%7C%20Linux-334155?style=flat-square)](https://github.com/yschdxm/renpy-translator/releases)
[![Moteur Ren'Py](https://img.shields.io/badge/Ren'Py-7.x%20%7C%208.x-334155?style=flat-square)](https://www.renpy.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](../../LICENSE)
[![Afdian](https://img.shields.io/badge/Afdian-Soutenir%20le%20d%C3%A9veloppement-784bd1?style=flat-square&logo=afdian&logoColor=white)](https://ifdian.net/a/yschdxm)
[![Patreon](https://img.shields.io/badge/Patreon-FF424D?style=flat-square&logo=patreon&logoColor=white)](https://www.patreon.com/c/yschdxm)

<br>

[Problèmes résolus](#pourquoi-cet-outil-est-nécessaire) · [Fonctionnalités principales](#aperçu-des-fonctionnalités-principales) · [Processus de localisation en chinois](#localiser-en-chinois-en-cinq-étapes) · [Téléchargement rapide](#démarrage-rapide) · [Guide d’utilisation complet](guide.md) · [Développement et architecture](#développement-et-architecture-technique) · [Soutenir le développement](#-soutenir-le-développement)

<br>

[简体中文](../../README.md) · [English](../en/README.md) · [繁體中文](../zh-Hant/README.md) · [日本語](../ja/README.md) · [한국어](../ko/README.md) · [Español](../es/README.md) · [Français](../fr/README.md) · [Deutsch](../de/README.md) · [Italiano](../it/README.md) · [Português](../pt/README.md) · [Nederlands](../nl/README.md)

[Svenska](../sv/README.md) · [Dansk](../da/README.md) · [Norsk](../no/README.md) · [Suomi](../fi/README.md) · [Polski](../pl/README.md) · [Čeština](../cs/README.md) · [Română](../ro/README.md) · [Magyar](../hu/README.md) · [Türkçe](../tr/README.md) · [Ελληνικά](../el/README.md)

[Русский](../ru/README.md) · [Українська](../uk/README.md) · [Български](../bg/README.md) · [Српски](../sr/README.md) · [العربية](../ar/README.md) · [فارسی](../fa/README.md) · [עברית](../he/README.md) · [اردو](../ur/README.md) · [हिन्दी](../hi/README.md) · [বাংলা](../bn/README.md)

[मराठी](../mr/README.md) · [தமிழ்](../ta/README.md) · [తెలుగు](../te/README.md) · [Tiếng Việt](../vi/README.md) · [Bahasa Indonesia](../id/README.md) · [Bahasa Melayu](../ms/README.md) · [Filipino](../fil/README.md) · [ไทย](../th/README.md) · [ខ្មែរ](../km/README.md) · [မြန်မာ](../my/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/hero-showcase-dark.webp">
  <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/hero-showcase.webp">
  <img src="../../.github/assets/hero-showcase.webp" alt="Animation de présentation de l’outil de traduction de jeux Ren'Py" width="100%">
</picture>

</div>

**Importation**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

**Exportation**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Expérimental)

Décompressez entièrement le ZIP Android et installez l’APK en suivant README.txt. Au premier lancement, sélectionnez le dossier ou tous les fichiers .rtdata à la fois. Le guide d’installation et les invites de sélection des parties dans l’application utilisent la langue cible du projet. Le sélecteur de fichiers du système utilise la langue de l’appareil.

- **ZIP de structure originale**　En cas de succès, le fichier du même nom est remplacé.
- **Par plateforme**　Chaque lot conserve ses paquets par plateforme.

<br>

## Pourquoi cet outil est nécessaire

Avec les méthodes classiques de localisation d’un visual novel Ren'Py en chinois, **les erreurs d’extraction, les traductions automatiques qui brisent l’immersion, le travail à refaire après une mise à jour et les plantages à l’exportation** absorbent souvent 80 % des efforts. Cet outil repense tout le processus de localisation autour de ces difficultés concrètes.

| Les cauchemars de la localisation traditionnelle de Ren'Py en chinois | La réponse de l’outil de traduction de jeux Ren'Py |
| :--- | :--- |
| **Le casse-tête de l’extraction et de l’environnement**<br>Archives `.rpa`, fichiers `.rpyc` sans sources et versions incompatibles du SDK de Ren'Py 7.x et 8.x | **Créez un projet en un clic en choisissant un dossier ou en déposant un zip**. L’outil détecte la version du moteur, télécharge de préférence le SDK correspondant et effectue automatiquement l’extraction et la décompilation. Il est immédiatement utilisable. |
| **Une traduction automatique incohérente qui brise l’immersion**<br>Noms traduits au hasard, termes propres rendus différemment et personnages qui parlent tous de la même façon | **Traduction soignée par IA et avec contexte**. Un seul appel traduit les noms et dresse les profils de personnalité et de langage des personnages. Le glossaire s’enrichit automatiquement et est injecté avec précision par lot pour économiser des jetons. |
| **Textes oubliés et plantages du moteur à l’exportation**<br>Les boutons sans `_()` dans le code source échappent à la traduction, les signes `%` sans échappement provoquent des erreurs et les polices anglaises codées en dur affichent des carrés. | **Détection des textes intégrés et création du paquet avec correction automatique à la compilation**. Analyse localement le code source, propose une révision par IA, échappe automatiquement les signes `%` isolés et remplace les polices des traductions. À l’exportation, utilise le SDK pour vérifier la compilation et tenter d’en corriger les erreurs. |
| **Une mise à jour du jeu réduit à néant la localisation**<br>Quand l’auteur publie une nouvelle version, il est difficile de transférer et d’aligner des dizaines de milliers de traductions existantes. | **Mettez à jour la version sur place en un clic**. Reprend les traductions si le texte d’origine correspond exactement, préremplit les phrases légèrement modifiées par correspondance approximative et produit un tableau de révision. En cas d’échec ou d’annulation, la version précédente est restaurée automatiquement. |
| **Traduire des milliers de lignes par lots est fastidieux et fermer la fenêtre interrompt tout**<br>Fermer l’interface arrête la tâche, personne n’est là pour profiter du tarif de nuit à moitié prix de l’API et il est difficile de déléguer le travail à un assistant IA. | **Trois interfaces avec service persistant, tâches planifiées et connexion MCP directe**. La zone de notification, la fenêtre et la WebUI s’appuient sur un service indépendant en arrière-plan. Vous pouvez programmer des lots au-delà de minuit et connecter Claude Code ou Cursor pour qu’ils pilotent directement l’outil. |

---

## Aperçu des fonctionnalités principales

À la création d’un projet, choisissez parmi 41 cibles de traduction, dont le chinois simplifié et le chinois traditionnel. Chaque projet a une cible fixe. Vous pouvez créer plusieurs traductions d’un même jeu depuis sa sauvegarde d’origine. La langue de l’interface peut suivre le système ou être définie manuellement. Les prompts chargent les règles correspondant à la langue de l’interface et à la cible du projet. Les anciens modèles personnalisés peuvent être vérifiés puis conservés lors de leur première utilisation.

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/bento-features-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/bento-features.png">
    <img src="../../.github/assets/bento-features.png" alt="Les cinq fonctionnalités principales en un coup d’œil" width="100%">
  </picture>
</div>

<br>

### Carte des embranchements de l’intrigue et carte des relations entre personnages (expérimentales)

En plus du processus principal de traduction et d’exportation, deux vues auxiliaires sont proposées pour les visual novels de grande taille.

- **Carte des embranchements de l’intrigue**. Analyse statiquement les scripts du jeu (options de menu, sauts, appels et reconstruction statique des sauts dynamiques) et résume chaque scène avec l’IA. Les fiches des scènes affichent des miniatures et un code couleur de progression (`vert=terminée` / `jaune=partielle` / `gris=non traduite`). Vous pouvez accéder aux fins, déplier automatiquement les chemins trouvés lors d’une recherche, filtrer par fichier et mettre à jour la carte de façon incrémentale.
- **Carte des relations entre personnages**. L’IA lit tous les dialogues pour inférer les factions et les relations. Vous pouvez filtrer par faction, afficher ou masquer les liens entre personnages présents dans les mêmes scènes et ajouter, supprimer ou modifier des relations manuellement. Les relations manuelles sont conservées lors d’un nouveau calcul par l’IA. Les fiches affichent les portraits tirés des illustrations des personnages et la liste de leurs relations.
- **Rendu par le moteur (expérimental)**. Par défaut, Pillow compose les miniatures et les illustrations de personnages. L’activation exécute le code du jeu. Réservez-la aux jeux de confiance. Le programme utilise alors le moteur Ren'Py du jeu pour rejouer et rendre les scènes dans un environnement isolé. Il prend en charge les véritables animations ATL, les illustrations à calques avec layeredimage et les CG.

> [!WARNING]
> **À propos des fonctions expérimentales**. La carte de l’intrigue combine l’analyse statique des scripts et des résumés par IA, et l’IA déduit les relations à partir des dialogues. **Ces fonctions n’ont pas été entièrement validées et leur fidélité à l’intrigue et aux relations réelles du jeu ne peut être garantie**. Elles servent à la consultation et n’affectent pas le processus principal de traduction et d’exportation.
> Le rendu par le moteur est particulièrement expérimental. Dans les jeux dont l’initialisation est très personnalisée, le rendu peut échouer ou être incomplet. Un échec est signalé explicitement, sans basculement silencieux. Vous pouvez couper l’option à tout moment pour revenir à la composition avec Pillow.

<details>
<summary><b>📋 Déployer la liste détaillée des fonctionnalités (gestion de projets, révision des traductions, modèles d’IA et diagnostic des tâches)</b></summary>

<br>

- **Gestion des projets**
  - La bibliothèque de projets de l’accueil permet d’ouvrir plusieurs projets à la fois. Chacun dispose d’un onglet indépendant. Pour voir deux projets côte à côte, faites glisser un onglet hors de la fenêtre.
  - Par défaut, les projets utilisent le modèle global. Vous pouvez choisir une autre configuration dans « Mode de traduction » au sein du projet. Si vous la supprimez, sélectionnez-en une autre avant tout nouvel envoi.
  - Faites glisser l’onglet du projet sur la barre d’onglets d’une autre fenêtre pour l’y déplacer. Une fenêtre secondaire se ferme automatiquement lorsque vous déplacez ou fermez son dernier onglet. Les brouillons locaux sont enregistrés automatiquement. Cliquez sur Enregistrer pour appliquer les modifications au projet.
  - Avant de mettre à jour, de renommer ou de supprimer un projet, enregistrez vos modifications et fermez son onglet.
  - Créez un projet en un clic depuis un dossier de jeu ou un zip, extrayez automatiquement les archives `.rpa` et décompilez les fichiers `.rpyc`. La décompilation avec `unrpyc` est nécessaire lorsqu’un fichier `.rpyc` n’a pas de source correspondante.
  - Détecte automatiquement le moteur Ren'Py 8.x ou 7.x et choisit la version exacte du SDK. Si elle manque, il la télécharge. Si elle est indisponible, il revient à une version de la même branche majeure et le signale dans le journal.
  - Détecte automatiquement une traduction vers la langue cible déjà fournie avec le jeu et propose des options pour éviter une double importation avec les modèles du SDK.
  - Exporte et importe des projets complets et permet de réutiliser les traductions entre projets de même langue cible par correspondance du texte source. Les conflits sont comparés entrée par entrée.
- **Traduction des noms et analyse des personnages**
  - Extrait automatiquement les définitions de personnages, y compris `DynamicCharacter` et les marqueurs de noms modifiables par le joueur.
  - Si le nom par défaut utilisé quand le champ reste vide est détecté, seul ce nom est traduit. Le jeu conserve les noms saisis par le joueur.
  - Un seul appel à l’IA traduit les noms et analyse la personnalité, la façon de parler et les pistes de traduction. Les dialogues trop longs sont découpés automatiquement et la taille des lots est calculée selon la fenêtre de contexte du modèle.
- **Traduction soignée et révision des chaînes et dialogues**
  - Recherche, filtres d’état (tous, non traduits, traduits ou en échec), pagination, tri et filtrage par personnage.
  - Affinez la traduction dans un éditeur multiligne, vérifiez le périmètre filtré dans l’aperçu et remplacez du texte par lots. Effacez en un clic plusieurs traductions sélectionnées ou une ligne pour les remettre à l’état non traduit.
  - Traduisez une entrée, les éléments cochés, la page actuelle, tout le texte non traduit, le filtre actuel ou des personnages donnés, entre autres périmètres. Confirmez avant de lancer et arrêtez à tout moment.
  - Changez en un clic entre trois modes de traduction (approfondi avec toutes les fonctionnalités, léger avec termes, noms et suggestions, exclusivement par lots) et ajustez cinq options de contexte.
  - Rédigez un guide de style ou faites-le générer par l’IA à partir d’un échantillon de dialogues. Ajoutez, supprimez ou modifiez les termes du glossaire dans l’interface, consultez leur source d’extraction et filtrez-les par mode d’ajout.
  - Lors de l’extraction des textes intégrés, vous pouvez suivre dans le code source les textes fixes transmis à l’interface pour affichage et les vérifier en contexte. Après confirmation, ils sont ajoutés à la table de traduction.
- **Exportation du jeu**
  - En un clic, remplit les traductions des dialogues et des chaînes, écrit les blocs `translate python` de remplacement des noms et injecte les polices de traduction, dont `font_replacement_map`, et un accès au choix de langue.
  - Traite automatiquement les pièges du formatage `%` de Ren'Py. Échappe les signes `%` isolés et conserve `strftime` et `%(name)s`.
  - Retire automatiquement les fichiers `.rpy` issus de la décompilation afin que le paquet exporté exécute le bytecode d’origine du jeu. Pour un ancien projet sans sauvegarde du bytecode d’origine, le paquet exporté contient le bytecode recompilé par le SDK. La page d’exportation et le journal de la tâche le signalent.
- **Configuration des modèles d’IA**
  - Prend en charge les interfaces compatibles OpenAI et des protocoles tels qu’Anthropic Messages (DeepSeek, GPT, Claude, OpenRouter, OpenCode Go, entre autres). Changez de configuration à tout moment avec effet immédiat, sans interrompre la tâche actuelle. Comprend la commande Tester la connexion.
  - Réglage du raisonnement à trois états (valeur par défaut, activé ou désactivé), compatible avec les paramètres thinking de même format de DeepSeek V4, GLM, Doubao et autres. Si la température est laissée vide, le paramètre n’est pas envoyé.
  - Pour OpenCode Go (`opencode.ai`), injecte automatiquement l’en-tête de session stable `x-opencode-session`.
  - Changez de thème dans la barre d’onglets. Les préférences regroupent la rubrique « À propos » et la recherche de mises à jour via GitHub Release, manuelle ou automatique et silencieuse au démarrage.
- **Système de tâches et diagnostic**
  - Ouvrez le centre des tâches depuis la barre latérale de l’accueil. Tâches longues persistantes en arrière-plan et journaux SSE en temps réel. Chaque projet dispose d’un panneau de tâches rétractable, d’une barre d’état et d’un indicateur d’activité. Après actualisation de l’interface ou redémarrage, la reconnexion et la relecture des événements sont automatiques.
  - Les tâches en arrière-plan continuent si vous revenez à l’accueil ou fermez l’onglet d’un projet.
  - Le journal sous la barre de progression indique l’heure de chaque étape, lot et résultat. L’application refuse toute nouvelle tâche ou modification courante incompatible avec une tâche en cours. Pendant que le modèle traduit, vous pouvez enregistrer vos traductions manuellement. Les opérations destructrices comme l’effacement en masse des traductions concernées sont alors bloquées. Réessayez une fois la tâche en cours terminée.
  - Vous pouvez planifier 15 types de tâches. La détection automatique des textes intégrés utilise uniquement des règles locales, sans appel au modèle ni demande de confirmation. La vérification porte uniquement sur la sauvegarde du jeu d’origine déjà associée au projet cible.
  - Les tâches interactives peuvent être suspendues en attendant une confirmation, notamment à la détection d’une traduction existante ou lors de la révision de texte intégré. La boîte de dialogue se rouvre automatiquement après actualisation.
  - Choisissez « Arrêter après ce lot » pour attendre les réponses déjà en cours et enregistrer les résultats valides, ou « Interrompre immédiatement » pour couper les requêtes en cours. La reprise depuis le centre des tâches traite uniquement les entrées inachevées du périmètre vérifiable de la tâche d’origine. Les requêtes déjà envoyées peuvent être facturées.
  - Si le flux de réponse est interrompu pendant la traduction par lot des dialogues ou de l’interface, l’application réessaie automatiquement. Chaque requête peut donner lieu à 3 tentatives au total et à plusieurs facturations. Si le délai d’attente de la première réponse ou de la suite expire, la tâche s’arrête.
  - Les statistiques d’utilisation présentent les tendances par modèle, type de jeton et projet. Elles prennent en charge les tarifs par plage horaire et le recalcul des coûts historiques. Les détails sont consultables dans le journal des requêtes. Le journal de l’application se filtre par mot-clé, niveau et module et est conservé 30 jours par défaut.
  - **Accueil → Paramètres → Statistiques d’utilisation → Quotas et budgets · Accès local uniquement** L’alerte budgétaire sert uniquement à vous avertir. Un budget strict bloque les requêtes si le solde est insuffisant, le tarif manque ou le plafond de facturation n’est pas vérifié.

</details>

---

## Localiser en chinois en cinq étapes

<div align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../.github/assets/workflow-pipeline-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="../../.github/assets/workflow-pipeline.png">
    <img src="../../.github/assets/workflow-pipeline.png" alt="Processus de localisation en chinois entièrement automatisé en cinq étapes" width="100%">
  </picture>
</div>

<br>

> [!TIP]
> Pour une visite détaillée de l’interface, le réglage des paramètres, la révision du texte intégré et la configuration du client MCP, consultez le [**Guide d’utilisation**](guide.md) complet et illustré.

---

## Démarrage rapide

### 1. Télécharger et installer

Rendez-vous sur la [**page Releases**](https://github.com/yschdxm/renpy-translator/releases) pour télécharger le programme d’installation ou la version portable pour votre système.

| Plateforme | Format recommandé | Description |
| :--- | :--- | :--- |
| **Windows** | `*-setup-*-windows.exe` / `*-portable.zip` | Le programme d’installation ne requiert aucun droit d’administrateur et inclut l’environnement de décompilation. La version portable est utilisable dès son extraction. |
| **macOS** | `*.dmg` | Paquet natif `.app` (architecture indiquée dans le paquet publié) |
| **Linux** | `.deb` / `.rpm` / `.AppImage` / `.tar.gz` | Disponible en `x86_64` et en `ARM64` |

### 2. Prise en main en trois étapes

Depuis l’accueil, vous pouvez gérer les projets, configurer les modèles et consulter les statistiques d’utilisation et les journaux de l’application.

1. **Lancez l’application**. Elle reste dans la zone de notification. Faites un clic droit pour choisir `Ouvrir l’interface`, `Ouvrir dans le navigateur` ou `Arrêter le service`. L’adresse par défaut de la WebUI est `http://localhost:7861`. **Préférences → Service réseau local** · Désactivé par défaut. Une fois activé, accédez au service via HTTPS.
   Par défaut, le service local essaie d’abord le port 7861 et le service réseau local le port 7862. Si le port préféré est occupé ou réservé par le système, le service choisit automatiquement un port libre et affiche l’adresse préférée et l’adresse utilisée. Les paramètres restent inchangés. Au prochain démarrage, le service essaiera de nouveau le port préféré en premier.
   Consultez l’adresse HTTPS actuelle dans les préférences du service réseau local. MCP utilise le port sur lequel le service local est à l’écoute. Si l’adresse change, copiez la nouvelle URL de MCP en un clic depuis les paramètres et mettez-la à jour dans vos clients externes.
2. **Configurez le modèle d’IA**. Dans « Configuration des modèles », ajoutez un fournisseur ou une interface personnalisée compatible avec OpenAI (DeepSeek, Claude, GPT, OpenRouter, OpenCode Go, entre autres). Vérifiez la fenêtre de contexte et la longueur maximale de sortie, cliquez sur « Tester la connexion », puis enregistrez et activez la configuration.
3. **Importez le jeu et commencez à traduire**. Dans « Gestion des projets », sélectionnez le dossier du jeu, déposez une archive `.zip` ou utilisez une sauvegarde du jeu d’origine et choisissez la langue cible. Le SDK Ren'Py correspondant est téléchargé si nécessaire lors de la création du projet. Vous pouvez aussi le télécharger à l’avance dans « Chemins ».

<details>
<summary><b>📁 Migration du dossier de données et dépendances de décompilation pour les jeux contenant uniquement des rpyc</b></summary>

<br>

#### Dossier de données
- **Version portable**. En l’absence de chemin personnalisé, si le dossier est accessible en écriture, les données sont stockées à côté de l’exécutable par défaut. Avant une mise à jour, vérifiez le chemin effectif, arrêtez le service et conservez une sauvegarde complète à part.
- **Version installée**. L’assistant Windows utilise par défaut `%LOCALAPPDATA%\renpy-translator`. Ce chemin peut être personnalisé dans l’assistant ou dans « Chemins → Dossier de données » dans l’application. Avant une migration depuis l’application, placez la sauvegarde hors des anciens et nouveaux dossiers de données et du dossier d’installation. En relançant le programme d’installation, celui-ci détecte la version existante et vous permet de **mettre à jour au même emplacement** en conservant le dossier de données ou d’effectuer une nouvelle installation. Vous pouvez choisir la langue d’installation. Par défaut, la première installation reprend la langue d’affichage de Windows ou, à défaut, l’anglais. Les mises à jour proposent le dernier choix et la désinstallation utilise la langue d’installation. Sous Windows, la désinstallation conserve les données par défaut. En mode interactif, vous pouvez confirmer la suppression des données de l’application dans le dossier indiqué, y compris les projets et les sauvegardes locales. La désinstallation silencieuse conserve toujours les données.

#### Dépendances de décompilation (uniquement pour les jeux avec rpyc et sans sources)
- Le programme d’installation Windows et le ZIP portable incluent `unrpyc` et `python-embed`. Ces composants sont utilisés uniquement lorsque des fichiers `.rpyc` dépourvus des sources correspondantes sont détectés.
- Dans l’environnement de développement ou sur une ancienne version portable de Windows dépourvue de composants, téléchargez le code source de [unrpyc v2.0.4](https://github.com/CensoredUsername/unrpyc/releases/tag/v2.0.4), extrayez-le et renommez le dossier en `tools/unrpyc/`. Dans l’environnement empaqueté, extrayez également [python-3.12-embed-amd64.zip](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) dans `tools/python-embed/`. Si ces composants manquent et que le jeu contient uniquement des rpyc, l’application explique comment les installer lors de la création du projet.

</details>

---

## Développement et architecture technique

Avant de contribuer, lisez le [guide de développement](../../CONTRIBUTING.md). Il couvre le lancement en environnement isolé, le rôle des dossiers, le [frontend et l’interface](../../contributing/ui.md), la [matrice de tests](../../contributing/testing.md) et les [commits et publications](../../contributing/delivery.md).

**Technologies**. Backend `FastAPI + SSE + SQLite (Python 3.12)`, frontend `Vue 3 + TypeScript + Naive UI + Pinia` et trois interfaces, zone de notification, fenêtre de bureau et WebUI dans le navigateur, avec `pywebview + pystray`.

<details>
<summary><b>🛠️ Exécution depuis les sources et tests</b></summary>

<br>

```bash
git clone https://github.com/yschdxm/renpy-translator.git
cd renpy-translator
uv sync
cd web && npm ci && npm run build && cd ..
uv run python run.py
```

**Modes d’exécution** (la WebUI utilise `http://localhost:7861` par défaut, modifiable via la variable d’environnement `PORT`. Après modification du frontend, revenez dans `web/` et exécutez de nouveau `npm run build`).

```bash
uv run python run.py              # Mode zone de notification (par défaut, ouvre automatiquement l’interface et fournit une console de journaux en développement)
uv run python run.py --mode gui   # Fenêtre de bureau uniquement (sa fermeture arrête l’interface, tandis que le service reste en arrière-plan)
uv run python run.py --mode web   # Ouverture du navigateur uniquement
uv run python run.py --mode server # Service au premier plan (pour le débogage)
uv run python run.py --mode stop  # Arrêt du service en arrière-plan
```

**Exécuter les tests**

```bash
uv run --locked python -m pytest -q
npm --prefix web run test:coverage
npm --prefix web run build
uv run --locked python scripts/smoke.py --layout
```

</details>

<details>
<summary><b>📦 Empaquetage multiplateforme et publication par CI</b></summary>

<br>

PyInstaller ne prend pas en charge la compilation croisée. GitHub Actions (`.github/workflows/build.yml`) lance automatiquement les builds selon la matrice de plateformes à l’envoi d’un tag `v*` ou au déclenchement manuel.

```text
renpy-translator-setup-<ver>-windows.exe          Programme d’installation Windows (Inno Setup)
renpy-translator-<ver>-windows-portable.zip       Windows sans installation
renpy-translator-<ver>-macos.dmg                  macOS (paquet .app, avec architecture indiquée dans le paquet publié)
renpy-translator-<ver>-linux-amd64.deb            Debian / Ubuntu（x86_64）
renpy-translator-<ver>-linux-arm64.deb            Debian / Ubuntu（ARM64）
renpy-translator-<ver>-linux-amd64.rpm            Fedora / RHEL / openSUSE（x86_64）
renpy-translator-<ver>-linux-arm64.rpm            Fedora / RHEL / openSUSE（ARM64）
renpy-translator-<ver>-linux-x86_64.AppImage      Linux universel sans installation (x86_64)
renpy-translator-<ver>-linux-aarch64.AppImage     Linux universel sans installation (ARM64)
renpy-translator-<ver>-linux-amd64.tar.gz         Linux portable (x86_64)
renpy-translator-<ver>-linux-arm64.tar.gz         Linux portable (ARM64)
```

> Le numéro de version est extrait automatiquement du tag (par exemple, l’envoi de `v0.3.0` donne `0.3.0`). Les builds de test déclenchés manuellement utilisent `dev` comme valeur provisoire.

**Build local (Windows)**

Préparez `staging/tools/unrpyc` et `staging/tools/python-embed` dans un espace de build propre. Évitez l’empaquetage depuis un dossier portable contenant déjà des projets, des configurations ou des journaux d’utilisateur. Générez d’abord le programme d’installation, puis ajoutez les composants d’analyse au ZIP portable. Consultez le [workflow de build](../../.github/workflows/build.yml) pour les dépendances complètes et les étapes multiplateformes.

```powershell
npm --prefix web run build
uv run --locked python installer/make_icon.py
uv run --locked python -m PyInstaller renpy-translator.spec
ISCC.exe installer\renpy-translator.iss
Copy-Item -LiteralPath staging\tools -Destination dist\renpy-translator\tools -Recurse -ErrorAction Stop
Compress-Archive -Path dist\renpy-translator -DestinationPath dist\renpy-translator-dev-windows-portable.zip
uv run --locked python scripts/smoke.py --portable-zip dist/renpy-translator-dev-windows-portable.zip --layout
```

**Dépendances de la fenêtre de bureau sous Linux**. `python3-gi gir1.2-webkit2-4.1 gir1.2-appindicator3-0.1` (les paquets `.deb` et `.rpm` les déclarent pour leur installation automatique. En leur absence, vous pouvez utiliser le service au premier plan et le navigateur).

</details>

<details>
<summary><b>🏗️ Principes de conception, arborescence du projet et schéma des tables</b></summary>

<br>

#### Principes de conception
- **Séparation du frontend et du backend** · FastAPI REST + SSE. Chaque fenêtre affiche la progression et les réponses du modèle en temps réel via une seule connexion SSE. La reconnexion récupère les événements enregistrés sans renvoyer les requêtes au modèle.
- **Persistance dans la zone de notification**. Le service, la fenêtre de bureau et le navigateur sont des processus indépendants. Les tâches en arrière-plan continuent même après fermeture de toutes les interfaces.
- **Persistance des tâches**. Les tâches et les flux d’événements sont enregistrés dans `data/app.db` et relus automatiquement à la reconnexion après actualisation. Les tâches incompatibles ne peuvent pas s’exécuter en même temps. Les états d’annulation sont normalisés pour éviter que `cancelled` soit marqué à tort comme `failed`.
- **Isolation SQLite**. Chaque projet a son propre `project.db`. Le mode WAL et un verrou réentrant par instance sérialisent les lectures et écritures concurrentes. Les traductions sont enregistrées une par une.
- **Diagnostic des erreurs**. L’interface signale les erreurs et le journal de l’application enregistre le contexte avec les données sensibles masquées. Un paquet de diagnostic peut être exporté à la demande.
- **Résolution de la racine des données**. Priorités de `rt_home`: `RT_HOME` → pointeur de la plateforme → pointeur à côté du programme → dossier portable accessible en écriture ou dossier de données de la plateforme.

#### Structure du projet

```text
renpy-translator/
├── run.py                     # Point d’entrée commun (tray/gui/web/server/stop)
├── renpy-translator.spec      # Configuration de l’empaquetage PyInstaller (avec des commentaires sur la liste de chargement différé)
├── installer/                 # Script Inno, spec RPM, desktop et génération des icônes
├── .github/workflows/         # Build CI multiplateforme (les tests de fumée incluent un contrôle health/deep des dépendances chargées à la demande)
├── tests/                     # Tests pytest (correction à l’exportation, relances par lots et vérifications préalables à la migration)
├── server/                    # Backend FastAPI
│   ├── app.py / state.py / appdb.py / deps.py / errors.py / version.py
│   ├── jobs/                  # Historique, progression, confirmations, annulation et exclusion mutuelle
│   ├── mcp_service/           # Couche d’intégration MCP (Streamable HTTP @ /mcp avec sélection d’outils ou jeu complet)
│   └── api/                   # Routes REST (session/projects/texts/names/embedded/export/configs/graph/scheduled/mcp/jobs/logs/system)
├── web/                       # Frontend Vue 3 + Vite + TS + Naive UI
│   └── src/{api,stores,pages,components,composables}/
├── src/                       # Noyau de logique pure, indépendant de l’interface
│   ├── db/                    # Base de données des projets (tables de base et dépôts pour les contenus, les personnages, les termes, les textes intégrés, les mises à jour, les cartes, etc.)
│   ├── database.py            # Façade du paquet db (from db import ProjectDatabase)
│   ├── translator.py          # Façade de traduction par IA (lots, entrées individuelles, noms et analyses)
│   ├── llm_client.py          # Client compatible OpenAI (relances et classement des erreurs)
│   ├── prompts.py / prompt_data.py   # Modèles de prompts et données statiques de référence
│   ├── token_budget.py        # Calcul unifié du budget de jetons (lots, contexte et plafond de sortie)
│   ├── translation_service.py # Orchestration de la traduction (constitution des lots, contexte et enregistrement en base)
│   ├── renpy_parser.py / rpa_extractor.py / rpyc_decompiler.py / tl_parser.py
│   ├── flow_parser.py         # Analyse statique du déroulement de l’intrigue (branches, scènes et reconstruction des sauts dynamiques, expérimentale)
│   ├── scene_builder.py / scene_composer.py   # Construction de la carte de l’intrigue et composition des miniatures de scènes avec Pillow
│   ├── render_sandbox.py      # Environnement isolé pour le rendu par le moteur Ren'Py (particulièrement expérimental)
│   ├── ai_screener.py         # Révision des textes intégrés par IA
│   ├── source_tree.py         # Cache de l’arborescence des sources (réutilisation des entrées-sorties entre présélection et évaluation détaillée)
│   ├── embedded_strings.py    # Extraction et marquage des textes intégrés
│   ├── rt_home.py             # Résolution de la racine des données
│   ├── proc_registry.py       # Registre des sous-processus (arrêt de tout l’arbre des processus à la sortie pour éviter les processus orphelins)
│   ├── services/              # Couche de services métier (création des projets, mise à jour, exportation, noms, textes intégrés, carte de l’intrigue et des relations, avec orchestration commune dans game_pipeline)
│   └── project_manager.py / config_manager.py / logger.py / sdk_manager.py
└── data/  projects/  config/  fonts/  logs/  exports/  tools/  backups/   # Données utilisateur (hors contrôle de version)
```

#### Schéma des tables de la base de données

| Table | Description |
| :--- | :--- |
| `project_meta` | Métadonnées du projet (paires clé-valeur) |
| `dialogues` | Traductions des dialogues (avec leur label de rattachement) |
| `ui_texts` | Traductions des chaînes de l’interface |
| `characters` | Informations sur les personnages (noms, profils et nombre de répliques, avec `id` comme clé primaire) |
| `glossary` | Glossaire |
| `embedded_candidates` | Textes intégrés candidats (évaluations de l’IA persistées) |
| `story_nodes` / `story_edges` | Nœuds de scènes et liens de saut de la carte de l’intrigue (expérimental) |
| `story_scenes` / `story_scene_edges` | Fiches de scènes, miniatures candidates et leurs rattachements (expérimental) |
| `char_relations` / `char_avatars` | Relations et portraits des personnages (expérimental) |
| `data/app.db: jobs / job_events / settings` | Tâches, flux d’événements et paramètres globaux |
| `data/app.db: scheduled_tasks / api_log_entries / api_usage_daily` | Tâches planifiées, traces des appels LLM et utilisation quotidienne |

</details>

---

## Remerciements, licences et déclaration de conformité

Ce projet est publié sous **licence MIT** (voir [LICENSE](../../LICENSE)). Merci tout particulièrement aux projets open source suivants.

- **[Ren'Py](https://github.com/renpy/renpy)** ([site officiel](https://www.renpy.org/)). L’outil utilise son SDK pour générer les modèles de traduction et son moteur pour exécuter les jeux exportés. Le projet est principalement sous licence MIT et inclut des composants LGPL. Les droits d’auteur appartiennent à Tom Rothamel et aux contributeurs. L’outil ne distribue pas le SDK et guide les utilisateurs pour le télécharger depuis le site officiel.
- **[unrpyc](https://github.com/CensoredUsername/unrpyc)**. Décompilateur `.rpyc` (licence MIT, Copyright © 2012-2024 Yuri K. Schlesner, CensoredUsername, Jackmcbarn). Le paquet de distribution inclut le texte complet de la licence dans `tools/unrpyc/LICENSE`.
- **Python Embeddable Package** (licence PSF, `tools/python-embed/LICENSE.txt`). Fourni uniquement dans les paquets Windows pour les sous-processus de décompilation en environnement empaqueté.

> [!CAUTION]
> **Veuillez vérifier les conditions suivantes avant utilisation**
> 1. Cet outil est réservé à **l’apprentissage, à la recherche et à l’usage personnel**. Traduisez uniquement les jeux sur lesquels vous détenez des droits légitimes ou pour lesquels l’auteur original vous a donné son autorisation expresse. Abstenez-vous de toute distribution portant atteinte aux droits et de tout usage commercial.
> 2. Il est conseillé de sauvegarder les fichiers d’origine du jeu avant toute traduction ou mise à jour de version.
> 3. En utilisant cet outil, vous déclarez avoir lu et accepté l’intégralité de la déclaration de non-responsabilité ci-dessous et assumez les responsabilités juridiques et d’utilisation correspondantes.

<details>
<summary><b>📜 Déployer la déclaration complète de non-responsabilité (9 clauses juridiques intégrales)</b></summary>

<br>

#### 1. Objet de l’outil
Cet outil (Outil de traduction de jeux Ren'Py) est destiné uniquement à **l’apprentissage, à la recherche et à l’usage personnel**. Il est conçu pour aider les utilisateurs à traduire des jeux **sur lesquels ils détiennent des droits légitimes** ou **pour lesquels ils ont obtenu l’autorisation expresse de l’auteur original**.

#### 2. Responsabilités des utilisateurs
Les utilisateurs de l’outil doivent se conformer aux obligations suivantes.
- **Respecter les lois et règlements locaux**. Assurez-vous que votre usage est conforme aux lois et règlements en vigueur dans votre pays ou région.
- **Respecter la propriété intellectuelle**. Traduisez uniquement les jeux sur lesquels vous détenez des droits légitimes ou pour lesquels vous avez obtenu une autorisation.
- **Obtenir une autorisation légale**. Avant de traduire un jeu, assurez-vous d’avoir obtenu l’autorisation expresse de l’auteur original ou du titulaire des droits.
- **Assumer la responsabilité de l’usage**. L’utilisateur assume l’entière responsabilité de toutes les conséquences liées à l’usage de l’outil.

#### 3. Conformité juridique
Les dispositions suivantes varient selon les pays et régions.
- **Droit d’auteur**. Le droit de traduction relève du droit d’auteur. Une traduction non autorisée peut constituer une atteinte à ces droits.
- **Réglementation des contenus**. Chaque pays fixe des règles différentes pour la diffusion de contenus numériques.
- **Droit d’auteur numérique**. Des lois comme le DMCA prévoient des dispositions propres aux contenus numériques.
- **Contrôle des exportations**. Certains contenus peuvent être soumis à des restrictions d’exportation.

**Il incombe à l’utilisateur de connaître et de respecter les lois et règlements de sa région.**

#### 4. Exonération de responsabilité du développeur
Le développeur de cet outil
- **Ne produit, ne stocke et ne diffuse** aucun contenu de jeu.
- **N’encourage ni ne soutient aucune forme d’atteinte aux droits.**
- **N’assume aucune responsabilité juridique pour l’usage de l’outil par les utilisateurs.**
- **N’est responsable d’aucune perte directe ou indirecte liée à l’utilisation de l’outil.**
- **Se réserve le droit de modifier, de mettre à jour ou de retirer l’outil à tout moment.**

#### 5. Mention relative aux droits d’auteur
- Les droits d’auteur sur le moteur Ren'Py appartiennent à [Tom Rothamel](https://www.renpy.org/).
- Cet outil aide uniquement à la traduction et ne détient aucun droit d’auteur sur les jeux.
- Les droits d’auteur des jeux traduits appartiennent à leurs auteurs originaux.
- Les utilisateurs doivent respecter la propriété intellectuelle et le travail des auteurs originaux.

#### 6. Usages interdits
Il est strictement interdit d’utiliser l’outil pour les activités suivantes.
- Traduire sans autorisation des œuvres protégées par le droit d’auteur
- Distribuer des traductions non autorisées
- Porter atteinte aux droits de propriété intellectuelle d’autrui
- Diffuser des contenus illégaux
- Commettre tout acte illégal

#### 7. Exclusion de responsabilité
**L’outil est fourni « en l’état », sans garantie expresse ni implicite. Le développeur ne saurait en aucun cas être tenu responsable de ce qui suit.**
- Dommages directs, indirects, accessoires, spéciaux, punitifs ou consécutifs
- Conséquences de toute violation du droit local
- Réclamations découlant d’une atteinte au droit d’auteur

#### 8. Acceptation par l’utilisation
En utilisant l’outil, vous déclarez ce qui suit.
- Vous avez lu, compris et accepté toutes les clauses de cette déclaration.
- Vous confirmez que votre région autorise l’utilisation de l’outil.
- Vous vous engagez à respecter toutes les lois et tous les règlements applicables.

#### 9. Droit applicable
L’interprétation et l’application de cette déclaration sont régies par la législation du ressort du développeur. Tout différend doit être réglé à l’amiable.

*Dernier rappel. Respectez le travail des développeurs de jeux et soutenez les exemplaires légitimes. Respectez les lois locales et la propriété intellectuelle. Cet outil est réservé à l’apprentissage et à la recherche. Ne l’utilisez pas à des fins commerciales.*

</details>

---

## 💝 Soutenir le développement

L’outil est gratuit et open source. Les modèles tiers peuvent entraîner des frais. S’il vous a fait gagner beaucoup de temps en localisant des jeux en chinois, laissez une **Star** ou offrez un café à l’auteur via l’une des options ci-dessous. Chaque soutien contribue aux prochaines fonctionnalités et corrections.

<div align="center">

<a href="https://whale-star.whale-star.workers.dev/">
  <img src="https://whale-star.whale-star.workers.dev/?repo=yschdxm/renpy-translator" alt="Laissez une Star !" width="660">
</a>

<sub>🐳 L’image de soutien provient de <a href="https://github.com/yschdxm/whale-star"><strong>whale-star</strong></a>, le service d’illustrations README de Whale Star dont le niveau monte automatiquement avec le nombre d’étoiles GitHub. Ajoutez-en une à votre propre dépôt !</sub>

<br><br>

<a href="https://ifdian.net/a/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/sponsors.svg" alt="♥ Afdian"></a>
<br>
<a href="https://www.patreon.com/c/yschdxm"><img width="660" src="https://raw.githubusercontent.com/yschdxm/renpy-translator/sponsors/patreon.svg" alt="Patreon"></a>

<br>

<a href="https://ifdian.net/a/yschdxm"><img width="200" src="https://pic1.afdiancdn.com/static/img/welcome/button-sponsorme.png" alt="Soutenez-moi sur Afdian"></a>
<a href="https://www.patreon.com/c/yschdxm"><img width="200" src="https://img.shields.io/badge/Patreon-FF424D?style=for-the-badge&logo=patreon&logoColor=white" alt="Patreon"></a>

<br>

| Alipay | WeChat Pay |
| :---: | :---: |
| <img src="../../.github/assets/alipay.png" alt="Code de paiement Alipay" height="320"> | <img src="../../.github/assets/wechat-pay.png" alt="Code de paiement WeChat Pay" height="320"> |

</div>
