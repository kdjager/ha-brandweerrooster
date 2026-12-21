# Security Policy

## Supported Versions

Only the latest stable release receives security fixes:

| Version | Supported |
| ------- | --------- |
| 1.x     | Yes       |
| < 1.0   | No        |

## Reporting a Vulnerability

If you discover a security vulnerability in this Home Assistant integration (for example, related to credential or OAuth token handling, diagnostics redaction, or the bundled Lovelace cards), please **do not** open a public GitHub issue.

Instead, report it privately via **GitHub Private Vulnerability Reporting**:

1. Open [Report a vulnerability](https://github.com/kdjager/ha-brandweerrooster/security/advisories/new).
2. Provide as much relevant detail as possible:
   - Integration version and Home Assistant version
   - Affected file, card, service, or flow
   - Steps to reproduce and potential impact
   - A suggested fix, if you have one
3. **Never include real credentials, OAuth tokens, or personal incident data** in your report.

You can expect an initial response as soon as reasonably possible. Once a fix is verified and released, details may be disclosed through a GitHub Security Advisory.

## Scope

This is an **unofficial community integration** and is not affiliated with, endorsed by, or maintained by Brandweerrooster or FireServiceRota. It only interacts with data exposed via their official API.

Security vulnerabilities in the **Brandweerrooster** or **FireServiceRota** platforms, web apps, mobile apps, or APIs themselves are out of scope for this repository and should be reported directly to Brandweerrooster / FireServiceRota through their official channels.
