# Vanguard

Has an AI model review each pull request in this account's public repositories, and comments on code that a reviewer
would question. You read the comments and make the changes yourself: Vanguard never edits code, approves, or blocks a
merge.

The reviewed repositories hold nothing of it: no code, no workflow, no key. A pull request there can't change the bot or
reach its keys.

## What happens on each push to a pull request

1. The GitHub App tells the relay (`relay/worker.js`, a Cloudflare Worker).
2. The relay checks the App's signature and starts `review.yml` here.
3. Three jobs run, each on a machine of its own:

| Part | Does | Holds |
| --- | --- | --- |
| relay | starts a review for an open pull request that is no draft and not from a fork | the App's webhook secret, and a token that may start runs here |
| prepare (`start.py`, `prepare.py`) | asks GitHub whether the pull request may be reviewed, and collects the changed code; lines that look like a secret are taken out | no key |
| ai (`ai.py`) | asks the model to review the lines that were added or removed; findings that don't quote a real one are dropped | the model's API key |
| post (`post.py`) | checks every finding against the change, then writes the comments | the App's key |

You get one summary comment, updated on every push, and one comment per finding on its line. The same finding is not
repeated, also after you resolve it. A review that could not run says so in the summary.

The summary also names the changed files that were **not read**: kinds of files that Vanguard doesn't review (`prepare.py`
lists the ones it does; documents are not among them), deleted and binary files, and files that were only renamed.

To start one by hand: **Actions**, **review**, **Run workflow**, then the repository as `owner/name` and the pull
request's number.

## Set up

Once, in this order. Keep every secret out of files and chats: put it only where a step says.

**1. The relay.** At Cloudflare, make a Worker with the code of `relay/worker.js`. Its address is needed next.

**2. The GitHub App.** In your account, **Settings**, **Developer settings**, **GitHub Apps**, **New GitHub App**:

- Webhook: active, with the Worker's address and a long random secret. Content type JSON.
- Repository permissions: **Pull requests: Read and write**. Nothing else (GitHub adds "Metadata: read" by itself).
- Subscribe to events: **Pull request**.
- Where can it be installed: **Only on this account**.

Then, on the App's page, make a private key, and install the App on the repositories to review.

**3. The relay's token.** A fine-grained personal access token for the repository `vanguard` alone, with **Actions: Read and
write** and nothing else.

**4. The Worker's secrets**, of the type *Secret*: `WEBHOOK_SECRET` (the one from step 2) and `DISPATCH_TOKEN` (step 3).

**5. This repository**, **Settings**, **Environments**. Make two. In both, under **Deployment branches and tags**, choose
**Selected branches and tags** and add the branch `main`, nothing else:

| Environment | Secret |
| --- | --- |
| `model` | `REVIEW_MODEL_API_KEY`: a key made for this alone, with a small spending limit at the provider |
| `github-app` | `APP_PRIVATE_KEY`: the whole text of the App's key file. Delete the file afterwards |

**6. This repository**, **Settings**, **Secrets and variables**, **Actions**, tab **Variables**:

| Name | Value |
| --- | --- |
| `APP_CLIENT_ID` | the client ID on the App's page |
| `APP_SLUG` | the App's short name: the last part of the address of its public page, `github.com/apps/...` |
| `REVIEW_MODEL_BASE_URL` | any OpenAI-compatible API, for example `https://api.deepseek.com`. Only `https://` is accepted, and a redirect is an error |
| `REVIEW_MODEL` | for example `deepseek-flash` |
| `REVIEW_MODEL_EXTRA_BODY` | optional JSON with provider-specific fields, for example `{"reasoning_effort": "low"}` for faster and less thorough reviews |

## Add a repository

Install the App on it (your account's **Settings**, **Applications**, **Configure**). It has to be public and belong to
this account.

`guides/general.md` tells the model what to look for everywhere. For habits of one project, add `guides/<its name>.md`.

## When it goes quiet

1. The App's page, **Advanced**, **Recent deliveries** shows every message to the relay and its answer:

| Answer | Means |
| --- | --- |
| 202 | the review was started: look at the runs under **Actions** here |
| 200 | nothing to do: a draft, a fork, or another kind of event |
| 401 | the webhook secret in the App and in the Worker differ |
| 502 | GitHub refused. Most likely the relay's token has run out: make a new one and replace `DISPATCH_TOKEN` |

2. A red run says in its log what is missing.

## Why it is built this way

- **Outside the reviewed repository.** A workflow in the same repository runs as the pull request brings it, so a branch
  could rewrite the bot or send its key away. The trigger that avoids this, `pull_request_target`, is blocked by default
  in public repositories since December 2026.
- **Three jobs.** The code under review is untrusted text and can speak to the model. So the model gets no tools, and the
  job that asks it can't write to GitHub. The job that can write never sees the model's key.
- **The change is only read.** It is fetched into an empty repository without writing any of its files to the disk.
- **Python's standard library only.** No package can bring in somebody else's code.

What it does not protect from:

- Text in a change can talk the model out of a finding. No comment is no proof that the code is fine.
- The App's key works for every repository the App is installed on. Whoever has it can comment there and edit pull
  requests, but not change code.
- The relay's token can start and cancel runs here and delete their logs. It can't change code or read a key.
- Runs and their files are public, as this repository is. That is why private repositories are refused.
- Whoever can push to `main` here controls all of it. Protect `main` with a ruleset before anybody else gets access.

## Issues found and fixed

[docs/issue-log.md](docs/issue-log.md)

## Tests

`python -m pytest` (needs pytest and PyYAML; tests that need gitleaks skip without) and
`node --test relay/worker.test.mjs`.

## License

[Apache-2.0](LICENSE)
