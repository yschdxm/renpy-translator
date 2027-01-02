# Outil de traduction pour Ren'Py · Guide d’utilisation

[README](README.md) · [简体中文](../使用说明.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases)

**Importation**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

Le ZIP peut contenir des dossiers, un autre ZIP du jeu ou un APK avec ses fichiers RPA. Vous pouvez aussi sélectionner les RPA séparés avec le paquet principal. Si plusieurs jeux ou plateformes sont détectés, décompressez le ZIP externe et choisissez une seule édition.

Paquet d’origine de même version pour la plateforme cible (facultatif) · ZIP / APK / XAPK / APKS

**Exportation**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Expérimental)

Avec l’outil de traduction pour Ren'Py, importez un dossier de jeu ou un fichier ZIP dans un projet local, relisez les traductions, puis exportez une copie du jeu à tester.

Importez uniquement des jeux auxquels vous faites confiance et que vous êtes autorisé à traiter. Les requêtes au modèle peuvent contenir du texte source, des traductions et du contexte, et entraîner des frais. Commencez par traduire un court extrait.

**Première utilisation.** Choisissez la langue de l’application dans « Préférences » et testez la connexion dans « Configuration des modèles ». Le « ? » à côté du titre de la page ouvre le chapitre correspondant. Les captures servent à repérer les commandes. Les libellés affichés dans l’application font référence.

Configuration des modèles → Nouveau projet → Noms et personnages → Chaînes de l’interface → Dialogues → Configuration des polices → Exportation du jeu

**Autres langues · Languages**

[English](../en/guide.md) · [繁體中文](../zh-Hant/guide.md) · [日本語](../ja/guide.md) · [한국어](../ko/guide.md) · [Español](../es/guide.md) · [Français](guide.md) · [Deutsch](../de/guide.md) · [Italiano](../it/guide.md) · [Português](../pt/guide.md) · [Nederlands](../nl/guide.md)

[Svenska](../sv/guide.md) · [Dansk](../da/guide.md) · [Norsk](../no/guide.md) · [Suomi](../fi/guide.md) · [Polski](../pl/guide.md) · [Čeština](../cs/guide.md) · [Română](../ro/guide.md) · [Magyar](../hu/guide.md) · [Türkçe](../tr/guide.md) · [Ελληνικά](../el/guide.md)

[Русский](../ru/guide.md) · [Українська](../uk/guide.md) · [Български](../bg/guide.md) · [Српски](../sr/guide.md) · [العربية](../ar/guide.md) · [فارسی](../fa/guide.md) · [עברית](../he/guide.md) · [اردو](../ur/guide.md) · [हिन्दी](../hi/guide.md) · [বাংলা](../bn/guide.md)

[मराठी](../mr/guide.md) · [தமிழ்](../ta/guide.md) · [తెలుగు](../te/guide.md) · [Tiếng Việt](../vi/guide.md) · [Bahasa Indonesia](../id/guide.md) · [Bahasa Melayu](../ms/guide.md) · [Filipino](../fil/guide.md) · [ไทย](../th/guide.md) · [ខ្មែរ](../km/guide.md) · [မြန်မာ](../my/guide.md)

## 1. Configuration des modèles

Accueil → Paramètres → Configuration des modèles

![Configuration des modèles](../screenshots/07-settings.png)

Choisissez un fournisseur ou configurez un point d’accès compatible de votre choix. Saisissez la clé et l’ID du modèle, puis vérifiez la fenêtre de contexte et la longueur maximale de sortie. Testez la connexion, enregistrez la configuration et activez-la.

Cliquez sur « Récupérer la liste des modèles » pour lire en ligne les modèles accessibles à votre compte et les ajouter à la liste déroulante. Cette opération lit uniquement le catalogue des modèles et ne transmet aucun texte à traduire. Pour les plateformes proposant de nombreux modèles, comme SiliconFlow ou OpenRouter, récupérez la liste en ligne avant de choisir. Avec « Point d’accès compatible OpenAI personnalisé », saisissez manuellement l’URL de base et l’ID du modèle pour conserver la compatibilité avec une passerelle particulière.

- **Fenêtre de contexte.** Capacité totale réelle du service ou du modèle chargé en local. 1 K = 1 024 Tokens et 1 M = 1 048 576 Tokens. Pour un modèle local, indiquez la valeur effectivement chargée.
- **Longueur maximale de sortie.** Nombre maximal de Tokens générés par requête, y compris le raisonnement si le fournisseur le déduit de ce quota. Cette limite sert à fixer le plafond de génération et les contraintes de taille dynamique des lots.
- Le contenu du raisonnement est compris dans la longueur maximale de sortie. Toutes les fonctions de traduction et de révision utilisent ce même réglage.

Les paramètres avancés permettent de régler la température et le mode de raisonnement. La mise en cache explicite est désactivée par défaut et n’est disponible que pour certaines combinaisons de point d’accès et de modèle. L’écriture ou le stockage dans le cache peuvent être facturés.

Après un changement de fournisseur ou de modèle, vérifiez de nouveau les limites et les tarifs. Les anciennes fenêtres de contexte exprimées en K sont converties en Tokens. Une ancienne valeur de 1000, qui représentait une limite de sortie non renseignée, devient vide après la mise à niveau. Saisissez la limite réelle. La nouvelle configuration permet de définir explicitement 1000.

La configuration active s’applique à tous les projets. Le SDK et le dossier de données sont décrits au chapitre 2, la connexion MCP au chapitre 16 et les statistiques d’utilisation au chapitre 19.

## 2. Chemins

![Chemins](../screenshots/11-paths.png)

### Ren'Py SDK

À la création, à la mise à jour et à l’exportation d’un projet, l’application recherche le SDK correspondant exactement à la version du moteur du jeu. Une version exacte manquante est téléchargée automatiquement. Si elle ne peut pas être obtenue, l’application utilise la dernière version de la même branche majeure et le signale dans le journal de la tâche. Les SDK sont installés dans `tools/` sous le dossier de données.

### Dossier de données

Ce dossier contient les projets, la configuration, les journaux et les fichiers exportés, entre autres. Avant de le déplacer, attendez la fin des tâches, conservez une copie complète à part et sélectionnez un dossier vide. Laissez le service en cours d’exécution pendant la migration. Changer l’emplacement des sauvegardes externes du jeu d’origine ne déplace pas les anciennes sauvegardes.

Avant de mettre le logiciel à niveau, exportez un paquet de projet, arrêtez le service en arrière-plan, puis copiez l’intégralité du dossier de données. Conservez une sauvegarde séparée des fichiers du jeu. Pour revenir en arrière, ouvrez la copie d’avant la mise à niveau avec l’ancienne version et conservez à part les traductions créées dans la version récente.

> Avant la migration, conservez une sauvegarde complète hors de l’ancien et du nouveau dossier et prévoyez assez d’espace pour l’ensemble des données. L’application copie et vérifie les fichiers avant de changer de dossier, puis supprime uniquement les anciens fichiers identiques. Une mise à jour du logiciel ne nécessite pas de déplacement manuel.

## 3. Gestion des projets

![Gestion des projets](../screenshots/01-projects.png)

Avant de réparer ou de mettre à jour un projet, enregistrez vos modifications et fermez ses onglets dans toutes les fenêtres.

Depuis l’accueil, vous pouvez gérer les projets, configurer les modèles et consulter les statistiques d’utilisation et les journaux de l’application. La bibliothèque de projets de l’accueil permet d’ouvrir plusieurs projets à la fois. Chacun dispose d’un onglet indépendant.

Pour voir deux projets côte à côte, faites glisser un onglet hors de la fenêtre. Si la nouvelle fenêtre ne s’ouvre pas, l’onglet d’origine reste ouvert. L’onglet suit le pointeur pendant le déplacement.

Par défaut, les projets utilisent le modèle global. Vous pouvez choisir une autre configuration dans « Mode de traduction » au sein du projet. Si vous la supprimez, sélectionnez-en une autre avant tout nouvel envoi.

Faites glisser l’onglet du projet sur la barre d’onglets d’une autre fenêtre pour l’y déplacer. Une fenêtre secondaire se ferme automatiquement lorsque vous déplacez ou fermez son dernier onglet. Les brouillons locaux sont enregistrés automatiquement. Cliquez sur Enregistrer pour appliquer les modifications au projet. Dans la bibliothèque, choisissez Brouillon · Exporter pour récupérer les brouillons locaux, y compris ceux conservés à la suppression d’un projet. Sur le réseau local, ils restent uniquement dans la session en cours du navigateur.

Le paquet de projet conserve le travail de traduction. La sauvegarde du jeu d’origine sert aux réparations ou à la création d’un nouveau projet. Le jeu exporté sert aux essais. Ces trois éléments ont des usages distincts et ne sont pas interchangeables.

### Nouveau projet

![Nouveau projet](../screenshots/08-new-project.png)

À la création du projet, choisissez l’une des 41 langues cibles. Par défaut, la langue cible suit celle de l’interface. Vous pouvez aussi la définir dans les préférences. Pour traduire dans une autre langue, créez un nouveau projet à partir du jeu d’origine.

