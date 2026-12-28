"""Reviews one pull request (.github/workflows/review.yml, README). It comments; it never changes code.

start.py     says whether the pull request may be reviewed, and at which commits
prepare.py   collects the changed code, without lines that look like a secret
ai.py        asks a model to review it; no tools, no GitHub access
post.py      checks every finding against the diff and writes the comments

Standard library only: the jobs that hold a key install nothing.
"""
