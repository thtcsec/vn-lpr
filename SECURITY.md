# Security policy

This local research toolkit has no public upload endpoint. Use a current, patched CPython 3.11 or 3.12 on Windows x64 or Ubuntu x64 and run without admin privileges in a private local directory. Only the latest alpha receives fixes.

Report suspected issues privately through GitHub private vulnerability reporting if enabled. Otherwise request a private channel from the maintainer without posting sensitive details. Include versions, command, expected behavior and a minimal synthetic fixture. Never submit real crops, camera details, credentials or customer paths.

See the [security model](docs/SECURITY_MODEL.md) for input boundaries, audit commands and the open Pillow advisory. Treat a failed dependency audit as a release blocker.

The [time-limited risk proposal](docs/RISK.md) requires an explicit decision for each candidate. An open proposal never authorizes publication.
