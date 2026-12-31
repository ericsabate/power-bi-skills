# Example: a report with eight faults

`shops` is a Power BI project with invented data. It opens in Power BI Desktop. Try report-check on it, or ask your agent: "Review the report in examples/shops. Start with what is broken."

On Windows, keep the folder in a short path such as `C:\reports`. Windows stops at 259 characters.

| Fault | Where | What the reader notices |
|---|---|---|
| A measure that was renamed | Where do we really make money? | The chart shows an error |
| Past the edge of the page | What sells at the weekend? | The chart is cut |
| Two charts on top of each other | Top left | November and December are hidden |
| Pale title | Do we sell more units, or only dearer? | Contrast of 1.8. It should be 4.5 |
| Text of 7 points | What sells at the weekend? | The title can't be read on a projector |
| A division with "/" | Weekend share | It can show an error or infinity when there are no sales |
| A filter in both directions | Sales and Product | Filters travel where nobody expects them |
| Years that add up | Date[Year] | A table shows 739,125 instead of 2025 |

The score is 70 out of 100. After you fix the eight it goes up to 98. What is left is a layout for phones and the date of the data.
