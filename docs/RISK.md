# Temporary risk decision · CVE-2026-137940

**Proposed only. No approval recorded.** Owner thtcsec must explicitly accept or reject for each named release commit. This file alone grants no exception. The dependency audit stays mandatory and its failure stays visible.

## Scope and expiration

Only VN-LPR v0.2.1-alpha and v0.3.0-alpha using the official hash-locked Pillow 13.0.0 wheels, unprivileged offline research in private directories, bundled fictional assets and trusted generated inputs. No hosted services, arbitrary plugins, external expressions or untrusted input processing under this proposal. No other advisory is covered.

Expire at the earliest of an official patched release, a reachability or severity change, a change in the reviewed artifact, seven days from approval, or 2027-01-03 00:00 UTC. No automatic renewal. Stop distribution on expiry, refresh locks and SBOM, rebuild and repeat all matrix and replay checks before resuming. Withdraw affected artifacts if the scope no longer holds.

## Evidence and residual exposure

The [Pillow advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) covers versions through 13.0.0. The [official distribution index](https://pypi.org/project/pillow/) did not list the intended fix 13.1.0 when checked on 2026-12-27.

A specific mode-I integer arithmetic operation in ImageMath can terminate the process. No first-party Python entry point or tool imports ImageMath or its native helper, accepts arithmetic expressions, or dynamically loads a user plugin. The installed 13.0.0 PIL Python package had no other module referencing the affected API. On Windows, path and handle timestamps are checked separately using the same API before and after reading. File identity, size and modification time are also checked on open. The crop reader restricts image formats and dimensions in vn_lpr/safety.py. The camera code draws glyphs and uses NumPy or OpenCV arithmetic, with a JPEG round trip in vn_lpr/camera.py. Mask exports in vn_lpr/study.py use Pillow for PNG encoding. No reachable operation was identified on these paths.

This is a source assessment. A shared environment, future change or unrelated caller could still invoke the vulnerable operation and lose its process or unsaved work. Use a dedicated environment, keep input paths private and monitor upstream daily. Python audit hooks are not a sandbox.

## Required decision record

Record owner, UTC time, exact candidate SHA, wheel digest, matching advisory as the only outstanding audit finding, residual denial-of-service risk, expiry and rollback contact in the release review. A risk decision does not grant publication permission, alter required GitHub checks, or satisfy unrelated gates.
