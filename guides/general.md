# What to look for in a review

Report, in this order of importance:

1. Bugs: wrong results, unhandled errors, wrong conditions, resources left open, races.
2. Security: input that reaches SQL, a shell, a file path or a web request unchecked; a check that can be skipped or
   was removed; personal data or keys in a log.
3. Clean code: a name that misleads, a function that does several jobs, the same logic written twice, dead code, a
   comment that says something else than the code, needless complexity.

Do not report: formatting, import order, missing docstrings or type hints, praise, or anything you are not sure is a
real problem in the code shown. Other tools already check syntax, style and secrets.
