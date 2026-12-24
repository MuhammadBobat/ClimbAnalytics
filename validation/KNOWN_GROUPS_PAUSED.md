# Known-groups validation is PAUSED (D-063, D-064, D-065; proposed; 2026-12-24)

`validation/known_groups_config.json` (and the script, tests and notes that go with it) is committed and **not used**: the Ego-Exo4D Uniandes takes are not usable for the
known-groups test (D-063), the external source changes to The Way Up and the author's own footage (D-064), and the validation waits for the author's own footage and the
AscendMotion reply (D-065). The config is **not deleted and not edited**: its primary setting (D-060) was fixed before any group result and no group result exists.
Resume order: commit the new configs, run the frozen pipeline (D-050) with the 3.6 climb window (D-058), report counts, viewing check, then the tests.
