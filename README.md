# Power BI skills for AI agents

Five free skills for Codex, Claude Code, GitHub Copilot and other AI agents. You ask in plain words, and the agent reviews or changes the files of your report.

[Versión en español](README.es.md) · [See them on the website](https://ericsabate.com/skills.html)

![The same Power BI report before and after adding a menu](img/before-after.jpg)

| Skill | You say | What it does |
| --- | --- | --- |
| [report-check](report-check) | "Review this report before I send it. Start with what is broken." | Lists what stops working in 2027, what is broken and what is hard to read, and gives a score out of 100. It reads projects, .pbix and .pbit, one or a whole folder. If you ask, it also puts the Tab key in reading order. |
| [power-bi-navigation](power-bi-navigation) | "Add a side menu to this report, with a filter panel for region and month." | Adds one of five menus to every page: groups, tree, icons, tabs or dock. It can take it out again and leave the files as they were. |
| [ai-ready-model](ai-ready-model) | "Is this model ready for Copilot? Fix what is safe and draft the missing descriptions." | Scores the semantic model, hides keys, stops accidental sums and lists what needs a description. |
| [power-bi-date-table](power-bi-date-table) | "Add a date table with UK holidays and compare sales with last year." | Adds a date table (holidays of ten countries, working days, financial year) joined to your data, and year to date, last year, growth or last 12 months for your measures. |
| [pbip-translate](pbip-translate) | "Make a Spanish version of this report. Show me the texts before you apply them." | Collects every text in one list and writes a second project in the new language. Tables and measures keep their names. |

## Try it in a minute

[examples/shops](examples/shops) is a small report with eight faults planted on purpose. Can you see them all?

![A report page with a broken chart, two charts on top of each other, a pale title and a chart past the edge](img/example-faults.jpg)

Download this repository and run the check. It needs Python and nothing else:

```
python report-check/scripts/report_check.py examples/shops
```

It finds the eight, three of them inside the model, where the picture doesn't show them. It also tells you that there is no phone layout and no date of the data. The answers are in [examples](examples/README.md).

## Check every change

If your reports are in GitHub as Power BI projects, the same review can run on each pull request. It stops when something is broken or about to stop working, and leaves the list in the summary of the run:

```yaml
name: Report check
on: pull_request
jobs:
  reports:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: ericsabate/power-bi-skills@main
        with: { path: ., fail-on: bug }
```

Write `fail-on: 80` to ask for a score, or `never` to get only the list.

## Install

**Any agent**, in a terminal with Node:

```
npx skills add ericsabate/power-bi-skills
```

It asks which skills and which agent. It is a tool of [skills.sh](https://skills.sh), which counts installs anonymously.

**Codex**, in a terminal:

```
codex plugin marketplace add ericsabate/power-bi-skills
codex plugin add power-bi-skills@ericsabate
```

Or copy the folder of the skill to `~/.agents/skills/`, or to `.agents/skills/` inside your project. Then ask for the job, or type `$` and the name of the skill.

**Claude Code**, inside a session:

```
/plugin marketplace add ericsabate/power-bi-skills
/plugin install power-bi-skills@ericsabate
```

Or copy the folder of the skill to `~/.claude/skills/`, or to `.claude/skills/` inside your project.

**GitHub Copilot in VS Code:** copy the folder to `.github/skills/` in your project, or to `~/.copilot/skills/`.

**Other agents:** the skills follow the open [Agent Skills](https://agentskills.io) format, a text and a script. Copy the folder to the place where your agent looks for skills. Several read `.agents/skills/`.

You need Python 3.9 or later, Node 18 or later for the date table, and a report saved as a Power BI project (File > Save as > PBIP). Close it in Power BI Desktop and keep a copy before you start.

## What was tested

- The scripts do the work, and they are the same for every agent.
- Codex 0.164 finds the five skills, installed as a plugin or copied to `.agents/skills/`.
- report-check, power-bi-navigation, ai-ready-model and pbip-translate were tried in Power BI Desktop 2.161 on Windows, with the files checked against the public Microsoft schemas.
- Adding and removing each of the five menus gave back exactly the same files. The five also replace the menu that each template of ericsabate.com brings.
- Each of the 73 rules of report-check has a test with a fault planted on purpose, and the [version for the browser](https://ericsabate.com/power-bi-report-checker.html) has to say the same.
- report-check gives 69 out of 100 to a crowded first draft and 100 to its remodelled version. The score is a yardstick of the skill, not a Microsoft metric, and it can't tell if your numbers are right.
- Buttons were checked in the files and in Desktop, not in the Power BI service.
- power-bi-date-table was compared with Power BI Desktop 2.161: 14 date tables with 2,922 days each and 80,580 values of time measures, all equal to the ones of the script.

## The same without an agent

These free pages work in the browser: [report checker](https://ericsabate.com/power-bi-report-checker.html), [unused measures and columns](https://ericsabate.com/power-bi-unused-measures-columns.html), [date table](https://ericsabate.com/power-bi-date-table-generator.html), [time measures](https://ericsabate.com/power-bi-time-intelligence-generator.html), [SVG measures](https://ericsabate.com/power-bi-svg-measure-generator.html) and [themes](https://ericsabate.com/power-bi-theme-generator.html).

## Want the whole report built?

Report Studio is the paid one. It builds the pages on your own model: menu, filters, cards, charts, tooltips and a guide. [See a report before and after](https://ericsabate.com/skills.html).

## Ideas and problems

If a skill saved you time, a star helps other Power BI people find it. If it got something wrong, that is even more useful: [open an issue](../../issues) or write to me on [LinkedIn](https://www.linkedin.com/in/ericsabate/).

Made by Eric Sabaté Muga. MIT license. Power BI is a trademark of Microsoft. This is an independent project.
