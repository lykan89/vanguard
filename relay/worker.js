// Vanguard's relay, one Cloudflare Worker (README, "Set up"). The GitHub App tells it about every pull request, and it
// starts review.yml for those that get a review. It holds two secrets:
//   WEBHOOK_SECRET   the App signs each message with it
//   DISPATCH_TOKEN   may start runs in the repository vanguard, nothing else
// Nothing of a message is logged.
const OWNER = "lykan89";
const START = `https://api.github.com/repos/${OWNER}/vanguard/actions/workflows/review.yml/dispatches`;
const ACTIONS = ["opened", "synchronize", "reopened", "ready_for_review"];
const MAX_BYTES = 2_000_000;

const say = (status, text) => new Response(`${text}\n`, { status });

async function read(request) {
  const parts = [];
  let size = 0;
  for await (const part of request.body ?? []) {
    size += part.length;
    if (size > MAX_BYTES) return null;
    parts.push(part);
  }
  return new Blob(parts).arrayBuffer();
}

async function isSigned(body, header, secret) {
  const hex = /^sha256=([0-9a-f]{64})$/.exec(header ?? "")?.[1];
  if (!hex || !secret) return false;
  const algorithm = { name: "HMAC", hash: "SHA-256" };
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), algorithm, false, ["verify"]);
  const signature = Uint8Array.from(hex.match(/../g), (byte) => parseInt(byte, 16));
  return crypto.subtle.verify("HMAC", key, signature, body);   // takes the same time for every wrong signature
}

function getsReview({ action, repository, pull_request: pull }) {
  return ACTIONS.includes(action) && repository?.owner?.login === OWNER && repository.private === false
    && pull?.draft === false && Number.isInteger(pull.number)
    && pull.head?.repo?.full_name === repository.full_name;   // not from a fork
}

async function start(repository, number, token) {
  try {
    const answer = await fetch(START, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, Accept: "application/vnd.github+json", "User-Agent": "vanguard-relay",
        "Content-Type": "application/json", "X-GitHub-Api-Version": "2022-11-28" },
      body: JSON.stringify({ ref: "main", inputs: { repository, pull: String(number) } }),
    });
    return answer.ok ? say(202, "started") : say(502, `GitHub did not start the review: HTTP ${answer.status}`);
  } catch {
    return say(502, "GitHub could not be reached");
  }
}

export default {
  async fetch(request, env) {
    if (request.method !== "POST") return say(405, "POST only");
    const body = await read(request);
    if (!body) return say(413, "too large");
    if (!(await isSigned(body, request.headers.get("X-Hub-Signature-256"), env.WEBHOOK_SECRET))) return say(401, "not signed");
    if (request.headers.get("X-GitHub-Event") !== "pull_request") return say(200, "nothing to do");
    let event;
    try {
      event = JSON.parse(new TextDecoder().decode(body));
    } catch {
      return say(400, "not JSON");
    }
    if (!getsReview(event ?? {})) return say(200, "nothing to do");
    return start(event.repository.full_name, event.pull_request.number, env.DISPATCH_TOKEN);
  },
};