Sélectionnez la racine du jeu d’origine contenant le sous-dossier `game/`, un ZIP ou une sauvegarde du jeu d’origine. Les paquets de projet existants peuvent être importés dans la bibliothèque. À la création, l’application extrait les archives `.rpa` selon les besoins, appelle unrpyc pour les fichiers `.rpyc` sans source, puis utilise le SDK Ren'Py pour générer les modèles de traduction et les importer dans SQLite. Les versions publiées pour Windows incluent les composants de décompilation.

Si une traduction existante est détectée lors de la création ou de la mise à jour d’un projet en arrière-plan, une fenêtre de confirmation s’ouvre à nouveau.

À la création ou à la mise à jour d’un projet, l’application reconnaît les alias courants des 41 langues cibles. Par exemple, `chinese` et `schinese` désignent le chinois simplifié. Pour une seule traduction cible clairement identifiée, « Traductions existantes détectées » propose **Importer les traductions existantes**, **Supprimer la traduction et retraduire** ou **Annuler**.

S’il y en a plusieurs, consultez l’aperçu, cochez celles à importer et cliquez sur **Importer les traductions sélectionnées**. Pour une variante régionale ou un identifiant inconnu, confirmez d’abord que la traduction correspond à la langue cible actuelle. Si aucune traduction ne correspond clairement, choisissez **Ignorer l’importation**. En l’absence de commentaires contenant le texte source, l’application récupère les traductions des répliques identifiables à l’aide des modèles du jeu.

La suppression exige que le dossier soit clairement attribué à la traduction cible. Elle retire uniquement cette traduction de la copie du jeu et régénère les modèles. Le jeu original, les autres langues et les traductions manuelles du projet restent intacts. Aucune requête payante n’est lancée automatiquement.

Corriger la langue de détection du texte source ne change pas la cible de la traduction. Les mises à jour de version, les réparations et l’importation de paquets conservent la cible du projet. L’importation entre projets nécessite la même langue cible. Le chinois simplifié et le chinois traditionnel ne permettent pas une importation directe de l’un vers l’autre. Si un ancien projet contient une couche de traduction non reconnue, sauvegardez-le, puis vérifiez la langue des traductions existantes dans le panneau des langues du projet. Une confirmation ne convertit pas les traductions existantes.

### Sauvegardes du jeu

« Sauvegardes du jeu » conserve les fichiers originaux du jeu avant leur traitement. « Exporter le paquet du projet » enregistre le projet de traduction. La sauvegarde du jeu d’origine n’est pas incluse dans le paquet de projet.

La sauvegarde peut être activée séparément à la création et à la mise à jour. Elle utilise un ZIP sans compression et occupe environ la taille du jeu d’origine. Un ZIP téléversé nécessite aussi de l’espace temporaire pour son extraction. L’emplacement par défaut est `backups/originals` sous le dossier de données. Vous pouvez choisir un dossier externe, sans déplacer les anciennes sauvegardes.

Une archive identique n’est conservée qu’une fois. Si la création ou la mise à jour est inachevée, les sauvegardes terminées sont disponibles dans « Non associé ».

- Pour un ancien projet, cliquez sur « Ajouter une sauvegarde au projet », sélectionnez le projet et fournissez le dossier ou le ZIP du jeu d’origine de la même version.
- « Réparer le projet » sélectionne en priorité la sauvegarde associée et vérifie son SHA-256 avant de l’utiliser. « Créer un projet depuis la sauvegarde » est également disponible. La vérification et l’extraction de la sauvegarde affichent le volume traité et le volume total.
- La suppression d’un projet conserve la sauvegarde du jeu d’origine. Les deux versions historiques les plus récentes sont conservées par défaut et les plus anciennes sont signalées comme « Historique nettoyable ». Avant de les nettoyer, vérifiez tous les projets associés, cochez les sauvegardes et confirmez. Supprimer une sauvegarde du jeu d’origine ne supprime pas les traductions.
- Si la vérification de la sauvegarde échoue, fournissez de nouveau le jeu d’origine. Si la source contient des liens symboliques ou des jonctions de répertoires, conservez vous-même les originaux et désactivez la sauvegarde pour cette opération.

### Gestion des projets

Les tâches en arrière-plan continuent si vous revenez à l’accueil ou fermez l’onglet d’un projet. Avant de mettre à jour, de renommer ou de supprimer un projet, enregistrez vos modifications et fermez son onglet.

| Bouton | Description |
|---|---|
| Ouvrir | Ouvre le projet dans son propre onglet ou active son onglet s’il est déjà ouvert |
| Renommer | Modifie le nom du projet sans changer sa langue cible. |
| Mettre à jour la version | Met le projet à niveau sur place lorsqu’une nouvelle version du jeu est disponible. Voir le chapitre 12. |
| Réparer le projet | Actualise un ancien projet après une mise à niveau du logiciel avec le jeu d’origine, en conservant les traductions existantes. |
| Exporter | Exporte le paquet de projet pour une sauvegarde ou une migration. Il peut être ouvert sur un autre ordinateur avec « Importer un projet ». |
| Supprimer | Supprime les données du projet sans modifier le jeu d’origine. |

## 4. Noms et personnages

![Noms et personnages](../screenshots/02-names.png)

La traduction des noms et l’analyse des personnages utilisent les termes du projet tirés des dialogues et de l’interface. Seule la référence intégrée des chaînes de l’interface est exclue.

L’analyse des noms et des personnages peut être complétée progressivement. Il n’est pas nécessaire de traiter tous les personnages avant de traduire. Définir d’abord les noms traduits des personnages principaux réduit les incohérences.

- **Traiter les personnages par lots.** Cochez les personnages à traiter, cliquez sur « Traduire la sélection (nombre) » en haut, puis choisissez de traduire et analyser, de traduire les noms seuls ou d’analyser seulement. La case d’en-tête agit uniquement sur la page courante. Le menu voisin permet de sélectionner tous les résultats du filtre. Les personnages sans nom affiché ne peuvent pas être cochés. La sélection est conservée entre les pages et effacée quand vous modifiez la recherche ou les filtres. Cliquez sur « Annuler la sélection » ou appuyez sur Échap pour rétablir le menu de traitement de l’ensemble. Les opérations par lot complètent uniquement les champs vides. Les noms traduits, les réglages de conservation des noms originaux et les profils existants sont préservés.
- **Effacer les noms traduits.** Supprime les noms traduits des personnages sélectionnés, y compris ceux saisis à la main. Les réglages de conservation des noms originaux, les analyses et les traductions de dialogues existantes restent inchangés.
- **Effacer l’analyse.** Supprime les profils d’analyse des personnages sélectionnés. Les noms traduits et les traductions de dialogues existantes restent inchangés.


Pour un groupe de personnages de même nom, sélectionnez tous ses membres avant d’effacer les noms traduits.

**Note possible**　Filtrez les noms enregistrés pour repérer les explications de variables. Les nouveaux noms signalés ne sont ni enregistrés ni retraduits automatiquement.

**Vérification des traductions**　Dans « Noms et personnages », « Chaînes de l’interface » et « Dialogues », la vérification porte uniquement sur les entrées traduites. La « Vue d’ensemble » indique le nombre d’entrées à revoir. Modifiez la traduction et enregistrez-la. Vous pouvez ignorer les avertissements et les messages informatifs, mais pas les erreurs. Toute modification de l’original ou de la traduction relance la vérification. Sélectionnez les entrées et confirmez « Retraduire avec l’IA ». Seul un brouillon est généré. Des frais peuvent s’appliquer. Un dernier contrôle de sécurité a lieu avant l’export.

### Conserver les noms originaux

Les noms traduits déjà renseignés restent enregistrés. Les dialogues et les chaînes de l’interface associés suivent le réglage. Dans un ancien projet, les associations peuvent être confirmées dans « Révision des associations de noms ».

Les dialogues et les chaînes d’interface nouvellement traduits sont associés aux noms de personnages clairement identifiables. Modifier un nom traduit ou changer le réglage actualise les textes associés. Un surnom saisi manuellement dans un passage peut garder sa propre écriture. Pour voir les changements dans un jeu déjà exporté, exportez-le de nouveau.

Nom traduit identique au nom original → convertir les anciens réglages de conservation des noms originaux

Après filtrage, cochez uniquement les personnages à convertir et excluez les valeurs de même nom saisies manuellement qui doivent rester intactes. Après confirmation, ces valeurs identiques seront effacées, la conservation des noms originaux sera activée et les traductions existantes de l’ensemble du projet seront associées.

### Révision des associations de noms

Par défaut, l’application écarte les mots courants en minuscules comme `you` et `woman` avant de rechercher les personnages homonymes. Pour les écritures sans distinction de casse, elle tient compte des appellations et des limites de mots propres à la langue.

Par défaut, une désignation générique qui figure uniquement dans la traduction ne déclenche pas de vérification de la ligne. L’application examine aussi la suite de la phrase pour reconnaître les pronoms en début de phrase. Si la désignation est le nom d’un personnage, marquez-la comme nom propre.

Certaines descriptions, professions et mentions de médias présentes uniquement dans la traduction sont regroupées par personnage. Consultez les exemples et confirmez le mode automatique pour vérifier chaque ligne. Filtrez les lignes en attente par personnage. Une traduction sans ambiguïté peut donner lieu à une proposition de lien pour un nom commun ou une différence de casse dans l’article. Vérifiez-la avant de confirmer. Les noms connus repérés uniquement dans la traduction sont surlignés en orange pour vérification.

