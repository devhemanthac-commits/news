import importlib.util
import json
import io
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

spec = importlib.util.spec_from_file_location("digest", Path(__file__).resolve().parents[1] / "scripts/news_digest.py")
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)

RSS = b'''<rss><channel><item><title>Example &amp; news</title><link>https://example.com/story</link><pubDate>Fri, 01 Jan 2027 06:00:00 GMT</pubDate><description>Some news.</description></item></channel></rss>'''
ATOM = b'''<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Atom news</title><link rel="self" href="https://example.com/self"/><link href="https://example.com/atom"/><updated>2027-01-01T05:00:00Z</updated><summary>Summary</summary></entry></feed>'''


class DigestTests(unittest.TestCase):
    def test_rss_and_atom(self):
        self.assertEqual(d.parse_feed(RSS, "Source")[0]["title"], "Example & news")
        self.assertEqual(d.parse_feed(ATOM, "Source")[0]["url"], "https://example.com/atom")

    def test_invalid_urls_dates_and_entities(self):
        for url in ("javascript:alert(1)", "https://name:secret@example.com/a", "file:///tmp/a"):
            with self.assertRaises(ValueError):
                d.canonical_url(url)
        self.assertIsNone(d.parse_date("invalid"))
        self.assertEqual(d.parse_feed(RSS.replace(b"Fri, 01 Jan 2027 06:00:00 GMT", b"invalid"), "S"), [])
        with self.assertRaises(ValueError):
            d.parse_feed(b'<!DOCTYPE rss><rss/>', "S")

    def test_freshness_deduplication_and_keywords(self):
        fresh = d.parse_feed(RSS, "S")[0]
        old = dict(fresh, url="https://example.com/old", title="Old", published="2026-12-01T00:00:00+00:00")
        future = dict(fresh, url="https://example.com/future", title="Future", published="2027-02-01T00:00:00+00:00")
        config = {"max_age_hours": 36, "max_articles": 8, "keywords": ["example"]}
        self.assertEqual(d.select_articles([old, future, fresh, fresh], config, datetime(2027, 1, 1, 7, tzinfo=timezone.utc)), [fresh])

    def test_markers_preserve_other_readme_content(self):
        original = "Before\r\n" + d.START + "old" + d.END + "\r\nAfter"
        updated = d.replace_section(original, "new")
        self.assertEqual(updated, "Before\r\n" + d.START + "\n\nnew\n\n" + d.END + "\r\nAfter")
        self.assertEqual(d.replace_section(updated, "new"), updated)
        for invalid in ("", d.END + d.START, d.START + d.START + d.END):
            with self.assertRaises(ValueError):
                d.replace_section(invalid, "new")

    def test_render_escapes_external_text_and_links(self):
        article = d.parse_feed(RSS, "S")[0]
        article.update(title="[injected](bad) <img src=x>", url="https://example.com/a(b)")
        result = d.render([article], {article["id"]: "**not bold** <!-- NEWS-DIGEST:END -->"}, "2027-01-01")
        self.assertIn("a%28b%29", result)
        self.assertNotIn("<img", result)
        self.assertNotIn(d.END, result)
        self.assertIn(r"\*\*not bold\*\*", result)

    def mock_response(self, stories, finish_reason="stop"):
        return json.dumps({"choices": [{"finish_reason": finish_reason, "message": {"role": "assistant", "content": json.dumps({"stories": stories}), "reasoning_details": [{"type": "placeholder"}]}}]}).encode()

    @patch.dict("os.environ", {"OPENROUTER_API_KEY": "test"})
    def test_ai_validates_story_identity_and_completeness(self):
        article = d.parse_feed(RSS, "S")[0]
        good = {"id": article["id"], "summary": "Some news."}
        for stories in ([], [dict(good, id="invented")], [good, good], [dict(good, summary="")]):
            with patch.object(d, "request_bytes", return_value=self.mock_response(stories)):
                with self.assertRaises(ValueError):
                    d.summarize([article], "model")
        with patch.object(d, "request_bytes", return_value=self.mock_response([good])):
            self.assertEqual(d.summarize([article], "model"), {article["id"]: "Some news."})
        with patch.object(d, "request_bytes", return_value=self.mock_response([good], "length")):
            with self.assertRaises(ValueError):
                d.summarize([article], "model")

    @patch.dict("os.environ", {"OPENROUTER_API_KEY": "test"})
    def test_openrouter_request_and_final_content(self):
        article = d.parse_feed(RSS, "S")[0]
        good = {"id": article["id"], "summary": "Some news."}
        with patch.object(d, "request_bytes", return_value=self.mock_response([good])) as request:
            result = d.summarize([article], d.DEFAULT_MODEL)
        url, payload, key = request.call_args.args
        self.assertEqual(url, "https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(payload["model"], "google/gemma-4-26b-a4b-it:free")
        self.assertEqual(key, "test")
        self.assertEqual(payload["response_format"]["type"], "json_object")
        self.assertEqual(json.loads(payload["messages"][1]["content"]), [article])
        self.assertEqual(result, {article["id"]: "Some news."})

    @patch.dict("os.environ", {"OPENROUTER_API_KEY": "test"})
    def test_openrouter_errors_refusals_and_malformed_content(self):
        article = d.parse_feed(RSS, "S")[0]
        responses = [
            {"error": {"message": "Provider error"}},
            {"choices": []},
            {"choices": [{"finish_reason": "stop", "message": {"refusal": "Unavailable", "content": None}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": "invalid JSON"}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"stories": {}}'}}]},
            {"choices": [{"finish_reason": "stop", "message": {"content": '{"stories": [null]}'}}]},
        ]
        for response in responses:
            with self.subTest(response=response), patch.object(d, "request_bytes", return_value=json.dumps(response).encode()):
                with self.assertRaises(ValueError):
                    d.summarize([article], d.DEFAULT_MODEL)

    @patch.dict("os.environ", {}, clear=True)
    def test_missing_openrouter_key_does_not_make_api_call(self):
        with patch.object(d, "request_bytes") as request:
            with self.assertRaisesRegex(ValueError, "OPENROUTER_API_KEY"):
                d.summarize(d.parse_feed(RSS, "S"), d.DEFAULT_MODEL)
            request.assert_not_called()

    def test_openrouter_http_error_explains_failure_without_credentials(self):
        body = json.dumps({"error": {"message": "No endpoints for sk-or-v1-test-secret", "metadata": {"private": "hidden"}}}).encode()
        error = HTTPError("https://openrouter.ai/api/v1/chat/completions", 404, "Not Found", {}, io.BytesIO(body))
        with patch.object(d, "urlopen", side_effect=error):
            with self.assertRaises(RuntimeError) as result:
                d.request_bytes(error.url, {"model": d.DEFAULT_MODEL}, "sk-or-v1-test-secret")
        self.assertIn("No endpoints", str(result.exception))
        self.assertNotIn("test-secret", str(result.exception))
        self.assertNotIn("hidden", str(result.exception))

    def test_rate_limits_wait_before_retrying(self):
        errors = [HTTPError("https://example.com", 429, "Rate limited", {"Retry-After": "35"}, None) for _ in range(3)]
        with patch.object(d, "urlopen", side_effect=errors), patch.object(d.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "429"):
                d.request_bytes("https://example.com")
        self.assertEqual([call.args[0] for call in sleep.call_args_list], [35, 35])

    def run_main(self, feed_result=None, failure=None, fetch_only=False):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = root / "config.json"
            config.write_text(json.dumps({"feeds": [{"url": "https://example.com/rss", "name": "S"}], "max_articles": 8, "max_age_hours": 36, "model": "model"}))
            readme = root / "README.md"
            original = "Before\n" + d.START + "\nold\n" + d.END + "\nAfter"
            readme.write_text(original)
            args = ["digest", "--config", str(config), "--readme", str(readme)]
            if fetch_only:
                args.append("--fetch-only")
            with patch("sys.argv", args), patch.object(d, "request_bytes", return_value=RSS), patch.object(d, "select_articles", return_value=feed_result or []), patch.object(d, "summarize", side_effect=failure, return_value={a["id"]: "Summary." for a in (feed_result or [])}) as ai:
                if failure:
                    with self.assertRaises(RuntimeError):
                        d.main()
                else:
                    self.assertEqual(d.main(), 0)
                result = readme.read_text()
                if failure or not feed_result or fetch_only:
                    self.assertEqual(result, original)
                else:
                    self.assertTrue(result.startswith("Before\n"))
                    self.assertIn("Summary.", result)
                    self.assertTrue(result.endswith("\nAfter"))
                if fetch_only or not feed_result:
                    ai.assert_not_called()

    def test_empty_feed_preserves_readme(self):
        self.run_main()

    def test_ai_failure_preserves_readme(self):
        self.run_main(d.parse_feed(RSS, "S"), RuntimeError("API unavailable"))

    def test_successful_readme_update(self):
        self.run_main(d.parse_feed(RSS, "S"))

    def test_fetch_only_does_not_call_ai_or_write(self):
        self.run_main(d.parse_feed(RSS, "S"), fetch_only=True)


if __name__ == "__main__":
    unittest.main()
