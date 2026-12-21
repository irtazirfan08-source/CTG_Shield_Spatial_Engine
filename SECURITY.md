# Security Policy

## Supported Versions

Only the latest commit on the `main` branch of **CTG_Shield_Spatial_Engine** receives active security updates and dependency patches.

| Branch / Version | Supported |
| --- | --- |
| `main` (latest) | Yes |
| Older commits / tags | No |

## Reporting a Vulnerability

Please do **not** open a public GitHub issue for security vulnerabilities (especially anything involving authentication, JWT handling, PostGIS query parameterization, WebSocket SOS dispatch, or exposed credentials).

Instead, report vulnerabilities privately through one of these channels:

- **GitHub Security Advisories:** Open a private report at `https://github.com/irtazirfan08-source/CTG_Shield_Spatial_Engine/security/advisories/new`
- **Email:** Send details to `irtazirfan08@gmail.com` with the subject line `[SECURITY] CTG_Shield_Spatial_Engine`

Include as much of the following as possible:

- Description of the vulnerability and potential impact
- Affected endpoint, module (`auth_utils.py`, `main.py`, `spatial_service.py`, `sos_dispatcher.py`, or `pubsub.py`), or configuration file
- Steps to reproduce or a minimal proof of concept
- Suggested fix or mitigation (optional)

## Response Timeline

- **Initial acknowledgment:** Within 72 hours
- **Triage & fix target:** Critical issues are prioritized for patching on `main` as quickly as possible after verification, followed by coordinated disclosure if applicable.