Lors de la recherche de nouveaux noms possibles, l’application écarte les mots grammaticaux courants, les cris écrits tout en majuscules et les libellés génériques. En allemand et dans les écritures sans distinction de casse, elle ne se fonde pas sur les majuscules pour repérer les noms. Dans « Personnages et appellations », elle tient compte de la langue source pour distinguer les noms de métiers des autres appellations et des libellés génériques. Les pronoms et les termes désignant des groupes ne sont pas classés parmi les métiers.

La vue d’ensemble donne directement accès aux entrées qui demandent une décision. Si plusieurs personnages tirent leur nom de la même variable, « Personnages et appellations » permet de choisir le nom traduit à employer dans le texte. Les fiches de personnages restent indépendantes.

1. Dans **Association directe possible**, sélectionnez une phrase à gauche et comparez le texte source, la traduction actuelle et l’effet de l’association. Confirmez une entrée pour passer automatiquement à la suivante.
2. Dans **À examiner**, consultez le motif et le contexte. Si le nom désigne réellement un personnage, cliquez sur **Associer manuellement**, choisissez le personnage et saisissez le nom tel qu’il apparaît dans la phrase. Précisez l’occurrence seulement si le même fragment apparaît plusieurs fois. L’enregistrement remplace toutes les associations de cette phrase. Pour un mot courant ou un surnom que vous souhaitez garder indépendant, cliquez sur **Ignorer cette phrase**.
3. **Ignorer conseillé** regroupe les entrées que l’IA a classées avec une forte confiance comme mots courants, pronoms ou omissions. Cochez-les puis cliquez sur **Ignorer la sélection**. **En conflit** regroupe les erreurs de traduction possibles ou les associations invalides à vérifier avant de décider.
4. **Autres indices** contient les textes sans personnage connu correspondant. **Traitées** permet de vérifier les phrases associées ou ignorées. Dissocier et ignorer rétablit la traduction enregistrée.

Dans « Traitées », cochez des entrées sur plusieurs pages puis cliquez sur « Annuler les décisions de la sélection » pour dissocier et rétablir les traductions enregistrées, sans modifier les noms traduits dans la table des personnages.

Dans **Traitées**, filtrez sur **Ignorées**, sélectionnez les phrases puis cliquez sur **Annuler l’exclusion**. Si l’ancienne association est encore valide et que le texte est inchangé, elle sera rétablie. Si un ancien projet n’a pas enregistré d’association, si le personnage n’existe plus ou si le texte a été modifié, le texte actuel est conservé et la correspondance est recherchée de nouveau.

Les cases de ligne restent cochées d’une page à l’autre. La case d’en-tête agit uniquement sur la page courante. L’option « Sélectionner tous les résultats du filtre » couvre toutes les pages. Avant de lancer une révision par IA, vérifiez le nombre d’entrées à examiner, le traitement des résultats existants et le budget de Tokens dans les options avancées. La révision des noms peut produire uniquement des suggestions ou appliquer automatiquement les résultats qui remplissent les conditions. L’annulation d’un lot conserve les modifications ultérieures.

- Suggestions uniquement.
- Équilibré (recommandé) · Les résultats à forte confiance sont appliqués automatiquement. Les autres restent des suggestions ou attendent une confirmation manuelle.
- Appliquer automatiquement · Applique autant de résultats que possible dans les limites de sécurité et conserve un lot annulable.

Après un échec ou une interruption, vérifiez d’abord la tâche d’origine dans le centre des tâches. Si une nouvelle tentative est possible, seules les entrées inachevées dans le périmètre initial seront traitées. Si le périmètre ne peut pas être confirmé, revenez à la page d’origine et faites une nouvelle sélection. Les requêtes déjà envoyées peuvent encore être facturées.

## 5. Chaînes de l’interface

![Chaînes de l’interface](../screenshots/03-strings.png)

Démarrer la traduction → Traduire tous les textes non traduits / Traduire le filtre actuel / Traduire cette page

- **Cliquez sur une traduction dans le tableau** pour ouvrir la fenêtre d’édition multiligne et voir le texte original. Entrée insère un saut de ligne. Cliquez sur Enregistrer ou utilisez Ctrl/⌘+Enter pour enregistrer. Si l’enregistrement échoue, le brouillon est conservé. Annuler abandonne cette modification.
- **Traduction multiple et effacement.** Les cases en début de ligne peuvent conserver une sélection sur plusieurs pages. La case d’en-tête agit sur la page courante et « Sélectionner tous les résultats du filtre » couvre toutes les pages. Cliquez sur « Traduire la sélection » et confirmez pour traduire uniquement les entrées non traduites sélectionnées, en conservant les traductions existantes. Pour retraduire, vérifiez le périmètre, puis cliquez sur « Effacer les traductions sélectionnées » et confirmez.
- **Rechercher et remplacer dans les traductions.** Remplace littéralement et en respectant la casse dans toutes les pages du filtre actuel. Avant de confirmer, vérifiez le nombre d’entrées correspondantes, le nombre d’occurrences et la comparaison avant/après des 30 premières entrées. Le texte original reste inchangé. Si les traductions concernées changent après l’aperçu, un nouvel aperçu est demandé. Le remplacement peut toucher les variables et balises dans les traductions. Vérifiez l’aperçu.
- « Traduction par IA » sur une ligne la retraduit. « Contexte » indique sa position dans le code source.

### Vérification des textes intégrés

Pendant la création du projet, la tâche affiche la progression de l’analyse des textes intégrés et de l’association des noms. Ces deux étapes s’achèvent localement sans appel à un modèle avant la fin de la tâche. Après la mise à jour d’un projet, l’application analyse automatiquement les textes intégrés en arrière-plan avec des règles locales, sans appeler le modèle. Consultez l’avancement dans la vue d’ensemble ou ouvrez **Vérification des textes intégrés** depuis la page des chaînes. Pour un ancien projet ou un projet dont le code source a été modifié manuellement, cliquez sur **Relancer l’analyse**.

Après avoir relancé l’analyse d’un ancien projet, vous pouvez vérifier les textes fixes qui transitent par plusieurs scripts avant d’arriver à l’interface, comme le contenu des SMS, les réponses proposées et les titres de listes. Avant d’appliquer l’extraction, vérifiez que le texte s’affiche à l’écran. Ces valeurs fixes sont inscrites uniquement dans la table de traduction. Ne modifiez ni les destinations des sauts, ni les noms des ressources, ni les valeurs utilisées par la logique du jeu. L’analyse exclut le texte des images.

1. Sélectionnez un texte à gauche. La décision, le contexte du code source et le mode d’application s’affichent à droite. Vous pouvez filtrer par texte, fichier et type.
2. **Extraction conseillée** permet d’ajouter à la sélection les résultats filtrés sur plusieurs pages. **À examiner** permet un traitement manuel ou, selon les besoins, un premier examen par IA. Les textes servant uniquement aux ressources ou à la logique et classés comme à ignorer se trouvent dans **Ignorer conseillé**. **Risque détecté** peut contenir des textes servant à la fois à l’affichage et à la logique. Vérifiez le code source. Après sélection, il est possible d’ignorer ou d’ajouter à la liste à appliquer sur plusieurs pages. L’ajout d’un élément à risque déclenche un avertissement supplémentaire.
3. **Ajouter aux entrées à appliquer** et **Ignorer** enregistrent automatiquement la décision. Dans **À appliquer**, vérifiez la liste ou retirez des candidats. **Appliquer l’extraction** traite toutes les entrées en attente, indépendamment du filtre. Une fois la tâche terminée, les nouvelles entrées apparaissent dans la page des chaînes.
4. Dans **Traité**, filtrez par texte extrait ou ignoré, cochez les entrées puis cliquez sur **Annuler la sélection**. Les sélections mixtes et plusieurs pages sont prises en charge. Annuler une extraction reconstruit la table de traduction et conserve les chaînes et traductions existantes. Un texte identique peut encore être utilisé à d’autres emplacements.

Le mode par correspondance conserve le script d’origine. Les marqueurs de traduction et les modèles de texte dynamique ne sont modifiés que dans la copie exportée. La révision par IA transmet les candidats et le code source associé. Son périmètre est confirmé avant utilisation.

## 6. Dialogues

![Dialogues](../screenshots/04-dialogue.png)

Dans « Lancer la traduction », choisissez cette page, les résultats du filtre, tous les textes non traduits ou un personnage précis. Après avoir coché des entrées, « Traduire la sélection » complète uniquement les traductions manquantes de cette sélection. Cliquez sur une traduction pour la modifier à la main et utilisez Ctrl/⌘+Enter pour enregistrer.

L’analyse des noms et des personnages peut être complétée progressivement. Il n’est pas nécessaire de traiter tous les personnages avant de traduire. Définir d’abord les noms traduits des personnages principaux réduit les incohérences.

### Modes de traduction

- Approfondi · Tous les éléments : traits des personnages + extraction des termes + guide de style + contexte, en privilégiant la qualité.
- Léger · Glossaire + liste des noms + conseils de traduction uniquement.
- Lots seuls · Traite uniquement le lot courant, sans référence supplémentaire.

### Guide de style

