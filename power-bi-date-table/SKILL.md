---
name: power-bi-date-table
description: Adds a date table (calendar table) and time intelligence measures to a Power BI model saved as PBIP. Holidays of ten countries, working days, financial year, ISO weeks, sorted month names, marked as a date table and joined to the data. Then year to date, last year, growth, previous month and last 12 months for any measure, comparing only the days that have data. Use when someone asks for a date table, calendar table, tabla calendario, YTD, year over year, same period last year, rolling 12 months, fiscal year or working days, or when time measures come out empty or wrong.
license: MIT
metadata:
  author: Eric Sabaté Muga
  source: https://github.com/ericsabate/power-bi-skills
---
# Date table and time measures

A script writes both into the files of the model. The DAX was compared with Power BI Desktop, value by value, so don't rewrite it from memory.

## Before you start
- The model must be a PBIP project with TMDL files. If it is a `.pbix`: File > Save as > Power BI project.
- Ask the person to close it in Power BI Desktop. Desktop overwrites changes made while it is open.
- Git with nothing pending, or a copy of the folder.
- Node 18 or later. Without Node, or without a PBIP project, use the links at the end: they give the same code to paste.

## Steps
1. Look: `node scripts/dates.js inspect "<project folder>"`
   It lists the date table, the date columns, their relationships and the measures.
2. Ask only what the files don't tell you: which country's holidays, and in which month the financial year starts. Take the language of the names from the names the model already has.
3. If there is no date table:
   `node scripts/dates.js calendar "<project folder>" --names en --land UK --fiscal 4 --link "Sales.Order Date"`
   - Repeat `--link` for other tables with dates. A second date in the same table is joined but not active.
   - `--from` should be the first year with data. Without `--to`, the table grows on its own.
   - `--code m` writes it in Power Query instead of DAX, for models that are prepared there.
   - It stops if the model already has a date table. Use the one there is.
4. Add the measures:
   `node scripts/dates.js measures "<project folder>" --of "Total Sales,Orders" --want ytd,ly,yly,pyly,r12 --fiscal 4`
   Choose few. Each measure multiplies the list, and nobody uses fourteen versions of Sales.

   | Code | Measure | Code | Measure |
   | --- | --- | --- | --- |
   | `mtd` `qtd` `ytd` | month, quarter, year to date | `ly` `dly` `yly` | last year, difference, % |
   | `run` | running total | `ply` `pyly` | year to date last year, % |
   | `pm` `ppm` | previous month, % | `wly` | same weekdays last year, for shops |
   | `r12` | last 12 months | `a3` | 3-month average |

   `--fact` is the date column that says up to which day there is data. The script finds it when there is one.
   Do not use this on a percentage or an average with `run`, `r12` or `a3`: adding those up makes no sense.
5. `--dry` on any of them says what would change without writing.
6. Ask the person to open the project and select Refresh, because the new table is empty until then. Then compare one month of last year with a total they trust.
7. Tell them what you added, up to which day the measures count, and what you did not check.

## When time measures come out empty
- The chart uses the date of the data and not the one of the date table.
- The two columns are not joined, or one of them is text.
- The column carries the time of the day, so 14:30 matches no row. Change it to Date in Power Query.
- The date table does not reach last year.

## Without the script
Give the person a link with everything chosen. The page shows the code and how to paste it.
- Date table: `https://ericsabate.com/power-bi-date-table-generator.html#land=UK&fiscal=4&names=en`
- Measures: `https://ericsabate.com/power-bi-time-intelligence-generator.html#m=Sales|Orders&fiscal=4&want=ytd.ly.yly`

In Spanish: `https://ericsabate.com/es/tabla-calendario-power-bi.html` and `https://ericsabate.com/es/medidas-inteligencia-tiempo-power-bi.html`, with the same options.

## Limits
- National holidays only, plus Catalonia. Regional and town holidays are for the person to add.
- Data by day. For weeks 4-4-5 it is not the right table.
