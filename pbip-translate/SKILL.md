---
name: pbip-translate
description: Translates a Power BI report into another language and leaves a second project next to the original. Covers titles, buttons, page names, text boxes, SVG images, texts written in DAX, category values typed in Power Query and descriptions. Keeps table, column and measure names, so nothing breaks. Use when someone wants a report in Spanish, English or any other language, a bilingual report, or a list of all the texts of a report. Works on PBIP projects.
license: MIT
metadata:
  author: Eric Sabaté Muga
---
# Translate a Power BI project

A report hides its texts in many places. The script collects them in one CSV, you translate it, and the script writes a new project. The original is never changed.

## Steps
1. Collect: `python scripts/pbip_translate.py extract "<project folder>" texts.csv`
2. Fill the column `translation`. An empty cell keeps the original.
   - `label`: titles, buttons, page names. Keep them as short as the original, because the space is fixed.
   - `data`: values the model uses. The same text must get the same translation everywhere, and the script does that. Leave codes empty.
   - `description`: descriptions of tables, columns and measures.
   - `format`: number formats, only if the currency moves. `€#,0` becomes `#,0 €`.
   - Sentences built in DAX arrive in pieces. Read the measure and translate the whole sentence first, then cut it into the same pieces. Keep the spaces at the edges.
   - Use the words of the business. In Spain, "budget" in a table header is "ppto.". Ask when two words are possible.
3. Let the person read the CSV before you apply it.
4. Apply: `python scripts/pbip_translate.py apply "<project folder>" texts.csv "<new folder>" --culture es-ES --name "New name"`
5. Read the output. It lists what was not translated, rows that no longer match, and labels that grew a lot.
6. Open the new project in Power BI Desktop, select Refresh and look at every page for cut texts. Shorten the translation and apply again into a new folder.

Run `extract` again on the same CSV after changing the report: finished translations stay.

## Limits
- Text that comes from a database is not translated. Add a translated column there.
- Table, column and measure names stay. Column headers get a label instead.
- Decimal commas follow the culture of the model in texts made with FORMAT, and the reader's settings elsewhere.
- For one report with several languages at the same time, use the translations of the semantic model.
