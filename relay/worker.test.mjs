// node --test relay/worker.test.mjs
// The relay against a fake GitHub: what starts a review, and what does not.
import assert from "node:assert/strict";
import { createHmac } from "node:crypto";
import { afterEach, beforeEach, test } from "node:test";
import relay from "./worker.js";

const env = { WEBHOOK_SECRET: "a-test-value", DISPATCH_TOKEN: "another-test-value" };
const realFetch = globalThis.fetch;
const realLog = { ...console };
let calls, answer, logged;

beforeEach(() => {
  [calls, logged, answer] = [[], [], () => new Response(null, { status: 204 })];
  globalThis.fetch = async (url, options) => { calls.push({ url: String(url), ...options }); return answer(); };
  for (const name of ["log", "info", "warn", "error", "debug"]) console[name] = (...what) => logged.push(what.join(" "));
});
afterEach(() => { globalThis.fetch = realFetch; Object.assign(console, realLog); });

function event(change = () => {}) {
  const repo = { full_name: "lykan89/some-project", private: false, owner: { login: "lykan89" } };
  const body = { action: "opened", repository: repo,
    pull_request: { number: 7, draft: false, head: { repo: { full_name: repo.full_name } }, base: { repo: { full_name: repo.full_name } } } };
  change(body);
  return body;
}

function send(body, { headers = {}, secret = env.WEBHOOK_SECRET, method = "POST" } = {}) {
  const text = typeof body === "string" ? body : JSON.stringify(body);
  const signature = "sha256=" + createHmac("sha256", secret).update(text).digest("hex");
  const all = { "X-GitHub-Event": "pull_request", "X-Hub-Signature-256": signature, ...headers };
  for (const name of Object.keys(all)) if (all[name] === null) delete all[name];
  return relay.fetch(new Request("https://relay.test/", { method, headers: all, body: method === "GET" ? undefined : text }), env);
}

for (const action of ["opened", "synchronize", "reopened", "ready_for_review"]) {
  test(`${action} starts one review`, async () => {
    assert.equal((await send(event((b) => { b.action = action; }))).status, 202);
    assert.equal(calls.length, 1);
    const [call] = calls;
    assert.equal(call.url, "https://api.github.com/repos/lykan89/vanguard/actions/workflows/review.yml/dispatches");
    assert.equal(call.method, "POST");
    assert.equal(call.headers.Authorization, `Bearer ${env.DISPATCH_TOKEN}`);
    assert.deepEqual(JSON.parse(call.body), { ref: "main", inputs: { repository: "lykan89/some-project", pull: "7" } });
  });
}

for (const [name, options] of Object.entries({
  "a wrong secret": { secret: "wrong" },
  "no signature": { headers: { "X-Hub-Signature-256": null } },
  "half a signature": { headers: { "X-Hub-Signature-256": "sha256=ab" } },
  "the old kind of signature": { headers: { "X-Hub-Signature-256": "sha1=" + "a".repeat(40) } },
})) {
  test(`${name} is refused`, async () => {
    assert.equal((await send(event(), options)).status, 401);
    assert.equal(calls.length, 0);
  });
}

test("the signature is checked before the body is read as JSON", async () => {
  assert.equal((await send("not json", { secret: "wrong" })).status, 401);
  assert.equal((await send("not json")).status, 400);
});

test("a relay without its secret refuses everything", async () => {
  const text = JSON.stringify(event());
  for (const secret of [undefined, ""]) {
    const signature = "sha256=" + createHmac("sha256", "").update(text).digest("hex");
    const request = new Request("https://relay.test/", { method: "POST", body: text,
      headers: { "X-GitHub-Event": "pull_request", "X-Hub-Signature-256": signature } });
    assert.equal((await relay.fetch(request, { ...env, WEBHOOK_SECRET: secret })).status, 401);
  }
  assert.equal(calls.length, 0);
});

for (const [name, change] of Object.entries({
  "another action": (b) => { b.action = "closed"; },
  "a draft": (b) => { b.pull_request.draft = true; },
  "a fork": (b) => { b.pull_request.head.repo.full_name = "stranger/some-project"; },
  "a fork that is gone": (b) => { b.pull_request.head.repo = null; },
  "a private repository": (b) => { b.repository.private = true; },
  "a repository that doesn't say if it is private": (b) => { delete b.repository.private; },
  "another owner": (b) => { b.repository.owner.login = "stranger"; },
})) {
  test(`${name} starts nothing`, async () => {
    assert.equal((await send(event(change))).status, 200);
    assert.equal(calls.length, 0);
  });
}

test("another event starts nothing", async () => {
  assert.equal((await send(event(), { headers: { "X-GitHub-Event": "ping" } })).status, 200);
  assert.equal(calls.length, 0);
});

test("only POST, and only up to 2 MB", async () => {
  assert.equal((await send(event(), { method: "GET" })).status, 405);
  assert.equal((await send(event((b) => { b.filler = "x".repeat(2_000_001); }))).status, 413);
  assert.equal(calls.length, 0);
});

test("when GitHub refuses, the App's list of deliveries shows it", async () => {
  answer = () => new Response("Bad credentials", { status: 401 });
  assert.equal((await send(event())).status, 502);
  answer = () => { throw new TypeError("network"); };
  assert.equal((await send(event())).status, 502);
});

test("no answer and no log holds the token or the secret", async () => {
  for (const status of [204, 401]) {
    answer = () => new Response(status === 204 ? null : env.DISPATCH_TOKEN, { status });
    const said = await (await send(event())).text() + logged.join("\n");
    assert.ok(!said.includes(env.DISPATCH_TOKEN) && !said.includes(env.WEBHOOK_SECRET));
  }
});