Dans « Plus », ouvrez le guide de style pour rédiger vos exigences à la main ou demander à l’IA de le générer à partir d’un échantillon de répliques. Après l’avoir enregistré, activez l’option du guide de style dans « Réglages fins » pour l’inclure dans les requêtes.

### Réglages fins

- **Nombre de répliques de référence** peut être réglé de 0 à 200. À 0, aucune réplique de référence n’est jointe. Pour une traduction individuelle, jusqu’à ce nombre de répliques est repris avant et après. Pour un lot, seul le contexte précédant sa première entrée est utilisé. Si l’espace disponible est insuffisant, ce nombre est réduit.
- **Nombre de phrases par lot** est ajusté automatiquement selon la fenêtre de contexte, la limite de sortie et la longueur réelle du texte.

- **Contexte** affiche le label du script auquel appartient la phrase et les lignes qui l’entourent, afin d’aider à juger le ton.

« Arrêter après ce lot » attend le retour des requêtes déjà envoyées et enregistre les résultats, sans lancer de nouveau lot ni de nouvelle tentative. L’arrêt immédiat interrompt les requêtes. Le fournisseur peut encore les facturer.

Après un échec ou une interruption, vérifiez d’abord la tâche d’origine dans le centre des tâches. Si une nouvelle tentative est possible, seules les entrées inachevées dans le périmètre initial seront traitées. Si le périmètre ne peut pas être confirmé, revenez à la page d’origine et faites une nouvelle sélection. Les requêtes déjà envoyées peuvent encore être facturées.

Si le flux de réponse est interrompu pendant la traduction par lot des dialogues ou de l’interface, l’application réessaie automatiquement. Chaque requête peut donner lieu à 3 tentatives au total et à plusieurs facturations. Si le délai d’attente de la première réponse ou de la suite expire, la tâche s’arrête.

## 7. Glossaire

![Glossaire](../screenshots/05-glossary.png)

Lorsque le glossaire est activé, les termes pertinents peuvent servir de référence pour les prochaines traductions. La modification des termes ne réécrit pas les traductions existantes.

- **Ajouter**　Texte original (obligatoire) · Traduction · Source d’extraction (Dialogues / Chaînes de l’interface / Non spécifié)
- **Mode d’ajout**　AI / Manuel / Importer / Vérification des noms
- **Rechercher.** Recherchez approximativement dans le texte source ou la traduction. Cliquez sur les en-têtes « Texte original », « Traduction », « Mode d’ajout » et « Date de création » pour trier.
- **Modifier une traduction.** Si l’IA a mal traduit un terme, cliquez sur sa traduction pour la corriger directement. La correction s’applique immédiatement aux traductions suivantes.
- **Supprimer.** Une confirmation est demandée.

Les cases en début de ligne conservent la sélection entre les pages. La case d’en-tête agit uniquement sur la page courante. « Sélectionner tous les résultats du filtre » couvre toutes les pages.

- **Effacer les traductions sélectionnées**　Seules les traductions sélectionnées seront effacées. Le texte original, la source d’extraction et le mode d’ajout seront conservés.
- **Supprimer les éléments sélectionnés** supprime définitivement les éléments sélectionnés et leurs traductions. Cette action est irréversible.

## 8. Exportation et importation

Les barres d’outils des quatre pages de traduction des dialogues, des chaînes, des noms et du glossaire comportent les boutons **Exporter** et **Importer**. Les pages de dialogues, de chaînes et de noms proposent aussi **Importer depuis un autre projet**, décrit ci-dessous.

**Exporter.** Cochez les contenus à exporter, dans toute combinaison parmi les quatre types. Le type de la page courante est présélectionné. Choisissez le format et les colonnes. Le fichier est enregistré dans `exports/<nom-du-projet>/`. La fenêtre permet de le télécharger ou d’ouvrir directement son dossier.

- **Excel (.xlsx)** · Une feuille par type, avec des en-têtes en gras et la première ligne figée.
- **Word (.docx)** · Une section et un tableau par type.
- **Word pour la traduction (.docx)** · Uniquement le texte original, une entrée par ligne. Faites traduire le document puis importez-le comme décrit ci-dessous.
- **Texte (.txt)** · Texte brut organisé en sections, ouvrable directement dans le Bloc-notes de Windows.
- **JSON (.json)** · Données structurées, utilisables par un programme ou réimportables.

Sur les pages de dialogues et de chaînes, « Résultats du filtre actuel uniquement » limite l’exportation au filtre, au personnage et à la recherche en cours.

**Importer.** Après avoir choisi le fichier, l’application écrit directement les données et indique le nombre d’entrées mises à jour pour chaque type, ainsi que le nombre d’entrées non correspondantes.

- **JSON**, au format exporté par cet outil. La correspondance se fait par texte original, indépendamment de l’ordre. Toutes les entrées de même texte original sont mises à jour. Les termes absents de la base sont ajoutés automatiquement.
- **Word pour la traduction.** Remplacez chaque ligne de texte original par sa traduction puis réimportez le document. Les lignes correspondent une à une aux entrées de la base, dans le même ordre. **Les types de contenu et le périmètre choisis à l’importation doivent être exactement ceux de l’exportation.** Un nombre de lignes différent provoque une erreur. Une ligne identique au texte original est considérée comme non traduite et ignorée. ⚠️ Un type ou un périmètre incorrect peut attribuer les traductions aux mauvaises entrées. Vérifiez-les avant d’importer.

**Importer depuis un autre projet**, sur les pages de dialogues, de chaînes et de noms. Les jeux d’une même série ou leurs versions remaniées contiennent souvent de longs passages identiques. Réutilisez directement les traductions d’un autre projet en trois étapes. Choisissez le projet source et le type de contenu → prévisualisez les groupes → confirmez l’importation.

- **Importation directe possible.** Les entrées encore non traduites dans le projet actuel sont cochées par défaut.
- **Conflits.** Lorsque les traductions des deux projets diffèrent, comparez chaque entrée, texte original, traduction actuelle et traduction du projet source. Choisissez « Utiliser la traduction du projet source » ou « Conserver la valeur actuelle ». Des boutons permettent un traitement par lot.
- **Correspondance possible.** Si le texte source est similaire mais diffère sensiblement au-delà des variables ou des balises, le taux de similarité est affiché. **Une confirmation manuelle est toujours nécessaire** et l’importation est désactivée par défaut pour ces entrées.
- Les entrées dont les traductions sont identiques sont ignorées automatiquement. L’importation se déroule en deux étapes. Si les données du projet changent après l’aperçu, générez-le de nouveau avant de confirmer.

## 9. Carte des embranchements de l’intrigue

![Carte des embranchements de l’intrigue](../screenshots/09-story-graph.png)

> ⚠️ **Cette fonction expérimentale n’a pas été entièrement validée et son exactitude n’est pas garantie.** La carte combine une analyse statique des scripts et des résumés générés par IA. Pour les jeux complexes, les sauts dynamiques, tels que les événements dans un sac ou la navigation programmée, ne peuvent être reconstitués que par des moyens statiques. **Le résultat peut différer de l’intrigue réelle du jeu**, avec des branches manquantes, des scènes mal associées ou des fins mal identifiées. Utilisez cette page uniquement comme référence pendant la traduction, sans la considérer comme une description exacte de l’histoire.

L’analyse statique des scripts organise l’intrigue en scènes sous forme de graphe. Chaque scène est représentée par une fiche avec un titre résumé par l’IA, une miniature, les personnages présents et la progression de la traduction, en vert si elle est complète, en jaune si elle est partielle et en gris si elle est absente. Les liens entre les fiches représentent les sauts de l’intrigue.

- **Générer la carte de l’intrigue** combine l’analyse statique, un résumé par IA pour chaque scène et la composition des miniatures. La première génération peut être longue. **Reconstruire** refait entièrement l’analyse par IA. **Mise à jour incrémentale** ajoute uniquement le nouveau contenu sans relancer l’IA pour l’existant.
- **Déplier progressivement.** Cliquez sur le `+` à droite d’une fiche pour développer les branches suivantes. **Rechercher** dans les titres, résumés ou labels déploie automatiquement le chemin le plus court jusqu’aux résultats. Choisir une entrée dans **Aller à une fin** localise cette fin dans la carte et déploie son chemin.
- **Filtrer par fichier** sert uniquement au filtrage. Le bouton des **sauts non résolus** contrôle l’affichage des liens correspondant à des sauts dynamiques que l’analyse statique ne peut pas déterminer.
- **Changer la miniature.** Chaque scène propose plusieurs images candidates. Choisissez-en une manuellement sur la fiche.

**Rendu par le moteur, expérimental.** Le bouton en haut de la page est partagé avec la carte des relations entre personnages. L’activer à un endroit l’active aux deux.

> ⚠️ **Le rendu par le moteur exécute le code du jeu.** Activez-le uniquement pour un jeu de confiance. Un jeu dont l’initialisation est fortement personnalisée peut échouer à rendre une image ou produire une image incomplète. Un échec **affiche une erreur explicite**, sans repli silencieux. Désactiver le bouton rétablit la composition avec Pillow et laisse les autres fonctions intactes.

## 10. Carte des relations entre personnages

![Carte des relations entre personnages](../screenshots/10-relations.png)

