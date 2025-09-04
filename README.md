## gha-artifact-serve

Download a GitHub Actions artifact concurrently, extract it, and optionally serve the extracted directory over HTTP.

### Requirements
- **Python**: 3.9+
- **Token**: `GITHUB_TOKEN` environment variable set to a token with access to the repository.  
  - For private repositories this typically needs at least Actions read access (e.g., `actions:read`).  
  - See GitHub docs: [Creating a personal access token](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/creating-a-personal-access-token) and [About the GITHUB_TOKEN](https://docs.github.com/en/actions/security-guides/automatic-token-authentication).

### Install
- **From PyPI (recommended with pipx)**:
  - `pipx install gha-artifact-serve`
  - or `pip install --upgrade gha-artifact-serve`
- **From source** (this repo):
  - `pip install .`
  - or for development: `pip install -e .`

### Quick start
1) Export your token ([docs](https://docs.github.com/en/actions/security-guides/automatic-token-authentication)):

```bash
export GITHUB_TOKEN=ghp_your_token_here
```

2) Run with an artifact URL copied from a workflow run:

```bash
gha-artifact-serve https://github.com/OWNER/REPO/actions/runs/RUN_ID/artifacts/ARTIFACT_ID
```

By default, the tool downloads the artifact to a temporary directory, extracts it, and serves it over HTTP on port `9092`. Press Ctrl+C to stop the server.

### URL format
The CLI accepts URLs like:

```
https://github.com/{owner}/{repo}/actions/runs/{run_id}/artifacts/{artifact_id}
```

Note: A leading `@` in front of the URL (e.g., when copy‑pasted) is ignored.

### CLI usage

```bash
gha-artifact-serve ARTIFACT_URL [options]

Options:
  -c, --connections INT   Number of concurrent connections (default: 4)
  -o, --out PATH          Zip filename when saving (default: artifact.zip)
  -d, --dir PATH          Directory name to extract to (default: playwright-report)
  -p, --port INT          Port to serve on (default: 9092)
      --no-serve          Download and extract locally, then exit (no server)
      --keep-zip          Keep the downloaded .zip instead of deleting it
```

### Common workflows
- **Serve a Playwright report (default dir name matches Playwright)**:
  - `gha-artifact-serve https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`
- **Download without serving** (extract to `./playwright-report` and exit):
  - `gha-artifact-serve --no-serve https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`
- **Save the zip to the current directory**:
  - `gha-artifact-serve --keep-zip -o report.zip https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`
- **Serve on a different port**:
  - `gha-artifact-serve -p 3000 https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`
- **Increase parallelism for large artifacts**:
  - `gha-artifact-serve -c 8 https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`
- **Customize the extraction directory**:
  - `gha-artifact-serve -d my-report https://github.com/OWNER/REPO/actions/runs/RUN/artifacts/ID`

### How it works (high level)
- Uses the GitHub REST API to fetch the artifact `.zip` using HTTP range requests for concurrent downloading; falls back to a single download if ranged requests are not supported.
- Extracts the archive to a directory.
- When not using `--no-serve`, starts a simple HTTP server to serve the extracted files.

### Networking note
- The HTTP server binds to all interfaces (`0.0.0.0`). If you only want local access, ensure your firewall blocks external access or run in a restricted environment. The log printed includes `127.0.0.1` for convenience, but the server listens on all interfaces by default.

### Troubleshooting
- **Error: GITHUB_TOKEN not set**: Export `GITHUB_TOKEN` (or set in your shell/CI). Ensure it has access to the target repository/artifact.
- **404 or permission errors**: Your token likely lacks `actions:read` (private repos) or the artifact/run belongs to a different org/user where your token has no access.
- **Slow or failing concurrent download**: Reduce `--connections`, or rely on the automatic fallback to single-connection download.
- **Directory already exists** with `--no-serve`: The tool removes an existing directory of the same name before extraction. Change `--dir` if you need to keep it.

### Programmatic usage
This project currently exposes a CLI (`gha-artifact-serve`). Import APIs are not considered stable.

### License
See the repository for license information.


