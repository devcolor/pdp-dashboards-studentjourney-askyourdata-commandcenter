# Askme What-If for administrators

**For:** Braid administrators: the college's SuperAdmins, who decide who can use AI and which models it may use.

**Where:** Command Center › **AI Settings** (who has it, AI on or off, allowed models) and Command Center ›
**Usage & Activity** (what was asked and what went wrong).

Askme What-If works without AI. People pick an outcome and a lever from lists, and every number comes from the
college's database. AI does one small job: when someone types a question in **Ask a what-if**, it reads the question
into those same choices. This guide covers what you control, what people see when AI can't be used, and what Braid
records.

## Who can use it

Askme What-If is part of **Askme with AI**, one switch given to each person. It opens the whole section: **Askme
Analyst** and **Askme What-If**.

- **Analysts and SuperAdmins** have it by default. SuperAdmins always keep it.
- **Anyone else** can be given it in AI Settings › **Who has each AI feature**. Search by name or email, then turn on
  **Askme with AI** for that person.
- Taking it away hides the whole Askme with AI section from that person.
- Each change is recorded, for example *"Gave Ada Lovelace Askme with AI"*.

**Giving it out costs little.** Choosing from the lists never calls AI. Only a question typed in *Ask a what-if*
does, and What-If uses the smallest model that reads questions reliably.

## Turning AI on and off

Three things must all be on before a question reaches an AI model:

| Switch | Where | Who changes it |
| --- | --- | --- |
| **The server's AI switch** | The server's settings (ASK_AI_ENABLED) | Whoever runs Braid's server. While it's off, AI Settings says *"AI is turned off on the server"*. |
| **AI for the whole college** | AI Settings | A SuperAdmin. Off stops every AI answer, on every page, for everyone, at once. |
| **Askme with AI** | AI Settings › Who has each AI feature | A SuperAdmin, one person at a time. |

Until a SuperAdmin first changes AI Settings, AI is on and every model is allowed.

Turning AI off for the college doesn't take Askme with AI from anyone. Those choices are kept for when it's back on.

## Which AI model it uses

Askme What-If tries **Claude Haiku 5.5** first, then **Claude Sonnet 5.5** as its backup. It uses the first one
that **Allowed models** in AI Settings allows.

| Allowed | What happens |
| --- | --- |
| Haiku 5.5 | Haiku 5.5 reads every question. This is the usual case. |
| Sonnet 5.5, not Haiku 5.5 | Sonnet 5.5 reads them. It works the same, but costs more per question. |
| Neither | The *Ask a what-if* box is replaced by a note. The lists still work. |

The **Used by** column in Allowed models shows *"Askme What-If"* beside Haiku 5.5 and *"Askme What-If (backup)"*
beside Sonnet 5.5. So before you untick a model, you can see what it stops.

### Why these models

Every AI use in Braid picks its model by one rule:

- **The more the AI writes, the stronger the model.** Askme Analyst writes a full Student Insight, so it uses
  Claude Opus 5.5.
- **When it only reads a question into choices, the smallest model that reads it reliably.** Askme What-If only
  picks an outcome, a lever and a number of students, so it starts with Haiku 5.5.
- **A real check decides, not a guess.** We checked Haiku 5.5 on realistic questions, and it read them right, in 1 to 3 seconds. See *What
  we tested in Askme What-If*.

Each use has a backup, so one model being unticked doesn't stop it.

## When AI can't be used

The page says why before anyone asks. Everything except the *Ask a what-if* box keeps working.

| What people see | Why | What to do |
| --- | --- | --- |
| *AI is turned off on Braid's server* | The server's switch (ASK_AI_ENABLED) is off | Ask whoever runs Braid's server to turn it on. AI Settings can't. |
| *AI answers are turned off for your college* | AI for the whole college is off | Turn it on in AI Settings. |
| *AI is on, but not for Askme What-If* | Neither Haiku 5.5 nor Sonnet 5.5 is allowed | Tick one of them in Allowed models. |
| *AI isn't set up on this server yet* | The server has no Anthropic API key | Ask whoever runs Braid's server to set ANTHROPIC_API_KEY. |

A question asked anyway in one of these states is recorded, unanswered, so you can see that people wanted it.

## When a question fails

Sometimes the AI service can't answer. The person sees one of three messages:

| Message | Kinds of failure | What to do |
| --- | --- | --- |
| *Askme What-If couldn't reach its AI service just now. Try again in a moment.* | timeout, busy, overloaded, unreachable, unusable reply | Nothing, usually. If it keeps happening, check the AI provider's status page. |
| *The AI service declined this question. Try asking it another way.* | declined | Nothing. The person can rephrase or pick from the lists. |
| *Askme What-If can't connect to its AI service. Please let your Braid administrator know. Reference: …* | key rejected, unexpected | Needs you. See below. |

### "Please let your Braid administrator know"

This means the problem won't go away by trying again:

- **key rejected**: the AI provider refused the server's API key. It may have expired, been revoked, or run out of
  credit. Ask whoever runs Braid's server to check it.
- **unexpected**: the AI service answered with an error Braid doesn't recognize. Ask whoever runs Braid's server to
  look at its logs around that time.

The **Reference** in the message points to the matching row in Usage & Activity. Paste it into the **Reference** box
there; pasting the whole message works too. The row reads *"Askme What-If couldn't read …"* and names the model and the
kind of failure, for example *(key rejected)*.

## What Braid records

Everything below is in Usage & Activity › **About: Questions**. Braid never records student records here: only
choices, counts and questions.

| Shown as | When | What's kept |
| --- | --- | --- |
| *Measured a what-if: Retention by completed gateway math in year 1, 2023 cohort* | Someone looks at a what-if, picked from the lists or read from a question | The outcome, the lever, the cohorts, each group's counts, how many students were moved, any goal, and how long it took |
| *Asked Askme What-If "…", read by Claude Haiku 5.5* | Someone types a question | The question, what it was read as, the model, its tokens and how long it took. *(no fit)* when it couldn't be read as something a college can change. |
| *Asked Askme What-If "…" while AI couldn't be used* | A question asked while AI was off or not set up | The question and the reason |
| *Askme What-If couldn't read "…": Claude Haiku 5.5 failed (…)* | The AI service failed | The question, the model, the kind of failure and how long it took |

Changes to the switches are recorded too, under **About: People** and **About: AI Settings**.

### Questions about students

People are asked to ask about groups, not people. Braid backs that up in two ways:

- **IDs and emails are stopped before anything is sent.** A question with an email address, a long ID number or
  something like *"student 12345"* is refused on the page. It never reaches the AI service and isn't recorded.
- **Questions about one person are declined, and their text isn't kept.** A name can't always be told from a place
  by a pattern, so the AI flags a question about one student. The page declines it, and the row shows *"[question
  not kept: it was about one person]"* instead of the question.

## Good to know

- **The AI only sees the question and the list of choices.** It never sees student records or results.
- **No group smaller than 10 students is shown.** This holds whether AI is on or off.
- **The numbers never depend on the model.** Any model that reads a question the same way gives the same answer,
  because the page counts it from the database.
- **Askme What-If is marked Experimental.** Its wording and limits may change as colleges use it.