> ⚠️ **Cette fonction expérimentale n’a pas été entièrement validée et son exactitude n’est pas garantie.** L’IA déduit les relations à partir des répliques. **Elles peuvent différer des relations réelles du jeu**, avec des oublis, des erreurs ou des biais d’interprétation. Utilisez la carte uniquement comme référence.

- **Générer la carte des relations par IA.** L’IA lit les répliques pour déduire les relations entre les personnages. Les couleurs de la légende distinguent leurs catégories. Vous pouvez filtrer par étiquette de faction et activer ou désactiver les liens entre personnages qui apparaissent ensemble.
- **Régénérer par IA** remplace les résultats automatiques précédents. **Les relations ajoutées manuellement sont conservées.**
- **Ajouter une relation** permet de compléter la carte à la main. Cliquez sur le portrait d’un personnage pour ouvrir sa fiche, avec son illustration, son nombre de répliques et sa liste de relations. Son portrait peut être choisi manuellement parmi les illustrations candidates.
- **Rendu par le moteur, expérimental.** Ce bouton est partagé avec la carte de l’intrigue. Une fois activé, les illustrations sont rendues par le bac à sable du moteur. Utilisez-le uniquement pour les jeux de confiance et désactivez-le en cas d’échec.

## 11. Exportation du jeu

Si le nom par défaut utilisé quand le champ reste vide est détecté, seul ce nom est traduit. Le jeu conserve les noms saisis par le joueur. Traduisez le nom par défaut puis relancez l’export. Dans une ancienne sauvegarde sans trace de la saisie, un nom saisi identique au nom par défaut peut aussi apparaître traduit.

- **ZIP de structure originale**　En cas de succès, le fichier du même nom est remplacé.
- **Par plateforme**　Sélectionnez au moins une plateforme (PC / macOS / Android). Chaque lot conserve ses paquets par plateforme.
- **Vérifications avant export → Aperçu de l’export**　La correction automatique peut modifier les traductions et entraîner des frais liés au modèle.

Pendant l’export Android, les téléchargements sont inclus dans la progression globale. Le volume transféré apparaît au-dessus de la barre. Si la taille totale est inconnue, seul le volume téléchargé observé est indiqué, sans pourcentage. Pendant la copie, la création du paquet et la vérification des ressources de l’APK, le volume de données traité s’affiche au-dessus de la même barre. Pendant la signature et sa vérification, le temps écoulé s’affiche en secondes.

Décompressez entièrement le ZIP Android et installez l’APK en suivant README.txt. Au premier lancement, sélectionnez le dossier ou tous les fichiers .rtdata à la fois. Le guide d’installation et les invites de sélection des parties dans l’application utilisent la langue cible du projet. Le sélecteur de fichiers du système utilise la langue de l’appareil.

![Exportation du jeu](../screenshots/06-export.png)

**Résoudre les conflits de noms identiques** · Coché → Retraduire avec l’IA → Confirmer → Enregistrer

Seul un brouillon sera créé. Des frais peuvent s’appliquer.

Ajoutez d’abord les polices, puis vérifiez les entrées non traduites et les avertissements d’exportation. Corrigez individuellement les variables ou balises endommagées, sinon leur texte original sera conservé à l’exportation. En cas de conflit entre une traduction et un terme ou un nom de personnage identique, la traduction de l’entrée est prioritaire.

Vérification des traductions → Nom / Chaînes / Dialogues → Corriger les traductions → Enregistrer

Texte original : `%dHP` · Erreur `HP` · Corriger les traductions `%d HP`

### Changement de langue

- **Langue cible par défaut.** Le jeu démarre la première fois dans la langue choisie, sans ajouter de bouton.
- **Bouton flottant.** Les boutons déplaçables pour la langue d’origine et la langue cible apparaissent en haut à gauche du menu principal et des réglages, sans modifier l’interface du jeu. La position après déplacement est mémorisée.
- **Bouton intégré.** Ajoute des boutons aux réglages du jeu. Si aucun emplacement d’insertion n’est trouvé dans le jeu, cette option est indisponible.
- Si le jeu possède déjà ses propres boutons de changement de langue, ni la langue cible par défaut ni le bouton flottant ne sont disponibles. Vérifiez que le menu d’origine permet de passer à la nouvelle traduction.

Pour un projet provenant de macOS, **Inclure l’enveloppe d’application macOS** est coché par défaut. Une fois décompressé, le paquet contient une application `.app` lançable par double-clic. Sans cette option, le paquet est identique à la version PC et contient uniquement le projet du jeu.

### Lancer l’exportation

1. Insérer les traductions des dialogues et des chaînes.
2. Écrire le bloc de remplacement `translate python` pour les noms de personnages.
3. Ajouter les correspondances de polices à la traduction conformément à la configuration des polices.
4. Ajouter l’entrée de changement de langue selon le mode choisi.

L’exportation vérifie les erreurs de compilation. La correction automatique peut appeler le modèle, modifier des traductions ou ignorer des textes intégrés problématiques. Si l’exportation échoue toujours, vérifiez le script concerné d’après le journal de la tâche.

Les fichiers `.rpy` issus de la décompilation sont retirés automatiquement. Le paquet exporté utilise le bytecode du script fourni par le jeu et le moteur compile lui-même les fichiers de traduction au premier lancement. Si un ancien projet créé avec une version antérieure de l’application ne possède pas cette sauvegarde, le paquet inclut le bytecode recompilé par le SDK. La page d’exportation et le journal de la tâche le signalent.

**ZIP de structure originale**　Le ZIP final se trouve dans `exports/<nom-du-projet>/<nom-du-projet>-translated.zip`. Décompressez-le pour jouer. « Ouvrir le dossier d’exportation » sur la page y donne directement accès.

Consultez d’abord l’exemple de la langue cible et les avertissements sur les caractères manquants. L’aperçu ne vérifie qu’un échantillon de caractères. Après l’exportation, vérifiez dans le jeu les retours à la ligne, la disposition de droite à gauche, les ligatures, la troncature des menus et le retour à la langue d’origine.

## 12. Mettre à jour la version / Réparer le projet

### Mise à jour de la version

Enregistrez vos modifications, fermez l’onglet du projet et retrouvez ce projet dans la bibliothèque de l’accueil.

Choisissez la nouvelle version du jeu, sous forme de dossier ou de ZIP. Les traductions existantes, les noms de personnages, les termes et le guide de style sont conservés. Les textes déjà traduits sont repris automatiquement d’après leur texte source. Seuls les textes nouveaux ou modifiés nécessitent une traduction. Une sauvegarde est créée automatiquement avant la mise à jour et un retour en arrière est possible.

Vous pouvez utiliser une version du même jeu pour une autre plateforme. Vérifiez le paquet du projet avant de le partager, car il conserve les textes retirés et leurs traductions. La traduction est rétablie automatiquement uniquement si le texte original réapparaît dans la même unité de script et la même couche linguistique avec une correspondance unique.

Gestion des projets → Rapport de mise à jour

### Mise à niveau et retour à une version antérieure

Avant de mettre le logiciel à niveau, exportez un paquet de projet, arrêtez le service en arrière-plan, puis copiez l’intégralité du dossier de données. Conservez une sauvegarde séparée des fichiers du jeu. Pour revenir en arrière, ouvrez la copie d’avant la mise à niveau avec l’ancienne version et conservez à part les traductions créées dans la version récente.

La langue d’installation peut être choisie manuellement. Lors de la première installation, elle suit la langue d’affichage de Windows, avec l’anglais si aucune correspondance n’existe. Une mise à niveau conserve le dernier choix et la désinstallation utilise la langue d’installation. Sous Windows, la désinstallation conserve les données par défaut. En mode interactif, vous pouvez confirmer la suppression des données de l’application dans le dossier indiqué, y compris les projets et les sauvegardes locales. La désinstallation silencieuse conserve toujours les données.

**Windows · v0.1.0–v0.5.16**　Le programme de désinstallation Windows supprime tout le dossier d’installation. Conservez vos données et sauvegardes hors de ce dossier.

Après une mise à niveau, vérifiez le dossier de données réel dans « Chemins », puis contrôlez les traductions, le nombre de personnages et les limites de contexte et de sortie des modèles. Si des personnages ont disparu ou si les identifiants des couches de traduction ne diffèrent que par la casse, conservez la base d’origine et la copie mise à niveau, puis suspendez les écritures par lot.

À la première ouverture d’un ancien projet, vérifiez la langue cible et la couche dans laquelle les modifications sont enregistrées. Confirmer la langue ne convertit pas les traductions. Prévisualisez les entrées concernées avant de décider de les migrer, de les archiver ou de les restaurer.

### Réparation du projet

La structure de la base de données est migrée automatiquement à l’ouverture du projet, sans nécessiter le jeu d’origine. Une mise à niveau ordinaire du logiciel ne demande pas de réparation. Les projets créés avant la v0.5.12 ou dont la version n’a pas été enregistrée peuvent utiliser une ancienne disposition des ressources. La vue d’ensemble recommande alors un essai en jeu. Si vous ne retrouvez pas le jeu d’origine, vous pouvez continuer à traduire. Exportez d’abord un paquet de projet pour le sauvegarder, puis exportez le jeu pour le tester. Le bytecode original et la disposition des paquets de ressources non sauvegardés dans un ancien projet ne peuvent pas être reconstitués à partir des traductions. Si le jeu exporté ne fonctionne pas correctement, utilisez en priorité la sauvegarde associée ou retrouvez la même version du jeu d’origine pour le réparer.

