# How to use Askme What-If

**For:** college staff who use Braid's dashboards: advisors, student support, and leadership.

**Where:** Ask Your Data › **Askme What-If** in the sidebar, part of **Askme with AI**. It's marked *Experimental*.

Askme What-If answers questions like *"What if 20 more students passed gateway math in their first year?"*
It looks at your own students and shows two things:

- the **gap**: how much more often students who did something (for example, passed gateway math) came back the next fall than students who didn't
- an **estimate**: what your college's rate could be if more students did it

> **An estimate, not a prediction.** Askme What-If looks at students who already did something. Those students may
> differ in other ways too, like more time to study or more support at home. So read every estimate as *"up to
> about"*. It shows where it may be worth focusing, not what will happen.

## Who can use it

- Askme What-If comes with **Askme with AI**, which your Braid administrator gives each person. Analysts have it by
  default. It looks at the same students as **Student Overview**.
- Choosing from the lists uses no AI at all. Only the *Ask a what-if* box sends your question to an AI service.
  Without it, you choose from the lists. Everything else on the page works the same.

## 1. Choose what to explore

At the top of the page:

| Choice | What it means |
| --- | --- |
| **Outcome** | What you want more of. **Retention**: students still enrolled at *your college* the next fall. **Persistence**: students still enrolled *anywhere* the next fall. |
| **What if more students…** | Something your college can help students do: enroll full-time in their first term, complete gateway math in year 1, complete gateway English in year 1, earn 12 or more credits in year 1, or get tutoring in year 1. |
| **Cohorts** | **Latest cohort**, or the **Last 3** or **Last 5** cohorts combined. |

The page names the college you're looking at, such as *Exploring Example College B*.

You'll only see things your college can change. Age, gender, race and first-generation status are not on the list.
Those describe who students are, not something to change.

**Tutoring** needs your college's own tutoring records in Braid. Until they're uploaded, the page says there isn't
enough data yet.

### Or ask in plain English

If you've been given Askme with AI, type a question in **Ask a what-if**, for example:

- *What if 20 more students completed gateway math?*
- *Would tutoring help more students persist?*
- *How many tutoring sessions would it take to get retention to 75%?* (fills in **Set a goal**)
- *We can run 300 tutoring sessions. What would that do for retention?* (fills in the **Askme Planner**)

The page then shows how it read your question, for example *"Read as Retention: what if 20 more students completed
gateway math in year 1?"*. It also fills in the choices below, as if you'd picked them yourself.

- **The AI only chooses the outcome and the lever, and copies the numbers you typed** (students, a goal, or
  sessions). Every number on the page comes from your college's database. The AI never sees student records.
- **Ask about groups, not people.** Don't type a student's name, ID or email. The page stops IDs and emails before
  anything is sent, but it can't always tell when a name is a person.
- If your question isn't about something a college can change, the page says so and suggests what you can explore.

## 2. Read the answer

### Today → with more students

The big numbers show **Today's** rate and the estimate **With N more** students. Under the estimate is its likely
range. The bar below shows the same thing as a picture: the line is today, the dot is the estimate, and the shaded
band is the range.

Move the **Students who move** slider to change how many more students are counted. It goes from 0 up to every
student who hasn't done it yet. The estimate updates as you move it.

*Example, with made-up numbers:* Today 61% → about 64% with 20 more, likely 62% to 66%.

### "This gap could go either way"

Sometimes the difference between the two groups is too small or too uncertain to tell which way it goes. The
estimate is then shown in grey with **could go either way**, and the page explains why. It means that moving
students across this lever **might not change the outcome at all**.

This happens more at smaller colleges, because a few students can swing a rate a lot. Try **Last 3** or **Last 5**
for a steadier read. Keep in mind that combining cohorts averages over several years, so a recent change can look
smaller.

### How the two groups compare

This card shows the two groups side by side, for example *Completed* vs *Not completed* gateway math. Each bar
shows how many of them reached the outcome (*"98 of 160 students"*). Below the bars, one sentence says how far apart
they are, for example *"Retention is 14 points higher for students who completed gateway math in year 1 than for the
rest"*, and how sure that is. With few students, it says the real difference could go either way.

### Set a goal

Type a target, such as *Retention of 65%*, and the page says about how many more students would need to do this
to get there. If the lever alone can't reach it, the page says so and gives the highest rate it could reach.

### Askme Planner: what would it take?

For tutoring, the **Askme Planner** card turns students into work. It starts from what your own tutoring upload
says: how many sessions each tutored student took in their first year, in the same cohorts. Change that number to
plan for more or fewer sessions.

- It reads the slider: *20 more students × 6.4 ≈ 128 tutoring sessions*.
- **Or start from what you can offer:** type the sessions you can run, and the slider moves to the students they
  serve, so the estimate above shows what that could mean.
- Under **Set a goal**, **Plan these students** moves the slider to the students the goal takes.

The Planner shows only for levers whose work your data measures. Today that's tutoring.

### How this was measured

Open this at the bottom to see the exact counts for each group, the definition of the outcome, which cohorts were
used, and the query that ran. It also says how many students were left out because the data doesn't say which group
they're in.

## 3. Save it as a Student Insight

Under **Save as a Student Insight**, choose **Draft a Student Insight**. Braid writes up the *measured gap* (not the estimate) as
a Student Insight: the outcome across cohorts, split by the lever.

- **Analysts** can **Save as draft**, then publish it from the Student Insight Builder. Once published, **Askme**
  answers it for every college, always from the latest data.
- **Everyone else** can copy the draft and send it to an analyst.
- If a published Student Insight already shows the same thing, the draft says so, so nothing is duplicated.

## Good to know

- **No student is ever shown on their own.** If either group has fewer than 10 students, the page doesn't show the
  gap. It explains why and suggests combining cohorts.
- **Only students whose outcome is known are counted.** The newest cohort counts once its next fall has passed.
- **Results use the latest data** your college has loaded into Braid.
- **What you explore is recorded** in Braid's activity log (your choices and the counts, never student records), so
  your administrator can see how the page is used.
