---
name: ai-ready-model
description: Checks and improves a Power BI semantic model so Copilot, Fabric data agents and other AI tools give better answers. Scores the model, hides keys, stops accidental sums and writes descriptions for tables, columns and measures. Use when someone asks to prepare a model for AI or Copilot, document a semantic model, add descriptions, audit a model or find out why Copilot answers wrong, in English or Spanish. Works on PBIP projects (TMDL).
license: MIT
metadata:
  author: Eric Sabaté Muga
---
# AI-ready model

An AI only knows what the model says about itself: names, descriptions and relationships. This skill measures that and fills the gaps.

## Before you start
- The model must be a PBIP project with TMDL files (folder `<name>.SemanticModel/definition/tables`).
- Ask the person to close the project in Power BI Desktop, and make sure there is a copy or a clean Git state.

## Steps
1. Audit: `python scripts/ai_ready.py audit "<project folder>" --report audit.md`
   Tell the person the score and the three findings that matter most. The score is a yardstick of this script, not a Microsoft metric.
2. Safe fixes, after they agree: `python scripts/ai_ready.py fix "<project folder>"`
   It hides relationship keys and turns off automatic sums. It never deletes anything or changes a formula. Visuals that used an automatic sum need a measure: check them.
3. Descriptions:
   - `python scripts/ai_ready.py todo "<project folder>" todo.csv` lists what is missing, with each formula.
   - Fill the `description` column. Read the DAX and the source query before you write. Rules:
     - Start with the meaning. Then the unit, what is excluded, and when to use it instead of a similar measure.
     - 200 characters at most. Copilot does not read further.
     - Do not repeat the name. "Total sales" for Total Sales helps nobody.
     - If you cannot tell from the formula what the business means, leave it empty and ask. A wrong description is worse than none.
   - Show the person the list and let them correct it. They know the business.
   - `python scripts/ai_ready.py describe "<project folder>" todo.csv`
4. Things only a person can decide. Explain them and offer to help: names with underscores or codes (renaming breaks reports that use them), two fields with the same name, two-way relationships, months written as columns, the row label of each main table (in Desktop: Model view > Properties > Row label) and the date table (Table tools > Mark as date table).
5. What the model cannot say about itself. Draft one page: the words the company uses, which measure answers which question, which date to use, when less is better, and what the model cannot answer. No text repairs a wrong relationship, so do steps 2 to 4 first.
   - *Copilot in Power BI:* the person pastes it in Desktop, in Prep data for AI > AI instructions. The limit is 10,000 characters. In the same place, the AI data schema leaves out what confuses, and verified answers cover the questions that people ask most.
   - *A Fabric data agent:* it reads that same page, or it has its own instructions for each source (in preview, 15,000 characters) with example questions answered in DAX. Importing them is a switch: after that the agent does not read Prep data for AI. It cannot choose hidden columns yet.
6. Audit again and report the score before and after. Then ask five real questions to Copilot or the data agent and compare the answers with a DAX query. The score does not prove that answers are right.

If a data agent uses the model, leave its Q&A setting on for now, even though the Q&A visual goes away in 2027: the agent needs it to find values inside the columns. Microsoft has announced another setting for that.

## Examples
| Weak | Better |
| --- | --- |
| Margin | Gross profit divided by net sales. Excludes logistics. For profit after costs use Operating margin. |
| Date of order | Day the customer placed the order. For revenue by month use Invoice date. |
