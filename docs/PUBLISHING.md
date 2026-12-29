# Publishing your own copy

Extract the ZIP and open only the project directory in a terminal. The archive contains no Git history, configured remote or linked account.

## Before publishing

1. Read the README and run the offline tests. They generate synthetic books.
2. Check that [LICENSE](../LICENSE) contains the copyright notice for Paul Smits and the full English text of the [Anti-Capitalist Software License 1.4](https://anticapitalist.software/). Preserve the notices in releases and modified copies. Describe the software as *source-available* because ACSL restricts eligibility.
3. Review the [third-party notices](../THIRD_PARTY.md) and [API access requirements](API-ACCESS.md). Keep credentials out of both configuration examples.
4. The optional GitHub Actions workflow runs tests on pushes and pull requests. Omit the workflow directory and its entry in the staging command if you prefer to run tests locally.

## Review locally

```sh
git init -b main
git var GIT_AUTHOR_IDENT
git var GIT_COMMITTER_IDENT
git add LICENSE README.md SECURITY.md THIRD_PARTY.md .gitignore .github bin docs src systemd tests tools install.sh requirements.txt client.example.json config.example.json
git diff --cached --stat
git diff --cached --check
git diff --cached
```

Check the author and committer fields for private email addresses or device names. Set a repository-specific email with `git config --local user.email "YOUR_NOREPLY_ADDRESS"` using the address shown in your GitHub email settings. Read the staged changes. Check for books, personal files, logs, keys, private state and populated client settings. Git continues to track previously committed files even after you add them to the ignore list.

## Upload when ready

Create an empty repository named `shelf2pocket` under your account and choose its visibility. Skip the optional README, license and ignore templates. Replace OWNER below. Verify the destination before running the final command.

```sh
git commit -m "Shelf2Pocket for Linux"
git remote add origin https://github.com/OWNER/shelf2pocket.git
git remote -v
git push -u origin main
```

For an existing repository, work on a separate branch in a clone of that repository. Avoid force-pushing.