Vous pouvez aussi lancer la réparation à tout moment avec « Réparer le projet » dans la gestion des projets, pour le projet concerné, ou dans « Opérations sur le projet » dans la vue d’ensemble. Choisissez le **dossier ou le ZIP du jeu d’origine**. La version du jeu peut rester la même. N’utilisez pas un jeu exporté par cet outil. Les traductions, les noms de personnages, les termes et le guide de style existants sont conservés. Il n’est pas nécessaire de créer un nouveau projet ni de tout retraduire. La réparation et la mise à jour de version partagent les mécanismes de sauvegarde, de reprise des données et de retour en arrière après échec.

## 13. Paramètres des prompts

La langue de l’interface détermine le jeu de prompts utilisé. L’atelier permet de prévisualiser des modèles dans d’autres langues, de les copier dans un brouillon, d’importer ou d’exporter des modèles individuels et de consulter l’historique par langue. Avant d’enregistrer, vérifiez la langue éditée et le périmètre du projet. Les règles de la langue cible sont partagées entre toutes les langues de l’interface. Changer de langue ne traduit ni ne supprime automatiquement les modèles personnalisés existants.

`[[target_language]]` est remplacé par la langue cible du projet et `[[target_language_rules]]` par les règles propres à cette langue. La catégorie « Règles linguistiques » permet de rechercher, modifier, comparer ou restaurer les règles d’une langue. Changer la langue de l’aperçu hors ligne modifie uniquement l’exemple, sans changer le projet.

Lors de la première utilisation d’un ancien modèle personnalisé qui ne contient pas les variables de cible, l’application s’arrête d’abord et indique les éléments manquants. Vous pouvez le modifier, utiliser une copie du modèle intégré uniquement pour ce projet, confirmer le maintien du modèle tel quel ou annuler. Si vous le maintenez, son ancien texte reste inchangé et les variables manquantes ne sont pas ajoutées automatiquement. Après avoir enregistré votre choix, relancez l’opération. Un changement de contenu ou de provenance du modèle peut nécessiter une nouvelle confirmation.

Les tâches planifiées lisent les règles du projet auquel elles appartiennent. Si un modèle attend une confirmation, aucune requête n’est envoyée au modèle pour cette exécution. Consultez le dernier état dans le centre des tâches, ouvrez le projet concerné, lancez manuellement la même opération et vérifiez le modèle.

- **Les modèles métier** peuvent être modifiés directement. Placez de préférence les consignes fixes et le format de sortie en premier, puis les références et le texte original.
- **Les modèles de protocole** nécessitent d’abord un clic sur « Déverrouiller l’édition avancée ». Si une variable obligatoire ou un marqueur fixe manque, corrigez-le suivant les indications avant d’enregistrer.
- **Les règles en lecture seule** comprennent l’outil d’envoi des traductions par lot, l’outil de révision approfondie, la protection des marqueurs de noms et le test de connexion. Elles ne peuvent pas être remplacées par importation et ne sont pas affectées par la restauration des valeurs par défaut.

Cliquez sur « Prévisualiser la requête » pour voir les messages et outils d’un exemple synthétique. L’aperçu est calculé localement, sans texte du jeu et sans requête au modèle. Le volume d’entrée et le préfixe commun contigu sont estimés à partir de deux exemples. Pour les accès au cache et les frais réels, consultez les statistiques d’utilisation et la facture du fournisseur. Les demandes de suivi omettent les réponses intermédiaires du modèle.

Avant d’enregistrer, comparez les différences avec le texte intégré, global ou propre au projet. Le JSON exporté contient le brouillon actuel. Tenez compte de son contenu personnalisé. L’importation vérifie l’ID et la version du modèle. L’importation et la restauration de l’historique modifient uniquement le contenu de l’éditeur. Cliquez sur « Enregistrer » pour les appliquer. Pour chaque modèle, les dix dernières versions personnalisées remplacées ou effacées sont conservées au niveau global et au niveau du projet courant. L’historique reste sur cet ordinateur. Si une autre fenêtre a modifié le modèle ou si le projet a changé, exportez d’abord le brouillon puis actualisez.

- **Global (tous les projets)** s’applique à l’ensemble des projets.
- **Ce projet** s’applique uniquement au projet courant et prime sur le niveau global. Les entrées qui ne sont pas remplacées continuent d’utiliser le niveau global.

### Marqueurs fixes

Modifier le protocole peut affecter l’analyse et la mise en cache. Avant d’enregistrer, conservez les variables obligatoires et les marqueurs fixes.

- `[[x]]` **Injection simple** remplace le paramètre par la valeur de x à l’identique. Si la valeur est vide, rien n’est inséré et le texte qui l’entoure reste envoyé.
- `[[?x]]` désigne un paragraphe facultatif. Si la valeur est vide, tout le paragraphe et une ligne vide adjacente disparaissent.
- `#` Ligne de commentaire, retirée automatiquement avant l’envoi à l’IA.

Les sauts de ligne ordinaires du modèle déterminent sa disposition. Les balises ne participent pas à la mise en page. Cliquez sur un bouton de paramètre ci-dessous pour insérer la balise au curseur. Supprimer un paramètre empêche l’insertion de son contenu. Vérifiez les avertissements de validation du brouillon.

## 14. Journaux d’application

Accueil → Paramètres → Journaux d’application

Dans « Journaux d’application », recherchez dans les journaux conservés et filtrez par niveau et module. Cliquez sur un événement dans la chronologie ou la liste pour voir ses détails. Activez « Suivre les derniers journaux » pour actualiser automatiquement.

Les journaux d’application sont enregistrés localement par jour. Ils sont conservés 30 jours par défaut. Cette durée peut être ajustée dans les paramètres des journaux.

Réduire cette durée supprime les journaux d’application arrivés à expiration. Cette action est irréversible.

Dans « Paramètres des journaux », consultez le dossier des journaux, exportez un dossier de diagnostic dont les données sensibles sont masquées ou activez temporairement la journalisation détaillée. Après un redémarrage du service, la journalisation détaillée se désactive automatiquement. Ce réglage n’affecte pas les appels au modèle.

Les chronologies des journaux d’application et des requêtes permettent de zoomer à la molette, de déplacer la vue en faisant glisser ou en faisant défiler avec Maj. Sélectionnez un événement aux flèches puis cliquez sur « Localiser » pour revenir à la sélection.

## 15. Tâches planifiées

Exécutez automatiquement une tâche à une heure donnée. Un usage courant consiste à programmer une traduction par lots pendant les heures où le service de modèle est moins cher. Réglez-la avant de vous coucher et consultez les résultats le lendemain. Dans la barre latérale, créez une tâche dans « Accueil → Processus → Tâches planifiées ». Les paramètres, périmètre de traduction, modes de noms, options d’exportation et autres, peuvent être les mêmes que pour une exécution directe. Indiquez le **projet cible**. À l’heure prévue, les ressources nécessaires sont préparées pour ce projet, indépendamment de celui qui est ouvert dans l’interface.

Si vous renommez un projet, ses tâches planifiées reprennent le nouveau nom du projet et sont mises en pause. Vous pouvez les réactiver après vérification. Si vous supprimez le projet, ses planifications deviennent caduques. Un nouveau projet du même nom n’en hérite pas.

- **Compte à rebours.** Définissez un délai en minutes, heures ou jours. La tâche se désactive automatiquement après une exécution.
- **Heure précise.** Déclenchez une fois à l’heure indiquée ou choisissez une **répétition quotidienne**.
- **Plage horaire.** Lancez automatiquement une tâche chaque jour dans la plage HH:MM–HH:MM, y compris à cheval sur minuit, par exemple 23:00–05:00. **À la fin de la plage, la tâche en cours est annulée automatiquement** après la fin du lot courant. Vous pouvez choisir une seule exécution ou une répétition quotidienne.

- Une heure ou une plage manquée **n’est pas rattrapée**. Si l’ordinateur était éteint ou le service arrêté, l’exécution est ignorée.
- Les tâches déclenchées apparaissent dans le centre des tâches. La progression, les échecs et les confirmations s’y traitent. Une tâche nécessitant une confirmation manuelle, comme la révision des textes intégrés, s’arrête sur « En attente de confirmation » dans le centre des tâches.
- Vous pouvez planifier 15 types de tâches. La détection automatique des textes intégrés utilise uniquement des règles locales, sans appel au modèle ni demande de confirmation. La vérification porte uniquement sur la sauvegarde du jeu d’origine déjà associée au projet cible.
- Types de tâches pris en charge : traduction par lots des dialogues ou chaînes de l’interface, traduction des noms et analyse des personnages, séparément ou ensemble, exportation du jeu, extraction des textes intégrés, reconstruction des origines des textes de l’interface, génération de la carte de l’intrigue ou des relations, exportation du paquet de projet et nouvelle tentative pour les entrées en échec.

Les tâches planifiées lisent les règles du projet auquel elles appartiennent. Si un modèle attend une confirmation, aucune requête n’est envoyée au modèle pour cette exécution. Consultez le dernier état dans le centre des tâches, ouvrez le projet concerné, lancez manuellement la même opération et vérifiez le modèle.

