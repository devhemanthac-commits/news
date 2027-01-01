# Daily News Digest

Your daily news briefing, organized by category. Open a branch below to read its latest headlines and AI summaries.

| Category | News branch | Coverage |
| --- | --- | --- |
| General | [Read general news](https://github.com/devhemanthac-commits/news/tree/general#readme) | World news and major events |
| Stock market | [Read stock market news](https://github.com/devhemanthac-commits/news/tree/stock-market#readme) | Markets, investing and finance |
| Technology | [Read tech news](https://github.com/devhemanthac-commits/news/tree/tech#readme) | Technology, AI and digital products |
| Business | [Read business news](https://github.com/devhemanthac-commits/news/tree/business#readme) | Companies and the economy |
| Science | [Read science news](https://github.com/devhemanthac-commits/news/tree/science#readme) | Research, space and the environment |
| Sports | [Read sports news](https://github.com/devhemanthac-commits/news/tree/sports#readme) | Sport headlines and results |
| Health | [Read health news](https://github.com/devhemanthac-commits/news/tree/health#readme) | Health reporting and medical research |

**Scheduled refresh:** daily at 06:17 UTC through [GitHub Actions](https://github.com/devhemanthac-commits/news/actions/workflows/daily-news.yml). GitHub may delay scheduled runs. Each category README shows its last successful update.

The workflow reads category RSS feeds, selects up to five recent unique headlines, summarizes them with Gemma 4 26B A4B via OpenRouter, and commits updates to the corresponding branch. This page stays an index; category digests live in their branches.

**Activation:** add the `OPENROUTER_API_KEY` repository secret, then run **Actions → Daily category news → Run workflow**. See [SETUP.md](SETUP.md) for configuration and troubleshooting.
