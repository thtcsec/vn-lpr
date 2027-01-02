# CVE-2026-137940 remediation

On 2027-01-02 both candidates moved from Pillow 13.0.0 to the [official 13.1.0 release](https://pypi.org/project/pillow/13.1.0/). The [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) identifies 13.1.0 as the fix for a process crash in ImageMath. The proposed temporary exception was never accepted. No advisory is excluded from the audit.

The development and release locks include verified hashes for the new distribution. Installation remains wheel-only. The matrix covers Windows and Ubuntu on Python 3.11 and 3.12. Previous candidate artifacts and SBOMs refer to the old dependency and must not be reused.

See the [security model](SECURITY_MODEL.md) for the original reachability review, installation checks and build inventory. Preserve the original environment metadata when comparing historical datasets. A dependency change does not authorize publication.
