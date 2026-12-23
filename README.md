# Power BI skills for AI agents

Four free skills for Claude Code and GitHub Copilot. You ask in plain words, and the agent reviews or changes the files of your report.

[Versión en español](README.es.md) · [See them on the website](https://ericsabate.com/skills.html)

![The same Power BI report before and after adding a menu](img/before-after.jpg)

| Skill | You say | What it does |
| --- | --- | --- |
| [report-check](report-check) | "Review this report before I send it. Start with what is broken." | Lists what is broken, risky or hard to read, and gives a score out of 100. It only reads. |
| [power-bi-navigation](power-bi-navigation) | "Add a side menu to this report, with a filter panel for region and month." | Adds one of five menus to every page: groups, tree, icons, tabs or dock. It can take it out again and leave the files as they were. |
| [ai-ready-model](ai-ready-model) | "Is this model ready for Copilot? Fix what is safe and draft the missing descriptions." | Scores the semantic model, hides keys, stops accidental sums and lists what needs a description. |
| [pbip-translate](pbip-translate) | "Make a Spanish version of this report. Show me the texts before you apply them." | Collects every text in one list and writes a second project in the new language. Tables and measures keep their names. |

## Install

**Claude Code**, in two lines:

```
/plugin marketplace add ericsabate/power-bi-skills
/plugin install power-bi-skills@ericsabate
```

Or copy the folder of the skill to `~/.claude/skills/`, or to `.claude/skills/` inside your project.

**GitHub Copilot in VS Code:** copy it to `.github/skills/` in your project, or to `~/.copilot/skills/`.

You need Python 3.9 or later and a report saved as a Power BI project (File > Save as > PBIP). Close it in Power BI Desktop and keep a copy before you start.

## What was tested

- Power BI Desktop 2.151 on Windows, with the files checked against the public Microsoft schemas.
- Adding and removing each of the five menus gave back exactly the same files.
- report-check gave 52 out of 100 to a crowded first draft and 100 to its remodelled version. The score is a yardstick of the skill, not a Microsoft metric, and it can't tell if your numbers are right.
- Buttons were checked in the files and in Desktop, not in the Power BI service.

## Want the whole report built?

Report Studio is the paid one. It builds the pages on your own model: menu, filters, cards, charts, tooltips and a guide. [See a report before and after](https://ericsabate.com/skills.html).

## Ideas and problems

[Open an issue](../../issues) or write to me on [LinkedIn](https://www.linkedin.com/in/ericsabate/).

Made by Eric Sabaté Muga. MIT license. Power BI is a trademark of Microsoft. This is an independent project.
