# Labeling rules (frozen after the first eval run)

Label each (profile, job) pair `1` (relevant) or `0` (not relevant).

1 = a reasonable person with this profile would be glad to see this job in their
    top results AND the job breaks none of their stated never-takes.
0 = anything else.

How to judge:
- Read the full posting, not a summary and not any model's reason.
- Judge from the profile's stated wants and never-takes only. Do not add
  preferences the profile did not state.
- A job is a 0 if its responsibilities or requirements clearly involve something listed in the candidate's never-takes. Don't reject a job merely because an excluded word appears in an unrelated context.
- Seniority: if the profile states a level, the job must plausibly match it.
  If it states no level, ignore level.
- Doubtful cases: ask "would this person apply?" If yes, 1. If you cannot decide
  after one read, write a note in the `note` field and choose 0.

Process:
- Label in the shuffled order the export gives. Do not look at any ranking,
  score or reason while labeling.
- Never change a label after seeing any system's results.
- Fixing a clear typo or mis-click is allowed only before the first eval run,
  and must be listed in `evals/label_fixes.md`.