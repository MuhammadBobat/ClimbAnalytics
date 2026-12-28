# Back-end test fixtures

`own_clips_v0.json`: a fixed copy of `evaluation/labels/own_clips_v0.json` as committed in `55467e0` (last changed in
`7151fa5`), taken with `git show`, not from the working file. `test_labelling.py` and `test_tips.py` read this copy, so they
pass whether or not the live labels file has uncommitted changes. Do not update it from a labelling session in progress;
refresh it only from a committed version, on purpose, and fix the tests that pin its content.
