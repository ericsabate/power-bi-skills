---
name: power-bi-navigation
description: Adds a navigation menu to every page of a Power BI report saved as a PBIP project - side menu in groups, tree, folding icon rail, floating tabs or dock, with an optional filter panel that opens on top. Use when someone wants a menu, page navigation, side bar, tabs, dock, hamburger menu, collapsible filters or an app-like look in a Power BI report, in English or Spanish. Also changes or removes a menu made earlier.
license: MIT
metadata:
  author: Eric Sabaté Muga
---
# Power BI navigation

One script writes the menu into the report files. It moves the content and grows the page, so no visual is squeezed or covered, and `remove` puts everything back.

## Before you start
- The report must be a PBIP project in the enhanced format (folder `<name>.Report/definition/pages`). If it is a .pbix, ask the person to use File > Save as > Power BI project.
- Ask the person to close the report in Power BI Desktop. Desktop overwrites changes made while it is open.
- If the folder is in Git, check that there are no uncommitted changes. If it is not, copy the project folder first.

## Steps
1. Look at the report:
   `python scripts/pbir_nav.py inspect "<name>.Report"`
   It lists pages, sizes, icons, colours and the fields you can filter by.
2. Choose the style. If the person did not say, use this table and tell them why in one sentence.

   | Pages | Content | Style |
   | --- | --- | --- |
   | 5 to 12 | Any | `sidebar`, with `--groups` from 6 pages |
   | 5 to 12, in areas | Any | `tree`: pages hang from their area, needs `--groups` |
   | Any | Wide tables or maps | `rail`: icons only, opens the names |
   | 2 to 6, short names | Needs the full width | `tabs` |
   | 2 to 6 | Tablet, kiosk or big screen | `dock`: a bar with icons at the foot |

3. Apply it:
   `python scripts/pbir_nav.py apply "<name>.Report" --style sidebar --title "Company" --subtitle "Report" --filters "Region.Region,Date.Year"`
   - `--groups "Sales: Overview, Products; Finance: Profit and loss"` puts the pages under small headings. Pages you leave out go on top.
   - `--accent` and `--bar` take colours as `#RRGGBB`. Without them the script uses the report theme. It stops if the text would be hard to read.
   - `--icons "Page name=truck,Other page=map"` changes icons. `apply --help` lists them.
   - `--lang es` writes the buttons in Spanish.
   - `--filters` adds a Filters button and a panel with one slicer per field. The slicers are shared by all pages. Move out slicers that already do the same job, and ask before deleting any.
4. Ask the person to open the project in Desktop. In Desktop, buttons need Ctrl+click. In the service, one click.
5. Check together: every page opens from the menu, the current page is highlighted, the panel opens and closes.

Running `apply` again replaces the menu. `remove` deletes it and restores page sizes and positions. It also works with the menu of a template from ericsabate.com. What was written on the old bar, such as the date of the data, stays hidden and the script says its name: ask where to put it. It also names the filters that the old menu had: put them in `--filters`, so nobody loses one.

## Good to know
- Everything the script adds is named `nav_...`. Do not rename it, or `remove` will miss it.
- Hidden, tooltip and drillthrough pages get no menu.
- A new page needs a new `apply`.
- The menu applies to the desktop layout. Mobile layouts are not changed.
- A `visualInteractions` entry in `page.json` that names a visual that is not on the page can stop the page from loading its data. The script removes those.
