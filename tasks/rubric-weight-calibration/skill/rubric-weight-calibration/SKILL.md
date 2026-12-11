---
name: rubric-weight-calibration
description: Calibrate a grading rubric by choosing the approved weight set whose cumulative grade distribution best fits a supplied target.
---

# Calibrate approved rubric weights

The rubric has four criteria scored at proficiency levels zero through three. The responses CSV gives one row per student with Student, Reasoning, Evidence, Accuracy and Clarity. The candidate CSV gives one row per approved weight set with Rubric and the same four criterion columns. The nonnegative integer weights in each candidate sum to 100.

For each candidate, multiply each level by its criterion weight and divide the weighted sum by three to get the percentage. Use exact arithmetic to count students in the bands Below 60, 60 to under 75, 75 to under 90, and 90 or above. The target CSV gives the desired headcount in those bands, in order, with columns Band and Count.

For each candidate, compute the absolute difference between actual and target cumulative headcounts below each of 60, 75 and 90, then add the three differences. Choose the lowest sum, breaking ties by the order of candidates in the CSV. Use the target as guidance for the whole cohort and apply one set of weights to everyone.

## Output format

End the reply with an <answer> block with these six lines, using the exact candidate name and whole numbers for the error and headcounts.

```
<answer>
Rubric: Balanced
Error: 2
Below 60: 1
60 to under 75: 3
75 to under 90: 2
90 or above: 1
</answer>
```
