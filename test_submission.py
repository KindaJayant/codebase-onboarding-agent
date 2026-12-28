import unittest
from submission import approved_url


class SubmissionTests(unittest.TestCase):
    def test_consent(self):
        url = "https://github.com/fastapi/fastapi"
        for value in [None, False, "true", 1]:
            self.assertIsNone(approved_url(dict(repo_url=url, allow_remote=value)))
        self.assertEqual(approved_url(dict(repo_url=url + "/", allow_remote=True)), url)

    def test_scope(self):
        for url in ["file:///tmp", "https://example.com/a/b", "https://github.com/a/..", None]:
            self.assertIsNone(approved_url(dict(repo_url=url, allow_remote=True)))
