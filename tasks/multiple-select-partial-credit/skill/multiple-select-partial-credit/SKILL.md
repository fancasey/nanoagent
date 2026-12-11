---
name: multiple-select-partial-credit
description: Score multiple-select quizzes with a points key, per-distractor deductions, voided items and an auditable grade export.
---

# Grade a multiple-select quiz

The key CSV gives one row per question: Question, Correct Options, Points, Wrong Option Deduction and Status. Correct Options lists the option labels separated by spaces. Status is active or void. The responses CSV gives one row per student and question with Student, Question and Selected Options. An empty cell means no options selected.

Ignore void questions completely. For each active item, award its points divided equally among the distinct keyed options. Subtract the wrong-option deduction for each distinct selected label absent from the key. Clamp each item to zero before adding it to the student total. A selection is a set, even when the export repeats a label. An absent response to an active item is blank.

## Output format

Write grades.csv with columns Student, Points, Possible, Full Credit Items. Include each student present in the export once, in first appearance order. Points is the sum of the item's earned points. Possible is the sum of active item points. Full Credit Items is the count of active items on which the student earned all the available points. Write Points and Possible to exactly two decimal places, rounding the final totals half up. Use a whole number for Full Credit Items.
