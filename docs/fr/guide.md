# Outil de traduction pour Ren'Py · Guide d’utilisation

[README](README.md) · [Télécharger](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

Avec l’outil de traduction pour Ren'Py, importez un dossier de jeu ou un fichier ZIP dans un projet local, relisez les traductions, puis exportez une copie du jeu à tester.

> Importez uniquement des jeux auxquels vous faites confiance et que vous êtes autorisé à traiter. Les requêtes au modèle peuvent contenir du texte source, des traductions et du contexte, et entraîner des frais. Commencez par traduire un court extrait.

Configuration du modèle → Gestion des projets → Noms et personnages → Chaînes de l’interface → Dialogues → Configuration des polices → Exportation du jeu

## 1. Configuration du modèle

![Configuration du modèle](../screenshots/07-settings.png)

Choisissez un fournisseur ou configurez un point d’accès compatible de votre choix. Saisissez la clé et l’ID du modèle, puis vérifiez la fenêtre de contexte et la longueur maximale de sortie. Testez la connexion, enregistrez la configuration et activez-la.

La configuration active s’applique à tous les projets. La récupération de la liste des modèles consulte uniquement le catalogue. Renseignez les limites réelles du service. Le raisonnement peut consommer une partie du quota de sortie. Si la longueur maximale de sortie est vide après une mise à jour, renseignez-la de nouveau.

Les paramètres avancés permettent de régler la température et le mode de raisonnement. La mise en cache explicite est désactivée par défaut et ne fonctionne qu’avec certaines combinaisons de point d’accès et de modèle. L’écriture dans le cache ou le stockage des données peuvent être facturés.

`1 K = 1,024 Tokens` · `1 M = 1,048,576 Tokens`

## 2. Configuration des chemins

![Configuration des chemins](../screenshots/11-paths.png)

Le programme recherche le SDK correspondant à la version du moteur et tente de le télécharger s’il manque. Si une autre version est utilisée, consultez le journal de la tâche. Avant la migration, attendez la fin des tâches et sélectionnez un dossier vide. Laissez le programme ouvert pendant la migration.

`tools/` · `projects/` · `config/` · `data/` · `fonts/` · `backups/` · `exports/`

Avant de mettre le logiciel à niveau, exportez un paquet de projet, arrêtez le service en arrière-plan, puis copiez l’intégralité du dossier de données. Conservez une sauvegarde séparée des fichiers du jeu. Pour revenir en arrière, ouvrez la copie d’avant la mise à niveau avec l’ancienne version et conservez à part les traductions créées dans la version récente.

> Conservez une sauvegarde complète hors des deux dossiers et prévoyez assez d’espace pour une copie intégrale. L’application copie et vérifie les fichiers avant de changer de dossier, puis supprime uniquement les originaux identiques. Une mise à jour seule ne nécessite aucun déplacement.

## 3. Gestion des projets

![Gestion des projets](../screenshots/01-projects.png)

À la création du projet, choisissez l’une des 41 langues cibles. Par défaut, la langue cible suit celle de l’interface. Vous pouvez aussi la définir dans les préférences. Pour traduire dans une autre langue, créez un nouveau projet à partir du jeu d’origine.

Sélectionnez le dossier du jeu d’origine qui contient le sous-dossier game. Vous pouvez aussi importer un ZIP ou créer un projet à partir d’une sauvegarde. Si le code source est absent, unrpyc peut être nécessaire. Si une traduction vers la langue cible est détectée, vous pouvez la conserver, la retirer uniquement de la copie de travail ou annuler.

![Gestion des projets](../screenshots/08-new-project.png)

`.rpa` → `.rpyc` / `.rpy` → Ren'Py SDK → `game/tl/` → SQLite

Le paquet de projet conserve le travail de traduction. La sauvegarde du jeu d’origine sert aux réparations ou à la création d’un nouveau projet. Le jeu exporté sert aux essais. Ces trois éléments ont des usages distincts et ne sont pas interchangeables.

### Sauvegardes du jeu

La suppression du projet conserve la sauvegarde du jeu d’origine. Vous pouvez ajouter à un ancien projet une sauvegarde de la même version. Changer le dossier externe des sauvegardes laisse les anciennes sauvegardes à leur emplacement. Vérifiez les projets associés avant tout nettoyage.

`backups/originals/` · SHA-256

## 4. Noms et personnages

![Noms et personnages](../screenshots/02-names.png)

Fixez d’abord les noms traduits des personnages principaux. Les opérations groupées complètent uniquement les champs vides. L’option de conservation du nom d’origine s’applique aussi aux textes déjà associés. Effacer les noms traduits supprime les noms saisis manuellement pour les personnages sélectionnés. Effacer l’analyse supprime uniquement les profils.

### Révision des associations de noms

Comparez le texte source et la traduction, puis confirmez, créez l’association à la main ou ignorez l’entrée. Vous pouvez annuler les actions sur les entrées déjà traitées. La case d’en-tête sélectionne les résultats filtrés sur toutes les pages. Vérifiez le nombre d’entrées avant de valider.

Vérifiez d’abord le périmètre de la révision et le traitement des résultats existants. Pour la révision des noms de personnages, vous pouvez générer seulement des suggestions ou appliquer automatiquement les résultats qui répondent aux critères. L’annulation d’un lot conserve les modifications ultérieures.

> Importez uniquement des jeux auxquels vous faites confiance et que vous êtes autorisé à traiter. Les requêtes au modèle peuvent contenir du texte source, des traductions et du contexte, et entraîner des frais. Commencez par traduire un court extrait.

## 5. Chaînes de l’interface

![Chaînes de l’interface](../screenshots/03-strings.png)

Recherchez dans le texte source ou traduit. La case d’en-tête sélectionne la page courante et le menu permet de sélectionner tous les résultats filtrés. La traduction de la sélection complète uniquement les champs vides. Cliquez sur une traduction pour la modifier et appuyez sur Ctrl/⌘+Enter pour l’enregistrer. Avant un remplacement groupé, vérifiez les variables et les balises dans l’aperçu.

### Textes intégrés

L’analyse locale ne sollicite pas le modèle. Vérifiez le code source pour éviter de prendre des clés de logique interne pour du texte affiché. La révision par l’IA transmet le code concerné. L’application des résultats de l’extraction traite toutes les entrées en attente, indépendamment du filtre actif.

Après un échec ou une interruption, consultez d’abord la tâche d’origine dans le centre des tâches. Si elle peut être relancée, seules les entrées inachevées de la sélection initiale seront traitées. Si cette sélection ne peut pas être confirmée, revenez à la page d’origine et sélectionnez de nouveau les entrées. Les requêtes déjà envoyées peuvent encore être facturées.

## 6. Dialogues

![Dialogues](../screenshots/04-dialogue.png)

Filtrez par personnage et utilisez le menu Plus pour rédiger ou générer un guide de style. Le mode approfondi utilise toutes les références. Le mode léger conserve les termes, les noms et les suggestions de traduction. Le mode exclusivement par lots se passe de documents de référence.

### Réglages fins et arrêt

Le nombre d’entrées de référence peut être réglé dans la plage 0–200. Pour chaque lot, seul le contexte qui précède la première entrée est utilisé et la taille du lot s’ajuste automatiquement. Si vous choisissez de vous arrêter à la fin du lot en cours, l’application attend les réponses aux requêtes déjà envoyées et enregistre les traductions valides.

Après un échec ou une interruption, consultez d’abord la tâche d’origine dans le centre des tâches. Si elle peut être relancée, seules les entrées inachevées de la sélection initiale seront traitées. Si cette sélection ne peut pas être confirmée, revenez à la page d’origine et sélectionnez de nouveau les entrées. Les requêtes déjà envoyées peuvent encore être facturées.

## 7. Glossaire

![Glossaire](../screenshots/05-glossary.png)

Ajoutez le texte source, la traduction et le type. Filtrez par provenance et cliquez sur une traduction pour la réviser. Si vous sélectionnez des termes sur plusieurs pages, l’effacement retire uniquement les traductions et la suppression retire définitivement les termes sélectionnés.

Lorsque le glossaire est activé, les termes pertinents peuvent servir de référence pour les prochaines traductions. La modification des termes ne réécrit pas les traductions existantes.

## 8. Exportation et importation des traductions

Vous pouvez exporter au format Excel, Word, TXT ou JSON. À la réimportation d’un JSON, les entrées sont mises en correspondance d’après le texte source. Saisissez les traductions ligne par ligne dans le document Word prévu à cet effet, en conservant le type, le périmètre, le nombre de lignes et l’ordre. L’importation entre projets exige la même langue cible. Consultez d’abord l’aperçu des conflits.

`exports/<project>/` · `.xlsx` · `.docx` · `.txt` · `.json`

Le paquet de projet conserve le travail de traduction. La sauvegarde du jeu d’origine sert aux réparations ou à la création d’un nouveau projet. Le jeu exporté sert aux essais. Ces trois éléments ont des usages distincts et ne sont pas interchangeables.

## 9. Carte des embranchements de l’intrigue

![Carte des embranchements de l’intrigue](../screenshots/09-story-graph.png)

Une fois la carte générée, vous pouvez déplier des branches, rechercher des scènes ou accéder directement aux fins. Régénérer la carte peut solliciter à nouveau le modèle. Certains sauts dynamiques peuvent manquer. Les résumés de l’IA sont fournis à titre indicatif. Le rendu expérimental par le moteur exécute le code du jeu. Activez-le uniquement pour les jeux de confiance.

## 10. Carte des relations entre personnages

![Carte des relations entre personnages](../screenshots/10-relations.png)

Filtrez par faction ou consultez les apparitions communes. L’IA peut se tromper en déduisant des relations et vous pouvez en ajouter manuellement. La régénération conserve les relations ajoutées à la main. Le réglage du rendu par le moteur est commun avec la carte de l’intrigue.

## 11. Exportation du jeu

![Exportation du jeu](../screenshots/06-export.png)

Ajoutez d’abord les polices, puis vérifiez les éléments non traduits et les avertissements d’exportation. Selon les possibilités offertes par le jeu, choisissez la langue par défaut, une commande flottante ou un bouton intégré. Si le jeu dispose déjà d’un menu de langues, utilisez-le pour vérifier le résultat après l’exportation.

Corrigez les variables ou balises endommagées dans chaque entrée concernée. Sinon, le texte source de ces entrées sera conservé à l’exportation. En cas de conflit avec un terme ou un nom de personnage identique, la traduction de l’entrée est prioritaire.

Les erreurs de compilation sont vérifiées à l’exportation. La correction automatique peut solliciter le modèle, réécrire des traductions ou ignorer du texte intégré qui pose problème. Si l’exportation échoue toujours, repérez le script concerné dans le journal de la tâche et vérifiez-le.

`exports/<project>/<project>-translated.zip`

Vérifiez d’abord les noms de personnages, la terminologie et le style, puis traduisez l’interface et les dialogues par lots. Vérifiez les polices, les variables et les balises avant l’exportation. Décompressez le jeu exporté et testez les menus, les sauvegardes et les embranchements dans le jeu lui-même.

## 12. Mise à jour de la version et réparation du projet

Quand une nouvelle version du jeu est disponible, choisissez Mettre à jour la version, fournissez la nouvelle version originale du jeu et consultez le rapport. Les mises à jour ordinaires de l’application migrent automatiquement la base de données du projet. Si un ancien projet pose problème à l’exportation, réparez-le avec le jeu original de la même version ou la sauvegarde associée. Évitez les paquets exportés déjà traduits.

### Mise à niveau et retour à une version antérieure

Avant de mettre le logiciel à niveau, exportez un paquet de projet, arrêtez le service en arrière-plan, puis copiez l’intégralité du dossier de données. Conservez une sauvegarde séparée des fichiers du jeu. Pour revenir en arrière, ouvrez la copie d’avant la mise à niveau avec l’ancienne version et conservez à part les traductions créées dans la version récente.

> Vous pouvez choisir la langue d’installation. Par défaut, la première installation reprend la langue d’affichage de Windows ou, à défaut, l’anglais. Les mises à jour proposent le dernier choix et la désinstallation utilise la langue d’installation. Sous Windows, la désinstallation conserve les données par défaut. En mode interactif, vous pouvez confirmer la suppression des données de l’application dans le dossier indiqué, y compris les projets et les sauvegardes locales. La désinstallation silencieuse conserve toujours les données.

**Windows · v0.1.0–v0.5.16**　Sous Windows, la désinstallation supprime tout le dossier d’installation. Conservez vos données et sauvegardes ailleurs.

À la première ouverture d’un ancien projet, vérifiez la langue cible et la couche dans laquelle les modifications sont enregistrées. Confirmer la langue ne convertit pas les traductions. Prévisualisez les entrées concernées avant de décider de les migrer, de les archiver ou de les restaurer.

## 13. Paramètres des prompts

Les modèles de prompts du projet priment sur les modèles globaux. La langue de l’interface détermine le jeu de modèles utilisé. Les anciennes personnalisations en chinois simplifié restent disponibles sous cette langue. Si la variable de destination manque, vérifiez le modèle avant de confirmer son maintien ou de passer au modèle intégré. L’aperçu hors ligne utilise des exemples synthétiques.

`[[target_language]]` · `[[target_language_rules]]`

`[[text]]` · `[[?x]]` · `submit_translations`

## 14. Journal de l’application

Filtrez par mot-clé, niveau ou module. Les paramètres du journal permettent d’exporter un dossier de diagnostic dont les données sensibles sont masquées ou d’activer temporairement la journalisation détaillée. Le délai de conservation par défaut est de 30 jours. Le raccourcir supprime définitivement les journaux arrivés à expiration. Les journaux des requêtes au modèle sont gérés séparément.

`logs/` · `app.log`

### Journal des requêtes

Les détails des quelque 500 dernières requêtes peuvent contenir les textes d’origine et leurs traductions. Effacer les détails supprime les requêtes et les réponses de tous les projets et conserve les totaux d’utilisation.

## 15. Tâches planifiées

Sélectionnez le projet et le périmètre, puis définissez un compte à rebours, une heure ou une plage horaire. Une plage peut dépasser minuit. À la fin de la plage, les tâches en cours sont annulées. Les exécutions manquées pendant l’arrêt du service ne sont pas rattrapées. Si un modèle de prompt attend une confirmation, vérifiez-le manuellement avant de démarrer.

`23:00–05:00`

Une fois le navigateur fermé, les tâches se poursuivent tant que le service en arrière-plan fonctionne. Rouvrez l’interface pour consulter leur progression. L’arrêt du service interrompt les tâches.

Après un échec ou une interruption, consultez d’abord la tâche d’origine dans le centre des tâches. Si elle peut être relancée, seules les entrées inachevées de la sélection initiale seront traitées. Si cette sélection ne peut pas être confirmée, revenez à la page d’origine et sélectionnez de nouveau les entrées. Les requêtes déjà envoyées peuvent encore être facturées.

## 16. Connexion MCP

![Connexion MCP](../screenshots/12-mcp.png)

Après activation, copiez l’adresse effective du point de terminaison et choisissez Streamable HTTP dans le client. Reconnectez-vous après avoir basculé entre la sélection d’outils et le jeu complet. Le jeton protège uniquement le point de terminaison MCP. L’API web locale reste en dehors de cette protection. Autorisez uniquement les clients de confiance.

`http://127.0.0.1:7861/mcp/` · `Authorization: Bearer <token>` · `/api`

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

`start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`succeeded` → `result` → `path` / `download_url`

## 17. Polices dans l’application

Ajoutez des polices qui contiennent les caractères de la langue cible et dont la redistribution est autorisée. Vous pouvez sélectionner plusieurs fichiers à la fois. Si aucune police n’est disponible, l’exportation s’arrête. Avant de supprimer une police, vérifiez quels projets l’utilisent.

`fonts/` · `.ttf` · `.otf` · `.ttc`

## 18. Configuration des polices

Définissez la police de remplacement par défaut du projet courant. Vous pouvez aussi conserver chaque police d’origine ou lui attribuer une autre police. Après toute modification, exportez de nouveau et vérifiez dans le jeu les caractères manquants, les ligatures, les retours à la ligne et la disposition de droite à gauche.

Vérifiez d’abord les noms de personnages, la terminologie et le style, puis traduisez l’interface et les dialogues par lots. Vérifiez les polices, les variables et les balises avant l’exportation. Décompressez le jeu exporté et testez les menus, les sauvegardes et les embranchements dans le jeu lui-même.

## 19. Statistiques d’utilisation

Filtrez par période, projet, fournisseur et modèle. Cliquez sur une requête pour voir ses détails. Fixez les prix par million de jetons. Un champ vide indique un prix inconnu et zéro indique la gratuité. Vous pouvez définir des tarifs par plage horaire. Le recalcul des coûts historiques exige une confirmation distincte.

### Journal des requêtes

Les détails des quelque 500 dernières requêtes peuvent contenir les textes d’origine et leurs traductions. Effacer les détails supprime les requêtes et les réponses de tous les projets et conserve les totaux d’utilisation.

`data/app.db`

> Après une mise à niveau depuis la v0.5.16, les détails conservés des anciennes requêtes restent consultables, sans être intégrés aux totaux. Vérifiez les frais passés sur les factures du fournisseur.

## 20. Préférences

Par défaut, l’application suit la langue du système, qui influe aussi sur les prompts et les nouvelles analyses. Changer la langue de l’interface conserve les traductions existantes. Les préférences sont enregistrées automatiquement. En cas d’échec, vous pouvez réessayer. La migration du dossier de données exige une confirmation distincte.

À la création du projet, choisissez l’une des 41 langues cibles. Par défaut, la langue cible suit celle de l’interface. Vous pouvez aussi la définir dans les préférences. Pour traduire dans une autre langue, créez un nouveau projet à partir du jeu d’origine.

## 21. Langues du projet

La langue source peut être détectée automatiquement ou définie à la main. Une correction sur une ligne prime sur les réglages du fichier et de la scène. La couche de traduction dans laquelle les données sont écrites est sensible à la casse. La migration complète uniquement les champs vides et conserve les associations manuelles. Après l’archivage des couches inactives, vous pouvez prévisualiser leur restauration par lot.

À la première ouverture d’un ancien projet, vérifiez la langue cible et la couche dans laquelle les modifications sont enregistrées. Confirmer la langue ne convertit pas les traductions. Prévisualisez les entrées concernées avant de décider de les migrer, de les archiver ou de les restaurer.

`game/tl/chinese/` · `game/tl/tchinese/`

## 22. Vue d’ensemble du projet

Consultez l’avancement de la traduction et les étapes suivantes proposées. Depuis les vérifications avant traduction, accédez à l’association des noms ou à la révision des textes intégrés. Le menu Aide permet de rouvrir le guide de prise en main à tout moment.

Vérifiez d’abord les noms de personnages, la terminologie et le style, puis traduisez l’interface et les dialogues par lots. Vérifiez les polices, les variables et les balises avant l’exportation. Décompressez le jeu exporté et testez les menus, les sauvegardes et les embranchements dans le jeu lui-même.

### Centre des tâches

Actualisez la page pour consulter de nouveau les tâches. Lorsqu’une confirmation est requise, ouvrez la tâche concernée et vérifiez le problème avant de poursuivre.

Une fois le navigateur fermé, les tâches se poursuivent tant que le service en arrière-plan fonctionne. Rouvrez l’interface pour consulter leur progression. L’arrêt du service interrompt les tâches.

Après un échec ou une interruption, consultez d’abord la tâche d’origine dans le centre des tâches. Si elle peut être relancée, seules les entrées inachevées de la sélection initiale seront traitées. Si cette sélection ne peut pas être confirmée, revenez à la page d’origine et sélectionnez de nouveau les entrées. Les requêtes déjà envoyées peuvent encore être facturées.
