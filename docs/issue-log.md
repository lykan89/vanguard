# Issue log

What was found wrong in Vanguard, and what was done about it.

| Nr. | Found | Issue | Fix |
| --- | --- | --- | --- |
| V-1 | 2026-12-28, outside review | A changed file of a kind that Vanguard doesn't read (`.json`, `requirements.txt` and others) was skipped without a word, and the summary said "nothing found". | More kinds are read. The summary names the other changed files, and "nothing found" is only said when something was read. |
| V-2 | 2026-12-28, own check of V-1 | A change that only removes lines, for example a permission check, was never sent to the model. | Removed lines are reviewed too, with the comment on the removed line. Deleted files are named in the summary. |
| V-3 | 2026-12-28, while fixing V-1 | A code file with one zero byte is a binary file for git, which shows no line of it. It was skipped, and its lines counted as reviewed after the byte was gone. | The file is named, and all its lines are new once git shows them. The same for a file that was renamed. |
| V-4 | 2026-12-28, outside review | The model's address could be `http://`, and Python sends the key along when a server redirects to another address. | Only `https://` is accepted (`http://` for this machine itself, as in the tests). A redirect is an error. |
| V-5 | 2026-12-28, outside review | Invisible characters, and those that turn the reading direction around, got from the model's answer into a comment. | They are taken out. |
| V-6 | 2026-12-28, outside review | The model's answer, the pages of comments and git's answer were read without a limit. | Each has one. Past it the summary says that the review did not run or is not complete. For comments it only stops reading. |
| V-7 | 2026-12-28, outside review | The prompt told the model that the change is tested, which nobody has checked. | It now says that names not shown may exist elsewhere, and to report only what the code shown does wrong. |

Looked at and left as it is:

- **A limit on the answer's tokens.** Thinking counts towards it, so a low one cuts off good answers. The provider has
  one.
- **Remembering webhook deliveries.** GitHub signs the message but not its delivery ID, so a copy can carry a new one. A
  repeated message can only start the review of a pull request's current state again.
- **Who may start a review by hand.** Whoever has write access here could change the workflow too. That is what a
  ruleset on `main` is for.
