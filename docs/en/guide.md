# Ren'Py Translator · User guide

[README](README.md) · [Releases](https://github.com/yschdxm/renpy-translator/releases) · [简体中文 / Languages](../使用说明.md)

**Import**　PC ZIP · macOS .app ZIP · Android APK (+ OBB / Split APK / RPA) · XAPK · APKS · ZIP (ZIP / APK + RPA)

A ZIP can contain folders, a nested game ZIP or an APK with its RPA files. You can also select separate RPA files alongside the main package. If several games or platforms are detected, extract the outer ZIP and select just one edition.

Original package for the target platform, same version (optional) · ZIP / APK / XAPK / APKS

**Export**　PC ZIP (Windows + Linux) · macOS .app ZIP · Android APK (Experimental)

Use Ren'Py Translator to import a game folder or ZIP file into a local project, review the translations, and export a copy of the game for testing.

Import only games you trust and have permission to process. Model requests may contain source text, translations, and context, and may incur charges. Start with a small test translation.

**Getting started**　Choose the interface language in Preferences, then test the connection in Models. The “?” beside a page title opens the matching chapter. Screenshots show where controls are located; button labels follow the current interface.

Models → New Project → Characters → UI Strings → Dialogue → Font Config → Export Game

## 1. Models

Home → Settings → Models

![Models](../screenshots/07-settings.png)

Choose a provider or specify a custom compatible endpoint. Enter the key and model ID, and check the context window and maximum output length. Test the connection, save the configuration, and activate it.

Click “Fetch Model List” to retrieve the models available to your account and add them to the drop-down. This request reads the model catalog without sending any text for translation. For platforms with many models, such as SiliconFlow and OpenRouter, you can fetch the model list online and choose a model. Select “Custom OpenAI-compatible endpoint” to enter the Base URL and model ID manually for gateways that need custom settings.

- **Context window** The total context window available from the model service (1 K = 1,024 tokens, 1 M = 1,048,576 tokens). For local models, enter the context length actually loaded.
- **Maximum output length** Maximum output tokens per request, including any thinking tokens the provider counts toward the limit. This value caps generation and guides dynamic batch sizing.
- Reasoning tokens count toward the maximum output length. This setting applies to all translation and review features.

In advanced settings, you can adjust temperature and reasoning mode. Explicit caching is off by default and is available only for certain endpoint and model combinations. Cache writes or storage may incur charges.

Only reasoning modes explicitly supported by the current model are available. Unverified models use their default behavior.

The active configuration applies to all projects. See “Paths” (Chapter 2) for the Ren'Py SDK and data folder, “MCP Access” (Chapter 16) for connecting AI coding assistants, and “Usage” (Chapter 19) for usage statistics.

> Check the model limits and unit prices after switching providers or models. The app converts older context window values stored in K to tokens. Older versions used 1000 to indicate an unspecified output limit; after upgrading, that value is left blank so you can fill in your model's actual limit. In the new version, you can explicitly enter 1000.

## 2. Paths

![Paths](../screenshots/11-paths.png)

### Ren'Py SDK

When creating, updating, or exporting a project, the app looks for an SDK that exactly matches the game's engine version and downloads it if missing. If that version is unavailable, the app uses the latest release within that major version and notes this in the task log. Every SDK is installed under tools/ in the data folder.

### Data folder

Storage location for all projects, settings, logs, exports, and other data. Before migrating, wait for running tasks to finish, save a separate full copy, and choose an empty directory. Do not stop the service during migration. Changing the external original-game backup location does not move existing backups.

Before upgrading, export a project package, stop the background service, and copy the entire data folder. Keep a separate backup of the game files outside the data folder. To roll back, open the pre-upgrade copy with the older version and keep any translations created in the newer version separately.

> Back up all data outside both folders and allow enough space for a full copy. The app copies and verifies files before switching folders, then removes only matching originals. An app update alone does not require a move.

## 3. Project management

![Project management](../screenshots/01-projects.png)

Before repairing or updating a project, save your edits and close its tabs in all windows.

Use Home to manage projects, configure models, and check usage and application logs. From the project library on Home, you can open several projects at once and work on each in a separate tab.

To view two projects side by side, drag a project tab out of the window or press `Ctrl+Shift+M`. Press `Ctrl+Shift+Alt+M` to return the active tab to the main window. If the new window fails to open, the original tab stays open. The tab follows the pointer as you drag it.

Projects use the global model by default. Choose a different configuration under “Translation Mode” in the project. If you delete that configuration, select another before sending new requests.

Drag a project tab onto another window’s tab bar to move it there. A secondary window closes automatically when you move or close its last tab. Local drafts are saved automatically. Select Save to apply your edits to the project. Use Draft · Export in the project library to retrieve local drafts, including those kept when deleting a project. Over a LAN, drafts stay in the current browser session only.

The project package preserves your translation work. The original game backup is for repairs or for creating another project. The exported game is for testing. These three serve different purposes and cannot replace one another.

### New Project

![New Project](../screenshots/08-new-project.png)

Choose one of 41 target languages when creating a project. The default target follows the interface language. You can set a different default in Preferences. To translate into a different language, create a new project from the original game.

Choose the original game folder containing the `game/` subfolder, a ZIP file, or an original game backup. You can import existing project packages from the project library. When creating a project, the app unpacks `.rpa` archives as needed, runs unrpyc on `.rpyc` files that lack source code, then uses the Ren'Py SDK to generate translation templates and import them into SQLite. The Windows release includes the decompiler components.

If a background task finds existing translations while creating or updating a project, a confirmation dialog opens again.

When creating or updating a project, the app recognizes common aliases for all 41 target languages. For example, `chinese` and `schinese` both mean Simplified Chinese. If “Existing translations found” lists a single confirmed target translation, choose **Import existing translations**, **Delete translation and retranslate**, or **Cancel**.

For multiple translations, preview them, check the ones you want, then click **Import selected translations**. For a regional variant or unknown identifier, check the box only after verifying that the translation suits the current target language. If there’s no clear match, choose **Skip import**. If source comments are missing, the app uses the game’s templates to recover matching dialogue translations.

Deletion is available only when the folder clearly belongs to the target translation. It removes only that translation from the game copy and regenerates the templates. The original game, other languages and manual translations in the project stay intact. None of these actions automatically sends paid requests.

Correcting the detected source language leaves the translation target unchanged. Updates, repairs, and imported project packages retain the original target. Cross-project imports require matching target languages. You can't import directly between Simplified and Traditional Chinese projects. If an older project has an unrecognized translation layer, back it up first, then verify the language of existing translations in the project language panel. Confirmation does not convert existing translations.

### Backups

“Game Backup” saves the original game files before processing. “Export Project Package” saves the translation project without the original game backup.
You can enable backups separately for project creation and updates. An uncompressed ZIP backup takes about as much space as the game. Uploading a ZIP also requires temporary space for extraction.
The default location is inside the data folder at `backups/originals`. You can choose an external folder instead. Changing the location won't move existing external backups.
Only one copy of each unique archive is kept. If project creation or an update didn't finish, look under “Unlinked” for completed backups.

- For older projects, click “Add Project Backup”, select the project, and provide the original game folder or ZIP for the same version.
- “Repair Project” preselects the linked backup and verifies its SHA-256 checksum before use. You can also choose “Create Project from Backup.” Verification and extraction show the amount of data processed and the total backup size.
- Deleting a project keeps the original game backup. By default, the app keeps the two most recent historical versions and marks older ones “Eligible for cleanup”. Before cleanup, check all linked projects, select the backups to remove, and confirm deletion. Deleting an original game backup leaves translations intact.
- If backup verification fails, provide the original game again. If the source contains symbolic links or directory junctions, keep your own copy and turn off backup for this run.

### Project management

Returning to Home or closing a project tab leaves background tasks running. Before updating, renaming, or deleting a project, save your changes and close its tab.

| Button | Description |
|---|---|
| Open | Open the project in its own tab or switch to its existing tab |
| Rename | Rename project without changing the target language |
| Update project | Update your project in place when a new game version comes out (see “Update project / Repair project” below) |
| Repair project | After upgrading the app, refresh an older project from the original game while keeping existing translation data |
| Export | Export a project package (for backup/migration, use “Import Project” on another computer) |
| Delete | Delete project data (leave the original game intact) |

## 4. Characters

![Characters](../screenshots/02-names.png)

Name translation and character analysis use project terms from both dialogue and UI strings. They exclude the built-in UI string reference.

You can add names and character analysis as you go. Translation can start before every character is ready. Set the main characters' translated names first to keep them consistent.

- **Process characters in batches** Check the characters to process. Click “Translate Selected” at the top (it shows the number selected), then choose “Translate and Analyze”, “Translate Names Only”, or “Analyze Only”. The header checkbox affects only this page. Choose “Select All Filtered Results” from the adjacent menu to include other pages. Characters without display names cannot be selected. Selections carry across pages. Changing the search or filters clears them. Click “Clear Selection” or press Esc to restore the full menu. Batch actions fill in missing information only. Existing name translations, “Keep Original Name” settings, and character profiles are preserved.

- **Clear translation** Clears the translated names of the selected characters, including manual translations. The Keep original name toggle, analysis, and existing dialogue translations remain unchanged.
- **Clear analysis** Clears the analysis profiles of the selected characters. Translated names and existing dialogue translations remain unchanged.

Select all members of the same-name group before clearing the translation.

**Possible note**　Filter saved names to check for added notes about variables. New names flagged by this check are discarded without automatic retry.

**Translation check**　On Characters, UI Strings and Dialogue, the check covers only translated entries. Overview shows how many entries need attention. Edit and save the translation, or ignore a warning or informational message. Errors cannot be ignored. Changes to the source or translation trigger a new check. Select entries and confirm “Retranslate with AI” to generate drafts only. Charges may apply. Export runs a final safety check.

### Keep original name

Existing translated names are kept. Linked dialogue and strings follow this switch. In older projects, confirm links in “Review name links”.

Newly translated dialogue and UI strings link to names the app can identify unambiguously. Changing a translated name or toggling the setting updates linked text. If you replace a name with a nickname in one place, you can keep that wording there. If you've already exported the game, export it again to see the change.

Same as original name → Convert legacy “Keep original name” settings

After filtering, select only the characters to convert, and exclude manually entered names that should stay as they are. Confirming clears these matching translated names, turns on “Keep original name” for them, and links existing translations throughout the project.

### Review name links

By default, the app filters out lowercase common words such as `you` and `woman` before checking for duplicate names. For scripts without letter case, it checks local forms of address and word boundaries.

By default, a generic label found only in the translation does not trigger a line review. The app also checks the following text to identify pronouns at the start of a sentence. If a label is a character’s name, mark it as a proper name.

Some descriptive labels, occupations and media labels found only in translation are grouped by character. Check the examples and confirm automatic handling to review individual lines. You can filter pending lines by character. A unique matching translation can suggest a link for a name that is also a common word or differs only in article capitalization. Check the suggestion before confirming. Known names found only in the translation are highlighted in orange for review.

When looking for possible new names, the app filters out common function words, shouts in all caps and generic labels. It doesn’t use capitalization to infer names in German or in scripts without letter case. Under “Characters and forms of address”, the app uses the source language to distinguish occupations from other forms of address and generic labels. Pronouns and group labels don’t count as occupations.

You can jump directly from Overview to entries that need assessment. If multiple characters read their names from the same variable, specify whose translated name to use in the text under “Characters and forms of address”; the characters remain separate.

1. In **Ready to link**, select a sentence on the left. On the right, compare the source text, current translation, and link preview. Confirming a sentence moves you to the next one.
2. Open **Needs assessment** to see why the line was flagged and read the surrounding text. If the name does refer to a character, click **Link manually**, choose a character and enter the name exactly as it appears in the line. Choose an occurrence only if the same text appears more than once. Saving replaces all links in this line. For common words or nicknames you don't want linked, click **Ignore this line**.
3. **Suggested for exclusion** This list groups entries that AI identified with high confidence as common words, pronouns, or omissions. Select entries, then click **Ignore selected**. **Conflicts found** This list groups possible mistranslations and invalid links. Review them before deciding what to do.
4. **Other clues** Includes text with no known character matches. **Processed** Review linked and ignored sentences here. “Unlink and Ignore” restores the saved translation.

Processed → Undo selected

Under **Processed**, filter by **Ignored**, select a line, and click **Undo ignore**. The app restores the previous link if it is still valid and the text hasn't changed. If an older version didn't save the links, a linked character is no longer valid, or the text has changed, the app keeps the current text and matches names again.

Row selections carry across pages. The header checkbox affects only this page. “Select All Filtered Results” next to it covers every page. When you select entries, AI review defaults to your selection. Before starting an AI review, check the number of entries to send, how existing results will be handled, and the token budget under advanced options. For name review, you can request suggestions only or automatically apply qualifying results. Undoing a batch preserves later edits.

- Suggestions only
- Balanced (recommended) · High-confidence results are applied automatically. Others remain suggestions or await manual review.
- Apply automatically · Automatically apply changes that pass the safety checks. You can still undo each batch.

After a failure or interruption, check the original task in the Task Center first. If you can retry the task, it processes only unfinished entries from the original selection. If you cannot confirm what was included, return to the original page and select the entries again. Requests already sent may still incur charges.

## 5. UI Strings

![UI Strings](../screenshots/03-strings.png)

Start translation → Translate all remaining entries / Translate filtered results / Translate this page

- **Click a translation in the table** to open the multiline editor with the source text alongside it. Press Enter for a new line. Click Save or press Ctrl/⌘+Enter to save. If saving fails, your draft is kept. Cancel discards these edits.
- **Translate or clear selected entries** Row selections carry across pages. The header checkbox affects only this page. “Select All Filtered Results” next to it covers every page. Click “Translate Selected” and confirm to translate only the untranslated entries in your selection. Existing translations are preserved. To retranslate, check your selection first, then click “Clear Selected Translations” and confirm.
- **Find and replace translations**: Replace literal, case-sensitive matches in translations across all pages of the filtered results. Preview the number of matching entries, total occurrences, and before-and-after comparisons for the first 30 entries. Confirm to apply. The source text stays unchanged. If any affected translations change after the preview, you'll need to preview again. Replacements can match variables/tags in translations, so check the preview carefully.
- Click “Translate with AI” on a row to retranslate that entry, or “Context” to see where it appears in the source code.

### Embedded text review

The project creation task shows progress as it scans embedded text and matches names. Both steps run locally without a model and finish before the project opens. After a version update, the app scans embedded text in the background using local rules. No model is called. Check progress on the Overview page or open **Embedded text review** from the Strings page. For older projects or projects with manually edited source code, click **Rescan**.

After rescanning an older project, you can review fixed text passed across scripts to the UI, such as SMS message text, reply options, and list headings. Confirm that the text is meant for display before applying the changes. These fixed arguments go only into the translation table. Leave jump targets, resource names, and values used in game logic unchanged. The scan excludes text in images.

1. Select text on the left to see the reasons for the decision, the surrounding source code, and how to apply it on the right. Filter by text, file, or type.
2. **Suggested for extraction** You can add filtered results across multiple pages. **Needs assessment** Review entries manually or ask AI for an initial review as needed. Text used only for resources or game logic and marked to skip goes under **Suggested for skipping**. Text under **Risks found** may be used both on screen and in game logic. Check the source code. You can select entries across pages to skip them or add them to the pending list. Adding flagged entries triggers an extra warning.
3. **Add to pending changes** and **Skip** will be saved automatically. Open **Pending changes** to review the list or remove candidates. Clicking **Extract selected** applies all pending items regardless of filters. New entries will appear on the Strings page once the task succeeds.
4. Under **Processed**, filter by Extracted or Skipped, select entries, then click **Undo selected**. You can mix selections across categories and pages. Undoing extraction rebuilds the translation table and preserves existing strings and translations. Identical text elsewhere may still be affected.

Translation table matching leaves scripts intact. Source translation markers and dynamic text templates are rewritten only in the exported copy. AI review sends candidates and related source code after you confirm the scope.

## 6. Dialogue

![Dialogue](../screenshots/04-dialogue.png)

Start translation → Translate all remaining entries / Translate filtered results / Translate this page or select a specific character. Select entries and click “Translate selected” to fill only the untranslated items in your selection. Click a translation to edit it manually, and press Ctrl/⌘+Enter to save.

You can add names and character analysis as you go. Translation can start before every character is ready. Set the main characters' translated names first to keep them consistent.

### Translation Mode

- Deep · Full: Character profiles + term extraction + style guide + context (quality first)
- Lightweight · Glossary + Name list + Translation tips only
- Batch only · Process only the current batch without adding reference material.

### Style guide

Write a style guide yourself or let AI generate one from a sample of dialogue. Save the guide and enable it under “Fine-tune” to include it in translation requests.

### Fine-tune

- **Dialogue context lines** can be set from 0 to 200. For a single line, the app takes context from before and after that line. For a batch, it takes context only from before the first line in the batch. The app uses fewer context lines if space is limited. Set the value to 0 to omit context lines. These lines are supplied for reference only.
- **Batch size** adjusts automatically based on the context window, maximum output length, and actual text length.

- **Context**: Check the line's script label and surrounding dialogue to help determine the tone

Choose “Stop after this batch” to wait for requests already sent, save their results, and stop starting new batches or retries. “Abort now” disconnects pending requests, but the provider may still charge you.

After a failure or interruption, check the original task in the Task Center first. If you can retry the task, it processes only unfinished entries from the original selection. If you cannot confirm what was included, return to the original page and select the entries again. Requests already sent may still incur charges.

If a response stream drops during batch translation of dialogue or UI text, the app retries automatically. Each request gets up to 3 attempts in total and may incur repeat charges. A timeout while waiting for the first response or further output still stops the task.

## 7. Glossary

![Glossary](../screenshots/05-glossary.png)

The glossary contains game terms such as locations, items and skills. Buttons, menus and other interface text are UI strings. Translate interface text on the UI Strings page (section 5). Game terms extracted from that text are managed here. The glossary includes terms from all extraction sources. Editing a reference leaves existing translations unchanged.

- **Add** a term by entering the source text (required), its translation and the extraction source (Dialogue, UI Strings or Unspecified).
- **Entry method** shows whether a term came from AI, manual entry, an import or name review.
- **Search**: Search for approximate matches in the source text or translation. Click the “Source Text”, “Translation”, “Entry method”, or “Created” column header to sort.
- **Click a translation to edit it**: Click any term the AI mistranslated to correct it. The change applies to all subsequent translations.
- **Delete** prompts you to confirm before removing the term.

Row selections carry across pages. The header checkbox affects only this page. “Select All Filtered Results” next to it covers every page.

- **Clear selected translations**　Only the selected translations will be cleared. The source text, extraction source and entry method will be kept.
- **Delete selected entries** Permanently deletes the selected entries and their translations. This action cannot be undone.

## 8. Export / Import

The toolbars on the Dialogue Translation, String Translation, Name Translation, and Glossary pages all include **Export** and **Import** buttons. The Dialogue, Strings, and Names pages also have **Import from another project** (see below).

**Export**: Choose what to export (any combination of the four categories, with the current page's category preselected), the format, and the columns to include. Files are saved to `exports/<project>/`. In the dialog, you can download the file or open its folder:

- **Excel (.xlsx)**: One worksheet per category, with bold headers and the first row frozen
- **Word (.docx)**: One section and one table per category
- **Translate a Word document (.docx)**: Source text only, one entry per line, with nothing else included. Send it to a translator, then import the translated file (see Import below)
- **Text (.txt)**: Plain text organized into sections. Opens directly in Windows Notepad.
- **JSON (.json)**: Structured data for processing in other software or importing back into the app

On the Dialogue and Strings pages, choose “Current filtered results only” to export entries matching the current filters, character, and search terms.

**Import**: Select a file to write translations back immediately and see counts by category, including unmatched entries:

- **JSON** (the format this app exports): Entries are matched by source text, regardless of order. The import updates every entry with matching source text and adds terms missing from the glossary.
- **Word document for translation**: The translator replaces each source line with its translation. On import, lines are matched to database entries in order. **The content type and scope you import must exactly match those used for export**. A line count mismatch will cause an error. Lines identical to the source are treated as untranslated and skipped. ⚠️ Choosing the wrong type or scope can misalign translations. Check both before importing.

**Import from another project** (Dialogue/Strings/Names pages): Games in the same series and remakes often share long passages of text. Reuse translations from another project in three steps: choose a source project and content type → preview the groups → confirm the import:

- **Ready to import**: Untranslated entries in the current project, selected by default
- **Conflict**: When translations differ, compare each entry (source text / current translation / source project translation) and choose “Use source version” or “Keep current”. You can also apply a choice in bulk.
- **Possible match**: For similar source lines with substantial changes beyond variable names or markers, the app shows a similarity score. These entries are excluded by default and **always require manual confirmation**.
- Entries with identical translations are skipped automatically. Import takes two steps. If the project data changes after the preview, run the preview again before confirming.

## 9. Branch Graph

![Branch Graph](../screenshots/09-story-graph.png)

> ⚠️ **This experimental feature has not been fully tested. Results may be inaccurate.** The story graph combines static script analysis with AI-generated summaries. In complex games, the app can use only static analysis to reconstruct dynamic jumps such as event pools or procedural navigation. **The graph may omit branches, misplace scenes, or misidentify endings.** Use it as a translation aid and verify story details in the game.

The app analyzes game scripts without running them and maps the story by scene. Each scene appears as a card (AI-generated summary title, scene thumbnail, characters present, and color-coded translation progress: green=complete / yellow=partial / gray=untranslated). Lines between cards represent jumps in the story.

- **Build story graph**: The app analyzes scripts, generates AI summaries for each scene, and creates thumbnails. The first build may take a while. **Rebuild** runs the full analysis again. **Incremental update** adds only new content without rerunning AI.
- **Expand one level at a time**: Click `+` on the right side of a card to expand the next branches. **Search** matches titles, summaries, or labels and automatically expands the shortest path to a match. Choose an ending from **Jump to ending** to center it and expand the path.
- **Filter by file** narrows the view. Use **Unresolved jumps** to show or hide dynamic links that static analysis could not resolve.
- **Change thumbnail**: Each scene has several candidate frames. Choose one on the scene card.

**Engine rendering (experimental)**: The switch at the top of the page also controls the character relationship graph. Changing it on either page affects both.

> ⚠️ **Engine rendering is highly experimental and may not work as expected**: The sandbox replays the game engine in the background. Games with heavily customized startup logic may fail to render or show only part of a scene. If rendering fails, the app **reports the error explicitly**. Switching back to Pillow compositing requires turning off the switch. Other features are unaffected.

## 10. Character Graph

![Character Graph](../screenshots/10-relations.png)

> ⚠️ **This experimental feature has not been fully tested. Results may be inaccurate.** AI infers relationships from dialogue and may miss relationships, misidentify them, or reflect bias. Use the graph for reference only.

- **Generate Relationship Graph with AI**: AI reads the dialogue to infer relationships between characters. Colors correspond to the categories in the legend. Filter by **Faction** or toggle links that show characters appearing together.
- **Regenerate with AI** replaces the previous AI results. **Manually added relationships are preserved.**
- Use **Add relationship** to enter a relationship manually. Click a character portrait to see the character's artwork, line count, and relationships. You can pick a different portrait from the available images.
- **Engine rendering (experimental)** This switch also controls the Story Map. Turn it on to render character sprites in the engine sandbox. Rendering is highly experimental and may fail. The app displays an error if it does.

## 11. Export Game

When the game’s default name for a blank input is detected, the translation applies only to that default. Names typed by the player stay as entered. Translate the default name and export again. In older saves without input history, a typed name identical to the default may also appear translated.

For Android input, select one complete APK, all matching APK splits and ZIP-based OBB files together, or a single XAPK or APKS. Ambiguous variants require a single matching set. Use trusted packages only. The importer cannot confirm the publisher or detect every missing asset. Original backups retain the Android files you supplied.

Desktop projects default to **Original layout ZIP**. A successful export replaces the file of the same name. **Build by platform** requires at least one target and retains each batch. Android projects start with Android selected. Review **Pre-export checks** and confirm the packages and folder in **Export preview**. Generated runtimes require the exact SDK. PC ZIPs target Windows and Linux x86_64. Mac apps are unsigned and unnotarized. To supply a matching original package, enter its path on the machine running the translator. A common script or archive must match. Extra content remains untranslated. Native plugins and touch support may need separate work.

Android builds are experimental. First use may download RAPT, a JDK, Android SDK components and Gradle dependencies. Read the license before accepting it. Keep the same application ID and signing ID for updates. Securely back up the android-identities directory separately and never share it. Large games use a ZIP containing a starter APK and numbered .rtdata files. Extract the entire Android ZIP and follow README.txt to install the APK. On first launch, select the folder or all .rtdata files at once. Files are verified in order. Resume at the indicated number after an interruption. The installation guide and in-app prompts for selecting parts use the project’s target language. The system file picker uses the device language. Device testing is still required.

During Android export, dependency downloads count toward overall progress. The status above the bar shows the transfer amount, for example “Download JDK… (80/200 MiB)”. If the total size is unknown, only the observed download size is shown, without a percentage. The same bar tracks copying, packaging and APK resource verification. The status above it shows how much data has been processed. During signing and signature verification, it shows elapsed seconds.

Successful packages remain in the export folder. Retry a failed batch from the task list to build just the missing targets without calling a model again. If the project or snapshot changes, start a new export.

![Export Game](../screenshots/06-export.png)

**Resolve name conflicts** · Select entries across pages and confirm “Retranslate with AI”. Requests may incur charges. Review each draft and click “Save” to apply it. Stop prevents further requests after the current entry.

Fix broken variables or tags in each affected entry. Otherwise, those entries will keep their source text on export. If a translation conflicts with a matching glossary term or character name, the entry's translation takes precedence.

Translation check → Names / Strings / Dialogue → Revise translation → Save

Source: `%dHP` · Error `HP` · Revise translation `%d HP`

### Language switch method

- **Default target language** Start the game in the selected language on first launch without adding a button.
- **Floating button**: Show a draggable button in the upper-left corner of the main menu and settings screen to switch between the original and target languages. The game UI stays intact, and the button remembers its position.
- **Inline button**: Add the button to the game's settings screen. This option is unavailable if the app can't find a suitable place to insert it.
- If the game has a built-in language switcher, the default target language and floating button options are unavailable. Check that the original menu lets players select the new translation.

For projects created from macOS games, you can select **Include the macOS app bundle** (selected by default): Extract the exported archive and double-click the `.app` to run the game. If unchecked, only the game project is included, as in the PC version.

### Start export

1. Fill in dialogue/string translations
2. Write a `translate python` override block for character names
3. Open “Font Config” and add font mappings for the translation
4. Add a language switcher using the selected method

The app checks for compilation errors during export. Automatic repair may call the model, rewrite translations, or skip problematic embedded text. If the export still fails, use the task log to identify and inspect the relevant script.

The app automatically removes `.rpy` files produced by decompilation. The exported game runs its original script bytecode, and the engine compiles translation files on first launch. Projects created with older versions of the app lack this backup, so exports use bytecode recompiled by the SDK. A notice appears on the Export page and in the task log.

For **Original layout ZIP**, find the file at `exports/<project>/<project>-translated.zip`. Click “Open Export Folder” to locate it.

Check the target language samples and missing glyph warnings first. The preview covers only a subset of characters. After export, test line wrapping, right-to-left layout, letter joining, menu clipping, and switching back to the original language in the game.

## 12. Update project / Repair project

### Update project

Save your changes and close the project tab. On Home, find the project under Projects and select “Update project”.

Select the new game version (folder or ZIP). Your translations, character names, glossary, and style guide are preserved. Matching source text inherits its translation automatically. Only new or changed text needs translation. An automatic backup lets you roll back the update.

You can update with a build of the same game for another platform. Check the project package before sharing it. It retains removed lines and their translations. A translation is restored automatically only when the original returns to the same script unit and language layer with a unique match.

Project management → Update report

### Upgrading and rolling back

Before upgrading, export a project package, stop the background service, and copy the entire data folder. Keep a separate backup of the game files outside the data folder. To roll back, open the pre-upgrade copy with the older version and keep any translations created in the newer version separately.

You can choose the installer language. The first installation defaults to the Windows display language or English if unavailable. Upgrades default to your last choice, and the uninstaller uses the installation language. On Windows, uninstalling keeps your data by default. During interactive uninstall, you can confirm deletion of app data in the folder shown, including projects and local backups. Silent uninstall always keeps your data.

**Windows · v0.1.0–v0.5.16**　The Windows uninstaller removes the entire installation folder. Keep data and backups outside it.

After upgrading, check the actual data folder in “Paths”, then verify translations, character count, and model limits. If characters disappear or translation layer identifiers differ only in case, keep both the original database and the upgraded copy and pause batch writes.

When opening an older project for the first time, check the target language and which layer the app writes to. Confirming the language does not convert translations. Preview the affected entries before deciding whether to migrate, archive, or restore them.

### Repair project

The database schema updates automatically when you open a project. The original game isn't required, and routine app updates don't require a project repair. Projects created before v0.5.12 or with no recorded version may use the old resource layout. The Overview page will suggest a test run. If you can't find the original game, you can keep translating. Export a project package as a backup before exporting the game for testing. Translations cannot reconstruct the original bytecode or resource archive layout if an older project didn't save them. If the exported game doesn't work as expected, use the linked backup if possible. Otherwise, locate the same version of the original game before repairing.

You can also click “Repair Project” for the relevant project on the Projects page at any time, or go to “Project Actions” on the Overview page and click “Repair Project”. Select the **original game folder or ZIP file**. The game version does not need to change. Do not use a game exported by this tool. Your translations, names, terms, and style guide are preserved. You don't need to create a new project or translate everything again. Repairs and version updates share the same backup, translation inheritance, and failure rollback mechanisms.

## 13. Prompts

The interface language determines which prompt set is active. In the workbench, you can preview templates in other languages, copy them into drafts, import or export individual templates, and view history by language. Check the editing language and project scope before saving. All interface languages share the same target language rules. Switching languages never translates or deletes your custom templates.

The template substitutes the project's target language for `[[target_language]]` and that language's rules for `[[target_language_rules]]`. Under “Language Rules,” you can search, edit, compare, or restore rules for each language. Changing the offline preview language affects only the example and leaves the project unchanged.

The first time you use an older custom template that lacks target language variables, the app pauses and lists what's missing. You can edit the template, use a copy of the built-in template for this project only, continue as is, or cancel. Continuing leaves the original text intact and doesn't add the missing variables. After saving your choice, start the operation again. If the template or its source changes, you may need to confirm again.

Scheduled tasks use the rules of the project they belong to. If a template needs confirmation, no model request is sent for that run. Check the last run's status in the Task Center, open the project, and start the same operation manually to review the template.

- **Task templates** You can edit this directly. Start with the fixed instructions and output format, then put reference material and source text at the end.
- **Protocol templates** Click “Unlock Advanced Editing” first. If required variables or fixed markers are missing, follow the prompts to restore them before saving.
- **Read-only rules** Includes the batch translation submission tool, detailed review tools, name marker protection, and connection test. Imports and resets to defaults leave these unchanged.

Click “Preview Request” to inspect messages and tools for a synthetic sample. Previewing runs locally without game text and sends no requests to the model. Input size and contiguous shared prefix are estimated from two samples. Refer to Usage Statistics and your provider's bill for actual cache hits and costs. Intermediate model replies are omitted in follow-ups.

Before saving, compare your draft with the built-in, global, or project version. Exported JSON includes the current draft, so check for custom content. Imports verify the template ID and version. Importing or restoring a version from history only updates the editor. Click “Save” to apply changes. For each template, the app keeps separate local histories for global and current project overrides. Each history includes the last 10 custom versions replaced or cleared. If another window changed the template or the active project changed, export your draft before refreshing.

- **Global (all projects)**: Applies to all projects
- **This project**: Applies only to the current project and overrides global settings. Entries without project overrides still use the global settings

### Fixed markers

Changing the protocol can affect parsing and caching. Keep all required variables and fixed markers when saving.

- `[[x]]` **Direct insertion**: Insert the value of x as is. If it's empty, leave it blank and send the surrounding text as usual.
- `[[?x]]` marks an optional paragraph. If the value is empty, the app removes the entire paragraph and one blank line.
- `#` Comment lines: Removed automatically before sending to AI

Use normal line breaks in the template. Tags have no effect on layout. Click a placeholder button below to insert its tag at the cursor. Removing a placeholder omits the corresponding content. Check the draft validation messages.

## 14. Application Logs

Home → Settings → Application Logs

Search logs within the retention period in “Application Logs” and filter by level and module. Click an event on the timeline or in the list to view details. Turn on “Follow latest logs” to auto-refresh.

The app saves logs locally by day and keeps them for 30 days by default. You can change the retention period in Log settings.

Shortening the retention period permanently deletes logs that fall outside the new limit.

In “Log settings”, view the log directory, export a redacted diagnostics bundle, or temporarily enable verbose logging. Verbose logging turns off automatically after restarting the service and does not affect model call records.

On both timelines, use the scroll wheel to zoom, drag to pan, or hold Shift while scrolling. Use the arrow keys to select an event, and click “Locate” to jump back to it.

## 15. Schedules

Go to Home → Workflow → Schedules to schedule a task. For example, you can run batch translations overnight if your provider charges less during those hours. Use the same settings as for a manual run, including translation scope, name handling, and export options. Select a **Target project**. At the scheduled time, the task uses that project's resources regardless of which project is open.

Renaming a project updates its schedules to use the new project name and pauses them. Review them before re-enabling them. Deleting a project invalidates its schedules. A new project with the same name won’t inherit them.

- **Countdown**: Run once after a delay set in minutes, hours, or days. The schedule then disables itself.
- **Specific time**: Run once at a specified time, or choose **Repeat daily**.
- **Time range**: Run once or repeat daily within an HH:MM–HH:MM window, such as 23:00–05:00. Windows can span midnight. **When the window closes, running tasks finish the current batch and then stop.**

- **Missed runs are skipped** if the computer is off or the service is stopped at the scheduled time or throughout the window.
- To monitor scheduled tasks, open the Task center from the Home sidebar or the task drawer from the project’s top bar. Check progress and failures there, and respond to confirmation requests. Tasks that need your approval, such as embedded text extraction, pause at “Awaiting Confirmation”.
- You can schedule 15 types of tasks. Automatic scanning for embedded text uses local rules only, makes no model calls and requires no confirmation. Backup verification checks only the original game backup already linked to the target project.
- For dialogue and UI strings, you can schedule batch translations or retry failed entries. Name translation and character analysis can run separately or together. Other options include exporting games or project packages, extracting embedded text, rebuilding UI string source references, and generating story maps or relationship graphs.

Scheduled tasks use the rules of the project they belong to. If a template needs confirmation, no model request is sent for that run. Check the last run's status in the Task Center, open the project, and start the same operation manually to review the template.

## 16. MCP Access

![MCP Access](../screenshots/12-mcp.png)

Enable MCP under “Settings → MCP Access” in the sidebar. The endpoint looks like this.

```
http://127.0.0.1:7861/mcp/
```

The `PORT` environment variable sets the preferred local port (default 7861). MCP uses the port the local service is actually listening on. If the address changes, copy the new MCP URL from Settings with one click and update it in your external clients.

For a standard MCP client, set transport to Streamable HTTP and enter the current endpoint shown in Settings as the URL. If a token is set, add the request header `Authorization: Bearer <token>`.

Example for Claude Code with the default port and no token configured

```sh
claude mcp add --transport http renpy http://127.0.0.1:7861/mcp/
```

### Tool scope

Curated mode is the default and provides high-level workflow tools. Full mode also exposes tools generated from the API endpoints.

Reconnect the client after switching modes to refresh its tool list.

`open_project(name)` → `start_translate_texts` → `wait_job(job_id)` → `waiting_input` → `answer_job` → `wait_job(job_id)`

`failed / interrupted` → `retry_failed_texts(job_id)`

`list_texts` → `update_text(content_type, item_id, translated_text, expected_revision, source_version, expected_translation, tl_language)`

### Long-running task workflow

1. Call a `start_*` tool to get `{job_id}`.
2. Call `wait_job(job_id)` to wait for up to 60 seconds by default. You can call it again to keep waiting.
3. If the job returns `waiting_input`, for example to confirm an existing game translation or review embedded text, use `question.type` to prepare a response. Call `answer_job`, then call `wait_job` again.
4. `succeeded` → `result` → `path` / `download_url`

### Destructive actions and safety

- Deleting a project or overwriting data on import requires explicit `confirm=true`. Otherwise, the tool will refuse the operation and explain the consequences.
- The MCP endpoint listens only on this computer. The optional token protects only `/mcp`. **`/api` remains directly accessible** to the web interface and other local processes under the same trust model as when MCP is disabled.
- Once a token is set, requests without the correct Bearer token return 401. MCP requests carrying a browser Origin header are always rejected to prevent malicious websites from accessing the local MCP service.

## 17. App Font

No fonts are bundled with the app. Add a font that covers the translated text and is licensed for redistribution.

- The list shows each font's name, format, size, and location. Each system font's preview below its entry uses sample text in the current app interface language.
- **Add font**: Select one or more local `.ttf`, `.otf`, or `.ttc` files. The app stores them in the `fonts` folder in the data folder.
- **Delete**: You can delete fonts from the data folder. If any projects use a font as a replacement, the app lists them first and asks for confirmation. Fonts in the application folder can't be deleted
- For fonts the browser cannot preview directly, including `.ttc`, the app tries to show engine-rendered images. Not all glyphs are guaranteed to appear. You can still use these fonts as replacements when exporting.

At least one font must be available in the app to export a game. If none is available, the export stops and displays a message.

## 18. Font Config

Project font configuration and export previews with a font file show both the target language and the interface language, only once if they are the same. If the game’s original language is known and differs from both, the project font settings also show a sample in that language. Previews show only a subset of characters. Check the samples and missing glyph warnings first. After export, test line wrapping, right-to-left layout, letter joining, menu clipping, and switching back to the original language in the game.

Choose a replacement for each game font here. These settings are saved in the project. Export the game again for changes to take effect.

- **Default replacement font**: By default, every font detected during export is replaced with this font
- **Detected fonts**: Fonts come from the engine, files in the game directory, and game archives. Each row shows the original font, a replacement selector, and a preview of the replacement.
- You can configure each font separately:
- **Use default font**: Use the default replacement font selected above
- **Keep original**: Keep the game's original font if it already includes all the glyphs you need
- **Specify font**: Replace with another font in the app
- Fonts are still replaced correctly on export if a script references a filename with different capitalization or a leading slash.

If no font files are available to preview, the page explains why. For fonts the browser cannot parse directly, including `.ttc`, the app tries engine-rendered image previews, without guaranteeing every glyph. Font replacement still works.

## 19. Usage

Home → Settings → Usage

Auto-refresh preserves the page, sort order and scroll position. The report lists identifiable missing rates and the number of requests affected by each.

Pick start and end dates and filter by project, provider, model, task, or status. View trends hourly, daily, monthly, or yearly. Choose colors by model, token type, or project, and hover for usage details. Click a bar to drill into that period.

The timeline in Request Logs covers all retained records matching the filters. Click the timeline or a table row to inspect the request, response, usage, and duration in a dialog. Enable “Follow latest” to refresh automatically. Selecting a record pauses automatic updates.

Model call records are stored locally in app.db. Details for the most recent ~500 requests may contain game text and translations. Take care when sharing them. Clearing details deletes requests and responses across all projects while keeping usage summaries.

Input is split into uncached input, cache read, and cache write. Unattributable portions are shown as uncategorized input, and unreported metrics are shown as unknown.

In “Configure Pricing”, select a currency and enter prices per million tokens for uncached input, output, cache read, and cache write. Leave blank for unknown, or enter 0 for free. Different currencies are summarized separately.

When time-of-use pricing is enabled, use the request's local time or a fixed UTC offset. Time slots can cross midnight and must not overlap. Each slot includes its start minute and excludes its end minute. The default unit price applies outside the configured slots. If historical records lack time precision to determine the applicable price, the original cost is kept.

By default, only requests sent after saving are priced. Select “Overwrite historical costs” and confirm to apply the new prices to past requests for the current configuration, endpoint, and model when the app can determine the applicable rate. Uncertain records keep their original values, and original billing records are preserved.

Set prices again after changing the provider or API endpoint.

**Home → Settings → Usage → Quotas and budgets · Local access only**

- **Shared concurrency limit · RPM · TPM** All projects share these limits. RPM limits requests per minute and TPM limits tokens per minute. Set either to 0 for no limit.
- **Daily spending limit** Budget warnings only notify you. A strict budget blocks requests if funds are insufficient, prices are missing, or the maximum charge is unverified. Set the daily limit by currency and UTC offset. Before each attempt, including retries, a strict budget reserves funds for the maximum billable input and output. It also blocks requests if the currency is not covered or the balance is unknown.
- **Maximum billable input per model (Token)** Enter the per-request limit verified with the provider, including messages, tools, and cache.
- **Needs checking → Verify cost** Use the provider’s bill. Don’t enter 0 for an unknown cost. Omit keys and message content. If a charge exceeds the reservation, verify it under Settled before sending more requests.

> After an upgrade from v0.5.16, you can still inspect retained request details, but they are excluded from usage totals. Check past charges against provider invoices.

## 20. Preferences

**Preferences → LAN service** · Off by default. Connect over HTTPS when enabled. Enable only on a trusted network. Signed-in users can edit projects, run tasks and use configured paid models.

The local and LAN services default to ports 7861 and 7862, respectively. If the preferred port is in use or reserved by the system, the service automatically picks a free port and shows both the preferred and actual addresses. Your settings stay unchanged. The next time the service starts, it tries the preferred port first. Check Preferences → LAN service for the current HTTPS address.

If the old address stops working after you switch networks, verify the suggested local IPv4 address, then click “Apply settings”. Leave the password field blank to keep your current password.

- Allow LAN access → LAN IPv4 → Port (7862) → Access password (At least 12 characters) → Apply settings
- `https://192.168.1.10:7862` · Username `rt` · Verify the self-signed certificate’s SHA-256 fingerprint before signing in.
- Managed by environment variables · `RT_LAN_ENABLED=1` · `RT_LAN_HOST=192.168.1.10` · `RT_LAN_PORT=7862` · `RT_LAN_PASSWORD` (At least 12 characters)
- **Choose file** · ZIP / APK / XAPK / APKS / OBB / RPA

Replace the example IP with the server PC’s private IPv4 address. Apply changes on that PC and compare the certificate fingerprint before signing in. The loopback port and MCP stay local. Setting any of these environment variables makes the dialog read-only. Remove them and restart the service to use the dialog again. Keep the password and the private key in `.lan` confidential.

Use **Choose file** to select or drop a game and its parts together for creation, updates or repairs. The project import dialog accepts one project ZIP. On the desktop and at a loopback address, the system picker allows the app to read files directly. Desktop drops also work when all paths are available. Browser drops and any selection without complete paths upload the files together. LAN clients always upload over HTTPS. Locally you can also paste one absolute package path under **Path**.

By default, the app follows your system language. In Preferences, you can change the language used for the interface, the full set of prompts, and newly generated analysis notes. New projects default to the app language as their translation target. You can choose another target in Preferences or when creating a project. Existing projects keep their fixed targets. Switching languages leaves game translations, past analyses, and running tasks unchanged. The next scheduled task will use the app language in effect when it starts.

Preferences are saved automatically. If saving fails, click “Retry save”. Migrating the data folder still requires separate confirmation.

If you are upgrading on a non-Chinese system, check the app language first. Custom prompts saved in Simplified Chinese remain under that language. Switch back or copy them into a draft for your current language and review it before saving.

After upgrading, choose “Keep Current Settings” or “Open Setup Wizard”. Keeping your settings leaves automatic backups of the original game off.

Change the log retention period under “Application Logs → Log settings”.

## 21. Project language

When opening an older project for the first time, check the target language and which layer the app writes to. Confirming the language does not convert translations. Preview the affected entries before deciding whether to migrate, archive, or restore them.

Correcting the detected source language leaves the translation target unchanged. Updates, repairs, and imported project packages retain the original target. Cross-project imports require matching target languages. You can't import directly between Simplified and Traditional Chinese projects. If an older project has an unrecognized translation layer, back it up first, then verify the language of existing translations in the project language panel. Confirmation does not convert existing translations.

### Source language mode

Auto-detect → Specify manually / Unknown (conservative)

Redetection updates only the offline results and supporting evidence. Manually locked languages and overrides are preserved. Preview the impact before changing the mode or language.

Per-line settings override manual file or scene overrides, which in turn override project settings or local automatic detection.

### Active write layer

The active layer is case-sensitive. You can review and migrate translations from read-only legacy layers and preview archiving or restoring inactive layers.

- Only untranslated entries in the active layer are filled in. Existing translations and manual links are preserved. Entries unique to the source layer and original files in non-target layers remain read-only.
- Archiving moves only confirmed old rows from inactive layers out of the main table and saves a complete recovery snapshot. The active layer stays intact. A regular rescan never archives rows.
- Restore the original IDs, templates, translations, manual confirmations, and linked references exactly as recorded in the batch snapshot. Data added later won't be overwritten.

## 22. Project overview

Open the Task center from the Home sidebar. In a project, use the top bar. Only Home has a sidebar entry for the Task center. Switch themes on the tab bar. In Preferences, you can view the app version and check for updates.

Pre-translation checks → Review name links / Embedded text review

Check character names, terminology, and style first, then translate the interface and dialogue in batches. Check fonts, variables, and tags before exporting. Extract the exported game and test menus, saves, and story branches in the game itself.

### Task center

Returning to Home or closing a project tab leaves background tasks running.

If the app can identify which project an older task belongs to, it shows the task as read-only in that project. You can view records with no confirmed project in the Task center on Home.

For measurable steps, the status above the overall progress bar shows how much is done out of the total, such as `12/30` or `80/200 MiB`.

The log below the progress bar shows timestamps for stages, batches and results. The app rejects new tasks and ordinary edits that conflict with a running task. While the model translates, you can save translations manually. The app blocks destructive actions such as clearing those translations in bulk. Try again when the current task ends.

After you close the browser, tasks continue as long as the background service is running. Reopen the interface to check progress. Stopping the service interrupts tasks.

After a failure or interruption, check the original task in the Task Center first. If you can retry the task, it processes only unfinished entries from the original selection. If you cannot confirm what was included, return to the original page and select the entries again. Requests already sent may still incur charges.

### Usage

Model call records are stored locally in app.db. Details for the most recent ~500 requests may contain game text and translations. Take care when sharing them. Clearing details deletes requests and responses across all projects while keeping usage summaries.

### FAQ

- **The project list is empty after upgrading.** Check the data folder and external drives under “Paths” first. Keep both the old and new folders, and verify where the old projects are before migrating. Do not overwrite the original data with an empty folder.
- **Translations exist, but the exported game shows the original text.** In “Project Language”, compare the active layer with the language identifier in the scripts (case-sensitive), then check unlocated entries and variable/tag warnings. Back up first and preview the affected entries to avoid paying to retranslate them.
- **An older task has no Retry button.** When the original task scope is missing, project content has changed, or no unfinished entries remain, check the saved results first, then return to the original page and select the entries that still need translation.
