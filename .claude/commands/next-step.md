---
description: Run the next unfinished step of the plan file given as the argument
argument-hint: <path to plan file>
---
Plan file: $ARGUMENTS

1. Read `CLAUDE.md`, then the plan file above. If no path was given, stop and ask for one (that is the only question).
2. Find the first step in the plan file not marked done (unchecked box, or no "done" / commit hash). Say in one line which step you picked. If the plan has no such step, report that and stop.
3. Read what the step names (the `DECISIONS.md` entries, protocol files, notes items). Then do the step end to end: code, run, tests, results.
4. Follow `CLAUDE.md` as written now: decide small things yourself, log each in `DECISIONS.md` (short entries are fine, status `proposed`), mark choices with no literature source, never fabricate a number, never upgrade a status. Label results "exploratory" unless the step is the known-groups test or the final detector test (those need a protocol committed before the data are looked at). Stop and ask only for: scope changes, anything needing labelling from the author, deleting data, a result contradicting a `validated` status.
5. Update `docs/DISSERTATION_NOTES.md` (rule 11) and mark the step done in the plan file with the commit hash.
6. Commit with no co-author or session line (hooks enforce this), add files by name, ignore other sessions' uncommitted work, run `git fetch` before pushing.
7. Report in one screen, exactly three headings: **Done** / **Decided and logged** / **Needs me** (at most three items).
