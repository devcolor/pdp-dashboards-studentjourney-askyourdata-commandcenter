# How Askme What-If works

**For:** college staff, partners and anyone deciding whether to trust what Askme What-If shows. No technical
background needed.

Colleges often ask *"If we helped more students do X, how many more would come back?"* Askme What-If gives a careful,
honest first answer from each college's own students. This page explains how it gets that answer, what it can and
can't tell you, and where AI fits.

## The idea in one example

Askme What-If compares two groups of students from the same cohort, on one outcome. *Made-up numbers, to keep the
math easy:*

| Group | Students | Came back the next fall | Rate |
| --- | --- | --- | --- |
| Completed gateway math in year 1 | 80 | 58 | 72.5% |
| Didn't complete it | 120 | 58 | 48.3% |
| **Everyone** | **200** | **116** | **58%** |

1. **The gap.** Students who completed gateway math came back about **24 points** more often.
2. **The estimate.** If **20 more** students had completed it, and they came back as often as the others who did,
   about 5 more students would have come back. That moves the college from **58% to about 60%**.
3. **The goal.** Working the same math backwards gives *"about how many more students would it take to reach 62%?"*

That's all the math there is. It's simple on purpose, so anyone can check it by hand.

## An estimate, not a prediction

The two groups may differ in more than the one thing being compared. Students who complete gateway math in their
first year might also have more time, more support, or stronger preparation. Askme What-If can't separate those
effects, so:

- it says **"about"** and **"up to about"**, never "will"
- every Student Insight it saves says *"A gap shows the groups differ, not that one causes the other"*
- it's a way to see **where it may be worth focusing**, and to start a conversation. It isn't a forecast to budget
  against.

## How it stays honest

- **Every estimate has a range.** Small groups give wobbly numbers, so the page shows a likely range, not just one
  figure. (It's a standard 95% range for a difference between two rates.)
- **It says when it can't tell.** When the range runs from "worse" to "better", the page says plainly that the gap
  *could go either way* and that moving students might not change anything.
- **No student is ever exposed.** If either group has fewer than 10 students, the page doesn't show the gap.
- **Only things a college can change.** The levers are enrolling full-time, gateway math and English in year 1,
  earning 12 or more credits in year 1, and tutoring. Who students *are* (age, gender, race, first-generation status)
  is never offered as something to change.
- **You can see the working.** Every answer can show its counts for each group, the outcome's definition, which
  cohorts were used, and the exact database query that ran.
- **It uses the same data as the dashboards**: each college's own student records, from its latest upload.

## Where AI fits, and where it doesn't

The numbers never come from AI. Every figure is counted from the college's database and worked out with the simple
math above.

AI does one small job, inside Askme with AI, which a college gives each person. When someone types a question in plain
English, Claude, Anthropic's AI model, reads it and picks the matching choices on the page: the outcome, the lever,
and a number of students if the question names one. Then the page works exactly as if the person had picked those
choices themselves.

- **Only the question is sent** to the AI service, never student records or results.
- **AI is optional.** Without it, for example while the college has AI turned off, people pick from the lists and
  get the same answers.
- **The college stays in control.** A college administrator decides who has it, can turn AI off for the whole college
  at once, and chooses which AI models are allowed.
- **It's recorded.** Each question, the model that read it and how long it took go in the college's activity log.

## Askme Planner: from students to work

Askme Planner adds one step: the work the students would take. For tutoring, it divides the sessions in your
tutoring upload by the students who took them, for students in their first year in the same cohorts: say 6.4
sessions each. Twenty more students is then about 128 sessions. It's the same arithmetic both ways, so it can also
say how many students the sessions you can offer would serve. No AI is involved.

## What it doesn't do

- It doesn't predict what will happen to any one student.
- It doesn't learn from a college's data or share it with other colleges. Each college has its own Braid, and its
  data stays there.
- It doesn't use outside data or services to make its numbers.

## Where the data comes from

- **Student records** come from each college's PDP (Postsecondary Data Partnership) cohort files: who started when,
  full- or part-time, credits earned and gateway courses in year 1, and whether they came back the next fall.
- **Tutoring** comes from a college's own tutoring records, once it uploads them to Braid.
- The newest cohort is counted only after its next fall, when its outcome is known.

For what we found when we tried it, see *What we tested in Askme What-If*.
