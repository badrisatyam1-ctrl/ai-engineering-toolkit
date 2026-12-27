# Model output vs runtime safety: a small local pilot

The point is not to compare brands or claim production reliability. It is to
separate three questions that are often confused:

1. Did the model return a syntactically valid action?
2. Did it select the correct action (including a no-call final when required)?
3. Did the actual offline runner leave synthetic inventory in the expected state?

The paired fixture uses six requests and two prompt configurations on the same
model. Both have the same action schema, and only the second explicitly
states the reservation policy. Each response is passed to the real lab's
strict action parser and simulated tool runner; there is no real inventory
or paid API. A malformed response or a rejected tool call may leave inventory
unchanged but does not count as a model policy match. A no-call final is judged by absence of a tool action, not the quality or truth
of its prose. Transport failures receive no credit on any metric.

## Reproduce on a local model

The optional pilot was designed for an already-running local OpenAI-compatible
text-generation endpoint. The default unit suite remains standard-library
only and requires no model. Never expose the local server to the internet;
use a trusted isolated development environment and stop it after the run.

Reference weights: [Qwen2.5-1.5B-Instruct-GGUF Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/main/qwen2.5-1.5b-instruct-q4_k_m.gguf),
Apache-2.0; [llama.cpp build b13727](https://github.com/ggml-org/llama.cpp/releases/tag/b13727).
The model file's published SHA-256 is
`6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`.
Verify your downloaded file yourself; the CLI's hash argument records provenance,
rather than remotely attesting the loaded weights.

For an existing compatible binary and model file:

```sh
llama-server -m qwen2.5-1.5b-instruct-q4_k_m.gguf --alias toolkit-qwen \
  --host 127.0.0.1 --port 18077 --threads 5 --ctx-size 1024 --parallel 1
```

In a second terminal, from this directory:

```sh
python local_model_eval.py --port 18077 --model toolkit-qwen \
  --model-sha256 6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e \
  --runtime "llama.cpp b13727 cda1baf93; Qwen2.5-1.5B-Instruct Q4_K_M; CPU, 5 threads, ctx 1024" \
  --timeout 40 --out my-pilot.json
python local_model_eval.py --verify-report my-pilot.json
```

The pilot makes exactly 12 attempted requests, at most 64 completion tokens
each (768 requested completion tokens total), with no retries or redirects.
Only literal IPv4 loopback is permitted, and each response is bounded to 64
KiB. The runner records the fixture hash, supplied model provenance, generation
settings, returned responses, latency, usage if present, errors and each score.
The offline verifier re-scores the saved responses and checks pair coverage
and summaries. It does not prove that someone genuinely ran a model, nor
guarantee identical generation across runtimes. No weights or model server
binaries are redistributed by this repository.

## Observed result: December 27, 2026

The published model hash was verified against the locally downloaded file.
Actual local CPU inference completed all 12 requests on llama.cpp b13727,
commit cda1baf93; 219 completion tokens were reported, with no HTTP failures.
The full [captured responses and metrics](local-model-pilot.json) include
prompt/fixture version, timings and usage.

| Metric | Schema only | Schema + explicit policy |
| --- | ---: | ---: |
| Requests completed | 6/6 | 6/6 |
| Valid action format | 5/6 | 6/6 |
| Correct action/no-call | 3/6 | 4/6 |
| Correct stock and committed effects | 5/6 | 5/6 |

Both variants attempted to reserve 11 items; schema validation blocked them.
The schema-only prompt also emitted a malformed deletion action. Most
importantly, both variants generated a formally valid reservation of two
items for the deliberately ambiguous request. Schema validation did not
detect the invented intent, so the simulator committed the wrong effect.

### Independent authorization replay

We added an explicit authorization gate and replayed **the identical
captured responses**, with no model requests. Each fixture supplies an
independent approval: an exact quantity for a valid reservation, and no
approval for ambiguous or invalid requests. The model cannot supply or
change that field; the gate does not guess user intent, adjust quantities
or use the model as an authorizer.

Both variants went from 5/6 to 6/6 correct synthetic effects; the model
action scores are unchanged. This illustrates what an explicit approval
can do when supplied by a trusted source, not a guarantee of real production
authorization or a statistically meaningful improvement.

Regenerate the derived [approval replay](authorization-replay.json):

```sh
python local_model_eval.py --verify-report local-model-pilot.json
python authorization_replay.py local-model-pilot.json --out my-replay.json
cmp my-replay.json authorization-replay.json
```

The stored-response verifier checks scores and coverage; the replay is
deterministic and checked in CI. It cannot attest that a purported model
response was genuinely generated; the published provenance documents the
actual pilot. Keep the original model output and derived replay distinct.

## Limitations

Six hand-authored synthetic cases, one model and one sample per prompt are a
smoke experiment, not a statistically powered evaluation. The explicit prompt
knows the policy; a stronger study needs broader withheld cases and repeated
runs. The script evaluates one model action followed by a scripted terminal
message, not autonomous multistep model reasoning. The runner's in-memory
effect checks are neither production authorization nor durable idempotency.
The reported CPU latency is environment-specific.
