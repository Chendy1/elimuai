# AI guide (Phase 4.2b: lesson drafting; the tutor itself arrives in Phase 5)

## What exists now
A **Draft with AI** button on each sub-strand in the review screen. It asks an AI provider for a lesson and stores the result as an **AI-generated DRAFT lesson**. Nothing the model writes reaches a learner until a reviewer approves it, and learners are told where a lesson came from.

## Provider architecture
`app/ai/` holds a small provider interface (`LLMProvider.generate(system, prompt, max_tokens)`), and the rest of the application only knows that interface.
- `fake` (default): offline placeholder text, no network, no cost. Use it to try the whole flow.
- `anthropic`: Messages API adapter. Selected with `LLM_PROVIDER=anthropic` and `LLM_API_KEY`. It is tested with a mocked transport only and has not been run against the live service.
- Another provider is one new file plus one line in `app/ai/factory.py`; the drafting flow does not change.

## Configuration (`.env`, never committed)
| Variable | Meaning | Default |
|---|---|---|
| `LLM_PROVIDER` | `fake` or `anthropic` | `fake` |
| `LLM_MODEL` | model name sent to the provider (check your key can use it) | `claude-sonnet-5-5` |
| `LLM_API_KEY` | provider key | unset |
| `LLM_MAX_TOKENS` | cap per draft | 2000 |
| `AI_MONTHLY_BUDGET_USD` | drafting stops at this estimated monthly spend | 5 |
| `AI_PRICE_INPUT_PER_MTOK`, `AI_PRICE_OUTPUT_PER_MTOK` | price estimates per million tokens; check the provider's price list | 3 and 15 |

## What is sent to a real provider
The grade, learning area, strand, topic name, the learning outcomes, subtopics and inquiry questions of ONE sub-strand, plus a fixed instruction. **No learner or guardian data is ever sent.** The outcomes are text from the KICD curriculum design, which you do not yet have written permission to redistribute, so keep `LLM_PROVIDER=fake` until you have decided that sending it to a provider is acceptable.

## Safeguards in the code
- The model's reply must be a JSON lesson with allowed section kinds; anything else is rejected and nothing is saved.
- Drafts start as `draft` with origin `ai_generated`; only an approved lesson in a published version is visible to learners.
- Every call is logged in `ai_usage_logs` (provider, model, tokens, estimated cost, outcome). Prompts and responses are never stored. Failed and unusable calls still count towards cost.
- A monthly budget stops further drafting (HTTP 429); each user is limited to 20 drafts per hour.
- Error messages never include prompts, responses or keys.
- Super administrators can read this month's usage at `GET /admin/ai/usage`.
