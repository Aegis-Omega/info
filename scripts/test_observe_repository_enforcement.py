import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from observe_repository_enforcement import observe


class ObserveTests(unittest.TestCase):
    repo = 'Aegis-Omega/AEGIS-OMEGA'
    sha = 'a' * 40

    def call(self, response, token='fixture-only'):
        with patch('urllib.request.urlopen', return_value=io.BytesIO(json.dumps(response).encode())) as get:
            result = observe(self.repo, 'main', token)
            request = get.call_args.args[0]
            self.assertEqual(request.get_header('Authorization'), 'Bearer ' + token)
            self.assertEqual(get.call_args.kwargs['timeout'], 20)
            return result

    def test_protected_remains_observation_only(self):
        result = self.call({'protected': True, 'commit': {'sha': self.sha}})
        self.assertEqual(result['source_head_sha'], self.sha)
        self.assertEqual(result['production_admission'], 'UNKNOWN_PENDING_DETAILED_POLICY')
        self.assertEqual(result['authority'], 'EXTERNAL_OBSERVATION_ONLY')

    def test_unprotected_denied(self):
        self.assertEqual(self.call({'protected': False, 'commit': {'sha': self.sha}})['production_admission'], 'FORBIDDEN')

    def test_missing_or_invalid_protection(self):
        for value in ({}, {'protected': 'false'}, {'protected': 1}, []):
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, 'INVALID_BRANCH_PROTECTION_RESPONSE'):
                self.call(value)

    def test_invalid_sha(self):
        for value in (None, 'x' * 40, 'a' * 39, 123):
            with self.subTest(value=value), self.assertRaisesRegex(RuntimeError, 'INVALID_SOURCE_HEAD_SHA'):
                self.call({'protected': True, 'commit': {'sha': value}})

    def test_missing_token(self):
        with patch('urllib.request.urlopen') as get, self.assertRaisesRegex(RuntimeError, 'MISSING_GITHUB_TOKEN'):
            observe(self.repo, 'main', '')
        get.assert_not_called()

    def test_rate_limit_propagates(self):
        with patch('urllib.request.urlopen', side_effect=HTTPError('https://api.github.com', 403, 'rate limit', {}, None)), self.assertRaises(HTTPError):
            observe(self.repo, 'main', 'fixture-only')

    def test_invalid_target_never_sends_token(self):
        for repo, branch in [('evil.test/path?x=', 'main'), (self.repo, 'main?x=1')]:
            with patch('urllib.request.urlopen') as get, self.assertRaises(RuntimeError):
                observe(repo, branch, 'fixture-only')
            get.assert_not_called()


if __name__ == '__main__':
    unittest.main()