## 16. Connexion MCP

![Connexion MCP](../screenshots/12-mcp.png)

Activez la connexion dans « Paramètres → Connexion MCP » à gauche. Le point de terminaison ressemble à ceci.

```
http://127.0.0.1:7861/mcp/
```

La variable d’environnement `PORT` définit le port préféré du service local (7861 par défaut). MCP utilise le port sur lequel le service local est à l’écoute. Si l’adresse change, copiez la nouvelle URL de MCP en un clic depuis les paramètres et mettez-la à jour dans vos clients externes.

Pour un client MCP générique, choisissez le transport Streamable HTTP et saisissez l’URL actuelle affichée dans les paramètres. Si un token est défini, ajoutez l’en-tête `Authorization: Bearer <token>`.

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Périmètre des outils

La sélection « Sélection » par défaut fournit des outils de workflows de haut niveau. « Complet » permet aussi d’appeler les outils générés d’après les interfaces.

Après avoir changé de périmètre, reconnectez le client et actualisez sa liste d’outils.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Workflows des tâches longues

1. Appelez un outil `start_*`. Il renvoie `{job_id}`.
2. Appelez `wait_job(job_id)` pour attendre. La limite est de 60 secondes par défaut et l’attente peut être prolongée.
3. Si le résultat est `waiting_input`, par exemple pour confirmer une traduction déjà présente ou une révision de texte intégré, construisez la réponse selon `question.type`, appelez `answer_job`, puis poursuivez avec `wait_job`.
4. En cas de succès, suivez `succeeded` → `result` → `path` / `download_url`.

### Opérations dangereuses et sécurité

- La suppression d’un projet, les importations qui remplacent des données et les opérations similaires exigent explicitement `confirm=true`. Sinon, l’outil refuse l’opération et en explique les conséquences.
- Le point de terminaison MCP écoute uniquement sur cet ordinateur. Le token facultatif est vérifié uniquement pour `/mcp` et **ne protège pas `/api`**. La WebUI et les autres processus locaux peuvent toujours appeler directement l’API, avec le même niveau de confiance que lorsque MCP est désactivé.
- Si un token est défini, une requête sans en-tête Bearer correct reçoit une réponse 401. Toute requête portant un en-tête de navigateur `Origin` est rejetée, afin d’empêcher une page malveillante d’accéder au MCP local.

## 17. Polices dans l’application

L’application ne fournit pas de polices. Ajoutez des polices qui prennent en charge les caractères de la traduction et dont la redistribution est autorisée.

- La liste affiche toutes les polices de l’application, avec leur nom, format, taille et emplacement. L’aperçu de chaque police système sous son entrée utilise un texte d’exemple dans la langue actuelle de l’interface.
- **Ajouter une police.** Choisissez un ou plusieurs fichiers `.ttf`, `.otf` ou `.ttc` sur votre ordinateur. Les polices sont enregistrées dans le dossier `fonts` du dossier de données.
- **Supprimer.** Les polices du dossier de données peuvent être supprimées. Si elles servent de police de remplacement à des projets, ces projets sont affichés avant la suppression et une confirmation est requise. Les polices du dossier de l’application ne peuvent pas être supprimées.
- Pour les polices que le navigateur ne peut pas afficher directement, dont les `.ttc`, un aperçu en image par le moteur est tenté. L’affichage de tous les glyphes n’est pas garanti. Elles peuvent toujours servir au remplacement à l’exportation.

L’application doit contenir au moins une police à l’exportation du jeu. Sinon, l’exportation s’arrête et un message est affiché.

## 18. Configuration des polices

La configuration des polices du projet et les aperçus d’exportation disposant d’un fichier de police affichent ensemble la langue cible et celle de l’interface, une seule fois si elles sont identiques. Si la langue d’origine du jeu est connue et diffère des deux autres, les paramètres de police du projet affichent aussi un exemple dans cette langue. L’aperçu ne montre qu’un échantillon de caractères. Consultez d’abord les exemples et les avertissements sur les caractères manquants. Après l’exportation, vérifiez dans le jeu les retours à la ligne, la disposition de droite à gauche, les ligatures, la troncature des menus et le retour à la langue d’origine.

Cette page détermine la police utilisée pour remplacer chaque police du jeu à l’exportation. La configuration est enregistrée dans le projet. Toute modification nécessite une nouvelle exportation pour s’appliquer.

- **Police de remplacement par défaut.** Chaque police détectée est remplacée par cette police par défaut à l’exportation.
- **Polices détectées.** Elles proviennent de trois sources, à savoir les polices intégrées au moteur, les fichiers du dossier du jeu et les polices contenues dans les archives du jeu. Chaque ligne affiche un aperçu de la police d’origine, le choix du remplacement et un aperçu après remplacement.
- Chaque police peut utiliser l’un des trois modes suivants.
- **Suivre la police par défaut.** Utilise la police de remplacement par défaut sélectionnée ci-dessus.
- **Ne pas remplacer.** Conserve la police d’origine du jeu, adaptée si elle contient déjà les glyphes nécessaires.
- **Police précise.** Utilise une autre police de l’application.
- Si la référence à une police dans le script diffère du nom de fichier, notamment par la casse ou une barre oblique initiale, le remplacement fonctionne tout de même à l’exportation.

Si aucun fichier n’est disponible pour l’aperçu, la page l’indique directement. Pour les polices que le navigateur ne peut pas interpréter directement, dont les `.ttc`, un aperçu en image par le moteur est tenté, sans garantie pour tous les glyphes. Le remplacement des polices n’est pas affecté.

## 19. Statistiques d’utilisation

Accueil → Paramètres → Statistiques d’utilisation

L’actualisation automatique conserve la page, le tri et la position de défilement. Le rapport indique les tarifs manquants identifiables et le nombre de requêtes concernées par tarif.

Choisissez les dates de début et de fin. Filtrez par projet, fournisseur, modèle, tâche ou état. Affichez les tendances par heure, jour, mois ou année. Choisissez le modèle, le type de Token ou le projet pour distinguer les séries par couleur. Survolez les valeurs pour consulter les usages détaillés. Cliquez sur une barre pour examiner la période correspondante.

La chronologie des « Journaux de requêtes » couvre tous les enregistrements conservés qui correspondent aux filtres. Cliquez sur un événement de la chronologie ou sur une ligne du tableau pour examiner dans une fenêtre la requête, la réponse, l’usage et la durée. « Suivre les dernières requêtes » actualise automatiquement. Une sélection manuelle suspend ce suivi.

Les appels au modèle sont enregistrés localement dans `app.db`. Les détails des quelque 500 dernières requêtes peuvent contenir le texte du jeu et ses traductions. Partagez-les avec prudence. Effacer les détails supprime les requêtes et les réponses de tous les projets tout en conservant les totaux d’utilisation.

L’entrée est répartie entre entrée ordinaire, lecture du cache et écriture du cache. Si une répartition ne peut pas être déterminée, elle apparaît comme entrée non ventilée. Les indicateurs non communiqués apparaissent comme inconnus.

Dans « Configurer les tarifs », choisissez la devise et saisissez les prix par million de Tokens pour l’entrée ordinaire, la sortie, la lecture du cache et l’écriture du cache. Un champ vide indique un prix inconnu et zéro indique la gratuité. Les totaux sont calculés séparément par devise.

Lorsque la tarification horaire est activée, choisissez l’heure locale de la requête ou un décalage UTC fixe. Une plage peut franchir minuit. Elle inclut la minute de début, exclut la minute de fin et ne peut pas chevaucher une autre plage. Les heures non couvertes utilisent les prix par défaut. Si la précision temporelle d’un ancien enregistrement ne suffit pas à déterminer le prix applicable, son coût initial est conservé.

Par défaut, la tarification s’applique uniquement aux requêtes envoyées après l’enregistrement des prix. Cochez « Recalculer les frais historiques » et confirmez pour appliquer les nouveaux prix aux enregistrements du même paramétrage, point d’accès et modèle dont le coût peut être déterminé avec précision. Les autres enregistrements conservent leur valeur initiale et les données originales de tarification sont conservées.

Après un changement de fournisseur ou d’adresse d’API, définissez de nouveau les prix.

**Accueil → Paramètres → Statistiques d’utilisation → Quotas et budgets · Accès local uniquement**

- **Limite commune de requêtes simultanées · RPM · TPM** Ces limites sont communes à tous les projets. RPM limite les requêtes par minute et TPM les jetons par minute. 0 désactive la limite correspondante.
- **Plafond de dépenses par jour** L’alerte budgétaire sert uniquement à vous avertir. Un budget strict bloque les requêtes si le solde est insuffisant, le tarif manque ou le plafond de facturation n’est pas vérifié. Définissez le plafond quotidien par devise et décalage UTC. Avant chaque tentative, y compris les nouvelles tentatives, un budget strict réserve le coût maximal des entrées et sorties facturables. Il bloque aussi les requêtes si la devise n’est pas couverte ou le solde est inconnu.
- **Plafond d’entrée facturable par modèle (Token)** Indiquez la limite par requête vérifiée auprès du fournisseur, messages, outils et cache compris.
- **À vérifier → Vérifier le coût** Utilisez la facture du fournisseur. Si le coût est inconnu, ne saisissez pas 0. N’indiquez ni clé ni contenu des messages. En cas de dépassement de la réserve, vérifiez le coût sous « Réglé » avant d’envoyer d’autres requêtes.

