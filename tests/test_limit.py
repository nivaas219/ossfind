import io
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

# The script imports sibling modules directly. No login configuration is needed.
with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "ossfind"), *sys.path]):
    with patch.dict(sys.modules, {"auth": Mock()}):
        from ossfind import main
        import github_api


class ResultLimitTests(unittest.TestCase):
    def run_cli(self, *args):
        with patch.object(sys, "argv", ["ossfind", *args]):
            with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                main.main()
                return stdout.getvalue()

    @patch.object(github_api, "_request")
    def test_repository_commands(self, request):
        repo = dict(full_name="org/repo", stargazers_count=4, language="Python",
                    description="Test", html_url="url")
        request.return_value.status_code = 200
        request.return_value.json.return_value = {"items": [repo] * 12}
        for args in (("search", "cli", "--language", "python"), ("trending",)):
            with self.subTest(args=args):
                output = self.run_cli(*args, "--limit", "3")
                self.assertEqual(request.call_args[1]["params"]["per_page"], 3)
                self.assertEqual(output.count("org/repo"), 3)
                self.run_cli(*args)
                self.assertEqual(request.call_args[1]["params"]["per_page"], 10)

    @patch.object(main, "get_repository_language", return_value="Python")
    @patch.object(github_api, "_request")
    def test_issue_filters_and_lookups(self, request, language):
        issue = dict(title="Fix", labels=[], html_url="url", created_at="today",
                     repository_url="https://api.github.com/repos/org/repo")
        request.return_value.status_code = 200
        request.return_value.json.return_value = {"items": [issue] * 21}
        output = self.run_cli("issues", "--limit", "20", "--language", "python",
                              "--repository", "org/repo")
        params = request.call_args[1]["params"]
        self.assertEqual(params["per_page"], 20)
        self.assertIn("language:python repo:org/repo", params["q"])
        self.assertEqual(output.count("Issue: Fix"), 20)
        self.assertEqual(language.call_count, 20)

    @patch.object(github_api, "_request")
    def test_issue_boundaries_and_default(self, request):
        request.return_value.status_code = 200
        request.return_value.json.return_value = {"items": []}
        for args, expected in (([], 10), (["--limit", "1"], 1), (["--limit", "100"], 100)):
            self.assertIn("No matching issues", self.run_cli("issues", *args))
            self.assertEqual(request.call_args[1]["params"]["per_page"], expected)

    @patch.object(github_api, "_request")
    def test_invalid_limits_do_not_search(self, request):
        for values in ([], ["0"], ["-1"], ["101"], ["abc"], ["1.5"],
                       ["--language", "js"], ["1", "--limit", "2"]):
            with self.subTest(values=values):
                self.assertIn("--limit", self.run_cli("issues", "--limit", *values))
        request.assert_not_called()
