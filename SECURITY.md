# Security policy

## Supported versions

| Version | Supported |
| --- | --- |
| 1.0.x | Yes |
| < 1.0 | No |

## Reporting a vulnerability

Please **do not open a public issue** for a security problem.

Use GitHub's private vulnerability reporting for this repository:

1. Open the repository's **Security** tab.
2. Choose **Advisories**.
3. Select **Report a vulnerability**.

If private reporting is unavailable, contact the maintainers through the repository's GitHub profile and ask for a private channel. Do not include exploit details in a public message.

Include:

- affected version (`mneme --version`);
- operating system and Python version;
- client and transport (CLI or MCP);
- a minimal reproduction or proof of concept;
- the impact you believe is possible;
- whether the issue requires a malicious repository, a malicious MCP client, or a local attacker.

Do not include real credentials, customer data, or private repository contents in the report. Use a synthetic reproduction.

## Scope

MnemeGraph is a local tool with no network service. In scope:

- unsafe file writes or path handling in the client installer;
- overwriting unrelated client configuration;
- command injection or argument injection in generated client entries;
- MCP server crashes or memory exhaustion caused by untrusted tool input;
- parser crashes or pathological resource use caused by a malicious repository;
- SQL injection or unintended data exposure through search and memory APIs;
- archive/export behavior that exposes data unexpectedly;
- dependency or build integrity issues (there are no runtime dependencies).

Out of scope:

- attacks that already require control of the local machine or the user's account;
- a client config that was already malicious before MnemeGraph edited it;
- the fact that `.mneme/mneme.db` is unencrypted (documented; use OS-level protection);
- secrets placed in memory by the user (`mneme_remember` stores text verbatim);
- denial of service caused by intentionally indexing an enormous repository on constrained hardware;
- vulnerabilities in third-party clients or MCP implementations;
- social engineering.

## Security model

- No network calls, API keys, telemetry, or remote update mechanism.
- The MCP transport is a local stdio child process. The client that launches it is trusted.
- The database stores code fragments and memory bodies. It is sensitive project data.
- `.mneme/` is gitignored but not encrypted.
- Installer backups are full copies of existing client configs and may contain credentials that were already present.
- The installer writes only the `mneme-graph` entry (or marked Codex block) and creates a backup before editing.
- `forget` archives; it does not erase bytes. Use database deletion for physical erasure.
- There is no authentication layer beyond the local process boundary. Do not wrap the stdio server in a service that accepts untrusted remote input.

## Disclosure

We will acknowledge a report as soon as practical, investigate, and coordinate a fix and disclosure. Please allow time for a release before publishing details. A 90-day coordinated disclosure window is a reasonable default; we can adjust for complexity or active exploitation.

## Safe harbor

We will not pursue legal action for good-faith security research that:

- stays within the scope above;
- avoids privacy violations, data destruction, and service disruption;
- uses a local test repository and synthetic data;
- gives us reasonable time to fix the issue before disclosure.

## No bug bounty

This is a volunteer open-source project. There is no paid bug bounty. Credit is given in the advisory and release notes when requested.