> Après une mise à niveau depuis la v0.5.16, les détails des anciennes requêtes conservés peuvent être consultés, mais ne sont pas ajoutés rétroactivement aux totaux d’utilisation. Pour vérifier les frais historiques, référez-vous à la facture du fournisseur.

## 20. Préférences

**Préférences → Service réseau local** · Désactivé par défaut. Une fois activé, accédez au service via HTTPS. Activez ce service sur un réseau de confiance uniquement. Les personnes connectées peuvent modifier les projets, lancer des tâches et utiliser les modèles payants configurés.

Par défaut, le service local essaie d’abord le port 7861 et le service réseau local le port 7862. Si le port préféré est occupé ou réservé par le système, le service choisit automatiquement un port libre et affiche l’adresse préférée et l’adresse utilisée. Les paramètres restent inchangés. Au prochain démarrage, le service essaiera de nouveau le port préféré en premier. Consultez l’adresse HTTPS actuelle dans les préférences du service réseau local.

Si l’ancienne adresse ne fonctionne plus après un changement de réseau, vérifiez l’adresse IPv4 locale proposée pour cet ordinateur, puis cliquez sur « Appliquer ». Laissez le champ du mot de passe vide pour conserver le mot de passe actuel.

- Autoriser l’accès réseau local → LAN IPv4 → Port (7862) → Mot de passe (12 caractères minimum) → Appliquer
- `https://192.168.1.10:7862` · Identifiant `rt` · Vérifiez l’empreinte SHA-256 du certificat autosigné avant de vous connecter.
- Géré par variables d’environnement · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (12 caractères minimum)
- **Choisir un fichier** · ZIP / APK / XAPK / APKS / OBB / RPA
  - `localhost` + Chemin → Lecture directe sans envoi. Sélectionnez ensemble le fichier principal et les parties associées.
  - LAN → HTTPS

La langue du logiciel suit le système par défaut. Les préférences permettent de changer la langue de l’interface, des prompts complets et des nouvelles explications d’analyse. La cible par défaut d’un nouveau projet suit la langue du logiciel. Elle peut être modifiée dans les préférences ou à la création du projet. Un projet existant conserve sa cible fixe. Changer la langue de l’interface ne réécrit ni les traductions du jeu, ni les analyses historiques, ni les tâches en cours. La prochaine tâche planifiée utilise la langue actuelle du logiciel.

Les préférences sont enregistrées automatiquement. Si l’enregistrement échoue, cliquez sur « Réessayer l’enregistrement ». Le déplacement du dossier de données reste soumis à une confirmation distincte. Les préférences regroupent la rubrique « À propos » et la recherche de mises à jour.

Si vous utilisez une ancienne version sur un système non chinois et que vous venez de la mettre à niveau, vérifiez d’abord la langue du logiciel. Les anciens modèles personnalisés en chinois simplifié restent disponibles sous cette langue. Pour les utiliser, revenez au chinois simplifié ou copiez-les dans un brouillon de la langue actuelle depuis les paramètres des prompts, vérifiez-les puis enregistrez.

Après une mise à niveau, vous pouvez choisir « Conserver la configuration existante » ou « Ouvrir l’assistant de configuration ». Conserver la configuration n’active pas la sauvegarde automatique du jeu d’origine.

Modifiez la durée de conservation des journaux dans « Journaux d’application → Paramètres des journaux ».

## 21. Langues du projet

À la première ouverture d’un ancien projet, vérifiez la langue cible et la couche dans laquelle les modifications sont enregistrées. Confirmer la langue ne convertit pas les traductions. Prévisualisez les entrées concernées avant de décider de les migrer, de les archiver ou de les restaurer.

Corriger la langue de détection du texte source ne change pas la cible de la traduction. Les mises à jour de version, les réparations et l’importation de paquets conservent la cible du projet. L’importation entre projets nécessite la même langue cible. Le chinois simplifié et le chinois traditionnel ne permettent pas une importation directe de l’un vers l’autre. Si un ancien projet contient une couche de traduction non reconnue, sauvegardez-le, puis vérifiez la langue des traductions existantes dans le panneau des langues du projet. Une confirmation ne convertit pas les traductions existantes.

### Mode de langue du texte source

Détection automatique → Définir manuellement / Inconnue (mode prudent)

Une nouvelle détection actualise uniquement les résultats et les indices détectés hors ligne. Les langues verrouillées manuellement et les corrections manuelles sont conservées. Prévisualisez l’effet avant de changer de mode ou de langue.

Une correction sur une ligne prime sur une correction manuelle par fichier ou par scène, puis viennent les réglages du projet ou la détection automatique locale.

### Couche d’écriture active

L’identifiant de la couche active est sensible à la casse. Les anciennes couches en lecture seule peuvent être consultées et utilisées pour une migration. L’archivage et la restauration des couches inactives peuvent être prévisualisés.

- La migration ajoute uniquement les entrées non traduites à la couche active, sans écraser les traductions existantes ni les associations manuelles. Les entrées propres à la couche source et les anciens fichiers qui n’appartiennent pas à la couche cible restent en lecture seule et sont conservés.
- L’archivage retire uniquement de la table principale les anciennes lignes confirmées des couches inactives et conserve un instantané complet pour la restauration. La couche active n’est pas modifiée et une nouvelle analyse ordinaire n’effectue pas d’archivage.
- La restauration reprend, par lots, les identifiants d’origine, modèles, traductions, confirmations manuelles et références associées tels qu’ils figuraient dans l’instantané. Elle ne remplace pas les données ajoutées ultérieurement.

## 22. Vue d’ensemble du projet

Ouvrez le centre des tâches depuis la barre latérale de l’accueil. Dans un projet, ouvrez le centre des tâches depuis la barre du haut. La barre latérale du projet ne propose pas cet accès. Changez de thème dans la barre d’onglets et ouvrez les préférences pour consulter la version et rechercher des mises à jour.

Vérifications avant traduction → Révision des associations de noms / Révision des textes intégrés

Vérifiez d’abord les noms de personnages, la terminologie et le style, puis traduisez l’interface et les dialogues par lots. Vérifiez les polices, les variables et les balises avant l’exportation. Décompressez le jeu exporté et testez réellement les menus, les sauvegardes et les embranchements.

### Centre des tâches

Dans un projet, vous disposez d’une barre d’état et d’un panneau de tâches rétractable. Les tâches en arrière-plan continuent si vous revenez à l’accueil ou fermez l’onglet d’un projet.

Les anciennes tâches dont le rattachement à un projet est confirmé s’affichent en lecture seule dans ce projet. Si le projet d’origine ne peut pas être confirmé, vous pouvez consulter les enregistrements dans le centre des tâches de l’accueil.

Pour les étapes mesurables, la quantité traitée et le total s’affichent au-dessus de la barre de progression globale, par exemple `12/30` ou `80/200 MiB`.

Le journal sous la barre de progression indique l’heure de chaque étape, lot et résultat. L’application refuse toute nouvelle tâche ou modification courante incompatible avec une tâche en cours. Pendant que le modèle traduit, vous pouvez enregistrer vos traductions manuellement. Les opérations destructrices comme l’effacement en masse des traductions concernées sont alors bloquées. Réessayez une fois la tâche en cours terminée.

Une fois le navigateur fermé, les tâches se poursuivent tant que le service en arrière-plan fonctionne. Rouvrez l’interface pour consulter leur progression. L’arrêt du service interrompt les tâches.

Après un échec ou une interruption, vérifiez d’abord la tâche d’origine dans le centre des tâches. Si une nouvelle tentative est possible, seules les entrées inachevées dans le périmètre initial seront traitées. Si le périmètre ne peut pas être confirmé, revenez à la page d’origine et faites une nouvelle sélection. Les requêtes déjà envoyées peuvent encore être facturées.

### Statistiques d’utilisation

Les appels au modèle sont enregistrés localement dans `app.db`. Les détails des quelque 500 dernières requêtes peuvent contenir le texte du jeu et ses traductions. Partagez-les avec prudence. Effacer les détails supprime les requêtes et les réponses de tous les projets tout en conservant les totaux d’utilisation.

### Questions fréquentes

- **La liste des projets est vide après une mise à niveau.** Vérifiez dans « Chemins » le dossier de données et la connexion du disque externe. Conservez les dossiers d’avant et d’après la mise à niveau. Retrouvez l’emplacement de l’ancien projet avant toute migration. Ne remplacez pas les données d’origine par un dossier vide.
- **Des traductions existent, mais le jeu exporté affiche l’original.** Dans « Langues du projet », comparez l’identifiant de la couche active à celui du script, y compris la casse. Vérifiez ensuite les entrées non localisées et les avertissements sur les variables ou les balises. Sauvegardez et prévisualisez d’abord les entrées concernées pour éviter de payer une nouvelle traduction.
- **Une ancienne tâche n’a pas de bouton de nouvelle tentative.** Le périmètre initial peut manquer, le contenu du projet peut avoir changé ou il peut ne rester aucune entrée à traiter. Vérifiez d’abord les résultats enregistrés, puis revenez à la page d’origine et sélectionnez les entrées encore à traduire.
