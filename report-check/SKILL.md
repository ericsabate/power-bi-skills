---
name: report-check
description: Reviews a Power BI report and its semantic model saved as PBIP and lists what is broken, risky or hard to read, with a score out of 100. Use when the user asks to review, audit, check or improve a Power BI report, before publishing or handing over a report, after any change made to PBIP files, or when visuals show errors, look wrong in another language or are slow. Read-only.
license: MIT
metadata:
  author: Eric Sabaté Muga
  source: https://github.com/ericsabate/power-bi-skills
---

# Review a Power BI report

You get a list of what to fix, in order, from the files of the project. Nothing in the report is changed.

## What you need
- The report saved as a Power BI project (PBIP) with the enhanced report format (PBIR) and the model in TMDL. If you have a `.pbix`, open it in Desktop and use **File > Save as > Power BI project**.
- Python 3.9 or later. No packages.

## Steps
1. Run the check on the folder that holds the `.pbip` file:
   ```
   python scripts/report_check.py "C:\reports\Sales"
   ```
   `--report review.md` saves the full list, `--json review.json` saves it for a tool, `--max 20` shows more items per level.
2. Read the three levels:
   - **Bug**: something the reader will see broken. A missing field, a button that goes nowhere, a drawing that fails in a Spanish or German model.
   - **Practice**: works today and hurts later. A division without `DIVIDE`, a many-to-many relationship, text under 9 points, weak contrast, a rainbow of colours, edges that almost line up.
   - **Polish**: missing descriptions, screen reader texts, number formats.
3. Before you repeat a finding to the user, open the measure or the visual and confirm it. The rules read text, so a few findings can be wrong. Drop those and say so.
4. Explain each confirmed finding in one line: where it is, what the reader notices, how to fix it. Bugs first. Do not list forty small things: group them.
5. If the user wants the fixes, copy the project first or check that it is under version control. Change one kind of thing at a time and run the check again after each one.
6. Open the report in Power BI Desktop and look at every page. Files can be correct and a page can still look wrong.

## What it cannot see
- If the numbers are right. Compare a few totals with the source, or with a query written by someone else.
- How fast the report is with real data. Use Performance analyzer in Desktop.
- What each page is for. Ask who reads it and what they decide with it: that is the review that matters most.

## The rules people ask about
| Rule | Why |
|---|---|
| `svg-decimal` | A measure that draws an SVG joins numbers and text. With a Spanish or German culture 12.5 becomes 12,5 and the drawing breaks. Use `ROUND(x, 0)` or change the comma |
| `two-way` | Filters that go both ways give surprising totals and slow the model |
| `auto-date` | Each date column gets a hidden table. Turn it off and use one date table |
| `dead-interaction` | The page keeps a setting for a visual that no longer exists. It is usually left after a copy |
| `crowded` | A page that asks for data more than 24 times: slower, and nobody knows where to look first |
