# Daily category news setup

## Activate

1. Open [repository Actions secrets](https://github.com/devhemanthac-commits/news/settings/secrets/actions) and add a repository secret named `OPENROUTER_API_KEY` using your [OpenRouter API key](https://openrouter.ai/settings/keys). Never commit the key.
2. Open [Daily category news](https://github.com/devhemanthac-commits/news/actions/workflows/daily-news.yml), choose **Run workflow**, and select `main`.
3. Confirm that each category job commits its updated README. Daily runs then happen automatically at 06:17 UTC; your laptop can be off.

For a no-cost connectivity check before adding a key, select **fetch_only** in the manual run form. This checks every branch, runs the tests, and fetches recent feeds without calling AI or making commits. Leave it unchecked to generate summaries; scheduled runs always generate summaries.

The manual **category** selector can refresh one branch; leave it set to **all** to refresh every branch. Scheduled runs always include all seven. Category jobs run one at a time to reduce pressure on the free endpoint. HTTP 429 errors are retried after 30–60 seconds, respecting numeric `Retry-After` headers within that range, for up to three attempts. Exhausted daily quotas or unavailable upstream capacity still require waiting for the provider to recover; existing news stays intact.

The schedule and generator live on `main`. The workflow checks out the latest generator from `main`, then updates each category branch independently. Keep code/configuration edits on `main`; no copying code into category branches is needed.

## Categories and settings

| Config file on main | Published branch |
| --- | --- |
| `configs/general.json` | `general` |
| `configs/stock-market.json` | `stock-market` |
| `configs/tech.json` | `tech` |
| `configs/business.json` | `business` |
| `configs/science.json` | `science` |
| `configs/sports.json` | `sports` |
| `configs/health.json` | `health` |

Edit RSS/Atom feed URLs, `max_articles` (1–20), `max_age_hours` (1–168), or `keywords` in each config. Empty keywords include all news in those category feeds. Otherwise, stories must contain at least one keyword in their headline or excerpt. Selection uses recency and deduplicates exact URLs and normalized titles; differently titled reports of the same event may still appear.

The default is five stories per category from the last 36 hours. Stock market news uses a 96-hour window to accommodate weekends. That branch contains market reporting, not live prices or investment advice.

The default AI model is `google/gemma-4-26b-a4b-it:free` via OpenRouter. Set an `OPENROUTER_MODEL` Actions repository variable to override it for all categories, or change `model` in individual configs. The model must support OpenRouter Chat Completions with JSON mode and reasoning. The free Gemma endpoint accepts JSON mode rather than strict JSON Schema routing; the generator validates structure, IDs, and completeness locally before writing anything. There is one AI request per category with fresh news, with up to three attempts for transient HTTP failures. Review provider usage and Actions quotas in your accounts.

The model is the [free Gemma 4 26B A4B variant](https://openrouter.ai/google/gemma-4-26b-a4b-it:free). Free endpoint availability and [OpenRouter rate limits](https://openrouter.ai/docs/api/reference/limits) apply; a quota or capacity failure preserves the previous digest. No fallback model is configured. Each category is a single independent conversation with reasoning enabled; only the final summary content is parsed and published. Reasoning fields are never printed or written to README files.

Change `cron: '17 6 * * *'` in `.github/workflows/daily-news.yml` to adjust the UTC time. GitHub schedules run on the default branch, may be delayed, and may be disabled after 60 days of inactivity in public repositories. Bot commits to category branches do not change this GitHub rule. See [GitHub scheduling documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

To add a category: create its branch with a README containing exactly one digest marker pair, add a config file on main, add its branch name to the workflow matrix, and link it from the main README. Branch names cannot contain spaces.

## Reliability

Only content between `<!-- NEWS-DIGEST:START -->` and `<!-- NEWS-DIGEST:END -->` is replaced. RSS excerpts are untrusted data; AI is asked to paraphrase them without inventing facts. Story IDs and summary completeness are checked, text is escaped, and source links come from feeds. Updates are atomic.

An unavailable feed is skipped with a warning. If every feed fails, the AI request fails, or README markers are malformed, that category job fails and its previous README stays unchanged. Other categories continue. If no recent matching news is available, no update is made. An unchanged digest produces no commit. Summaries describe feed headlines and excerpts, not full-article analysis.

The workflow uses the built-in GitHub token with `contents: write`. Organization policies and branch protection must permit writes to category branches; the workflow does not bypass protections. It rebases before pushing to preserve intervening commits and fails on conflicts. It runs only on schedule or manual dispatch, avoiding recursive runs.

## Local checks

Python 3.11+ is required; no external packages are needed.

```shell
python -m unittest discover -s tests -p "test_news_digest.py" -v
python scripts/news_digest.py --config configs/tech.json --readme path/to/category/README.md --fetch-only
```

`--fetch-only` makes no AI calls and changes no files. For a complete local update, export `OPENROUTER_API_KEY` and omit `--fetch-only`. Use a category README with valid markers, rather than the index README on main.
