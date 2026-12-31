---
name: report-check
description: Reviews Power BI reports (PBIP, .pbix or .pbit) and lists what stops working in 2027 (Q&A, R and Python visuals), what is broken and what is hard to read, with the page and the visual of each thing and a score out of 100. Use when the user asks to review, audit, check or improve a Power BI report, before publishing or handing over a report, after any change made to PBIP files, when visuals show errors or look wrong in another language, to find which reports of a folder use a retired visual, or to put the Tab key in reading order for people who use the keyboard. The review is read-only.
license: MIT
metadata:
  author: Eric Sabaté Muga
  source: https://github.com/ericsabate/power-bi-skills
---

# Review a Power BI report

You get a list of what to fix, in order, with the page and the visual of each thing. The review changes nothing in the report.

## What you need
- The report. A Power BI project (PBIP) is the best, because its pages and its model can be read and fixed. A `.pbix` works too, but only its pages: to check the model, open it in Desktop and use **File > Save as > Power BI project**. A `.pbit` has both.
- Python 3.9 or later. No packages.

## Steps
1. Run the check on the folder of the project or on the file:
   ```
   python scripts/report_check.py "C:\reports\Sales"
   ```
   `--lang es` writes in Spanish. `--report review.md` saves the whole list. `--json review.json` saves it with the name of the page and of the visual in the files, so you can go straight to `definition/pages/<page>/visuals/<visual>/visual.json`.
2. Read it in order:
   - **Stops working in 2027**: Microsoft takes it away. Q&A in February, R and Python visuals in May. Tell the user first.
   - **Broken**: the reader sees an error, a button that does nothing, a drawing that fails in another language.
   - **To improve**: it works today and hurts later. A division without `DIVIDE`, small text, a keyboard order that jumps around.
   - **Details**: descriptions, texts for screen readers, number formats.
3. Before you repeat a finding to the user, open the measure or the visual and confirm it. Something can be there on purpose: a donut with two parts, a code that people search for. Drop those and say so.
4. Explain each one in a line: where it is, what the reader notices, how to fix it. Group the small things. Never paste the whole list.
5. If the user wants the fixes, copy the project first or check that it is under version control. Change one kind of thing at a time, and run the check again after each one. The score has to go up and nothing new can appear.
6. Open the report in Power BI Desktop and look at every page. The files can be correct and a page can still look wrong.

## Put the Tab key in reading order
`tab-order` takes hundreds of clicks by hand, so it has its own script. First look, and read the order with the user:
```
python scripts/keyboard.py "C:\reports\Sales" --look
```
Then close the report in Power BI Desktop, keep a copy and run it without `--look`. `--page "Overview"` does only that page. The logo and the menu go first, then the page as people read it, and the pictures that say nothing stay out of the way. It only writes the `tabOrder` of the visuals.

## Many reports at once
Give it a folder with `.pbix` files or projects and it writes a table, one row for each report, the most urgent ones first:
```
python scripts/report_check.py "D:\all reports" --csv reports.csv
```
Use it to find which reports have a Q&A, R or Python visual before they stop.

## In a pipeline
`--fail-on bug` ends with an error if something is broken or about to stop, and `--fail-on 80` if the score is under 80. In GitHub Actions, for the projects of a repository:
```yaml
- uses: actions/checkout@v4
- uses: ericsabate/power-bi-skills@main
  with: { path: ., fail-on: bug }
```
The list appears in the summary of the run.

## Before you replace a Q&A visual
Copy the file. In March 2026, the option of Power BI Desktop that removes the Q&A visuals also deleted navigation buttons in one large report. Count the buttons before and after.

## What it cannot see
- If the numbers are right. Compare a few totals with the source, or with a query written by someone else.
- How fast the report is with real data. Use Performance analyzer in Desktop.
- What each page is for. Ask who reads it and what they decide with it: that is the review that matters most.

## The rules people ask about
| Rule | Why |
|---|---|
| `svg-decimal` | A measure that draws an SVG joins numbers and text. For a Spanish or German reader 12.5 becomes 12,5 and the drawing breaks. Use `ROUND(x, 0)` or `FORMAT(x, "0.0", "en-US")` |
| `tab-order` | The Tab key goes from the highest `tabOrder` to the lowest one. It is easy to write it the wrong way round |
| `missing-field` | A visual asks for something that is not in the model. `leftover-field` is only a trace in its format |
| `units-twice` | A format such as `#,0,,.0"M"` already divides by a million. If the visual keeps `labelDisplayUnits` on automatic it divides again and says 0.0MM. Write `1D` in the axis, the labels and the value of the card, or set it once in the theme |
| `format-comma` | In the format of a measure, the comma divides only just before the decimal point or at the end: `#,0,"K"` and `#,0.0,,"M"` write 12,345,678K and 12,345,678.0,,M. Write `#,0,.0"K"` and `#,0,,.0"M"`, which are also right inside `FORMAT()` |
| `two-way` | Filters that go both ways give surprising totals and slow the model |
| `auto-date` | Each date column gets a hidden table. Turn it off and use one date table |

The words and the level of the 73 rules are in `scripts/rules.json`. The same check runs in the browser, with a picture of each page: https://ericsabate.com/power-bi-report-checker.html
