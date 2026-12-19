"""Read-only external repository enforcement observation (no admission authority)."""
import datetime
import json
import os
import re
import urllib.request
from pathlib import Path


def observe(repo, branch, token):
    if not token:
        raise RuntimeError('MISSING_GITHUB_TOKEN')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo):
        raise RuntimeError('INVALID_SOURCE_REPOSITORY')
    if branch != 'main':
        raise RuntimeError('INVALID_SOURCE_BRANCH')
    url = f'https://api.github.com/repos/{repo}/branches/{branch}'
    req = urllib.request.Request(url, headers={
        'Accept': 'application/vnd.github+json',
        'Authorization': f'Bearer {token}',
        'X-GitHub-Api-Version': '2022-11-28',
        'User-Agent': 'aegis-independent-enforcement-witness/1',
    })
    with urllib.request.urlopen(req, timeout=20) as response:
        data = json.load(response)
    if not isinstance(data, dict) or type(data.get('protected')) is not bool:
        raise RuntimeError('INVALID_BRANCH_PROTECTION_RESPONSE')
    protected = data['protected']
    protection = data.get('protection') if isinstance(data.get('protection'), dict) else {}
    required = protection.get('required_status_checks')
    required = required if isinstance(required, dict) else {}
    commit = data.get('commit') if isinstance(data.get('commit'), dict) else {}
    sha = commit.get('sha')
    if not isinstance(sha, str) or not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise RuntimeError('INVALID_SOURCE_HEAD_SHA')
    return {
        'schema_version': 1,
        'witness_kind': 'AEGIS_REPOSITORY_ENFORCEMENT_EXTERNAL_OBSERVATION_V1',
        'source_repository': repo,
        'source_branch': branch,
        'source_head_sha': sha,
        'observed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'protected': protected,
        'required_status_checks_enforcement_level': required.get('enforcement_level'),
        'required_status_check_contexts': required.get('contexts') or [],
        'production_admission': 'UNKNOWN_PENDING_DETAILED_POLICY' if protected else 'FORBIDDEN',
        'authority': 'EXTERNAL_OBSERVATION_ONLY',
        'observation_endpoint': url,
    }


def main():
    witness = observe(os.environ['SOURCE_REPOSITORY'], os.environ['SOURCE_BRANCH'], os.environ.get('GH_TOKEN'))
    output = Path(os.environ['WITNESS_PATH'])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(witness, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    Path('/tmp/aegis-enforcement-exit').write_text('0' if witness['protected'] else '1')
    print(json.dumps(witness, sort_keys=True))


if __name__ == '__main__':
    main()
