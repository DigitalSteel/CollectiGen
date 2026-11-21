# Security policy

## Supported versions

During the public alpha period, security corrections target only the latest public prerelease. After a stable release exists, only the latest stable CollectiGen release is supported for security corrections unless a release note explicitly says otherwise. Older releases must update to the latest applicable version; the documented rollback path protects application and user-data compatibility when an update fails, but a rolled-back obsolete version does not become supported again.

Security fixes are provided on a best-effort basis. The project makes no guaranteed acknowledgment, remediation, disclosure, or release timeline and offers no service-level agreement.

## Reporting a vulnerability

Do not include private image data, metadata, local paths, credentials, signing material, or an unredacted support bundle in a public issue. Use the GitHub repository's private vulnerability-reporting channel. If that private channel is unavailable, open a minimal public issue asking the maintainer to restore a secure reporting route without describing the vulnerability.

Include the affected version, operating system, a concise impact description, and the smallest safe reproduction. The project will assess valid private reports, determine whether the latest supported release is affected, and coordinate a fix and disclosure when appropriate. No response-time promise is made.

Release-signing private keys, raw user evidence, and unredacted support bundles must never be attached to an issue or committed to the repository.
