# Security model

## Inputs and trust

Use a trusted installation and trusted local parent directories on Windows NTFS or Ubuntu with renameat2 support. Only use data you are allowed to process. Treat manifests, labels, predictions, CSV and image bytes as fallible. Never run as administrator or point the toolkit at a shared writable tree. No network, model, archive, plugin or external dataset is required to generate data.

Checksums catch accidental or partial changes. Someone who can rewrite an entire dataset can rewrite checksums too. Strict replay checks against local code and assets. It does not authenticate a publisher. Use an isolated low-privilege process or VM with OS-enforced quotas for potentially hostile content. Python audit hooks are not an operating-system sandbox. Native decoders can have independent vulnerabilities.

## Resource envelope

| Operation | Ceiling |
| --- | --- |
| Native generation and synthetic validation | 256 images, one worker by default, optional two for native-v2, one native thread per configured pool, OpenCL disabled |
| Classic and fixed recipes | 1 to 8 classic families, fixed gallery of 48 or pilot of 16 |
| Optional preview | 64 selected views |
| JSON and CSV inputs | 1 MiB, up to 2048 external records, JSON nesting depth 48, 350000 combined opening containers and commas including string content |
| Synthetic or licensed manifest | 6 MiB |
| Weight file, label, native metadata | 16 KiB, 16 KiB, 32 KiB respectively |
| External image | single PNG or JPEG matching extension, 8 MiB, edge up to 4096, at most 4 million pixels |
| Synthetic image or mask | PNG, 512 KiB each, full validation requires 392 by 298 |
| Prediction | 128 characters each for ID and text |

Use the CLI in a fresh process to configure native libraries before import. Already initialized libraries in a Python host can retain other settings. Native-v2 worker pairs add a 256 MiB admission reserve. They use local Python subprocesses and require a host that allows spawning. Exhaustive historical grouping and worst-case indexed matching remain quadratic within the cap. Counts above the limit are refused, never split implicitly. Reduce the workload or free resources before retrying.

Generation preflight budgets 8 MiB plus 1 MiB per image on disk and 256 MiB plus half the count rounded down in memory. Preview uses 8 plus twice the limit on disk and 256 plus twice the limit in RAM, all in MiB. Each check requires another 128 MiB free. These are admission estimates based on host availability, not reservations, cgroup-aware limits or guarantees. Free space may change. Read-only validation uses bounded inputs and sequential decoding. Standalone diagnostic scripts use bounded crops. Production-scale workloads are outside this alpha.

## Files and failure semantics

External image names are ordinary relative paths with forward slashes. Reject absolute names, traversal, Windows devices, alternate streams, symlinks and reparse points. Inputs must be regular files. Local reads check file identity and size. Do not mutate sources or replace ancestors during use. Concurrent hostile directory replacement, hard links, unusual mounts and network shares are outside the supported threat model.

Writers prepare fresh adjacent temporary paths. Dataset generation requires replay before publication. Windows rename and Linux no-replace rename (hard link for single files) fail on an existing destination, including another writer winning the race. An interruption normally removes the temporary workspace. A crash can leave staging debris or an already published complete destination. Inspect before retrying with a fresh path. Never delete a directory based solely on its name. No power-loss durability guarantee.

## Supply chain

Install only wheels through the complete SHA-256 locks. Trust starts with the interpreter, bootstrap installer, reviewed source and reviewed hashes. No installation of source dependencies. Regenerate both locks from a clean checkout when inputs change, review the package and hash differences, and test each platform. Lock compilation uses uv 0.14.0 as maintainer tooling outside the runtime. The release lock includes build tools. The development lock adds scanning and linting tools.

    uv pip compile pyproject.toml locks/release.in --universal --python-version 3.11 --generate-hashes --only-binary :all: --no-header --no-annotate --output-file locks/release.txt
    uv pip compile pyproject.toml locks/dev.in --universal --python-version 3.11 --generate-hashes --only-binary :all: --no-header --no-annotate --output-file locks/dev.txt
    python -m pip install --require-hashes --only-binary=:all: -r locks/dev.txt
    pip-audit -r locks/dev.txt --require-hashes --disable-pip --strict
    bandit -r vn_lpr tools calibrate.py review.py offline_check.py
    detect-secrets --cores 1 scan --no-verify | python tools/check_secrets.py

Dependency auditing queries public package metadata online. The toolkit does not do this at runtime. CI reports all Bandit findings and blocks medium or higher. B311 in preview uses seeded deterministic sampling without a security role. Secret triage recognizes only matching bundled file hashes and public fixture parent identifiers in specific files. Remaining findings require review. Dependabot updates need manual lock regeneration.

[GHSA-rr9w-vmjp-9cg9](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) remains open for Pillow 13.0.0. This project does not call ImageMath. No audit exemption is configured. Recheck upstream before release. Do not treat Python advisory results as a native dependency audit.

## Build inventory

Use fresh wheelhouse and dist directories and the same platform and interpreter for all steps. The release job is local only.

    python -m pip download --only-binary=:all: --require-hashes -r locks/release.txt -d wheelhouse
    python -m pip install --no-index --find-links wheelhouse --only-binary=:all: --require-hashes -r locks/release.txt
    python -m build --no-isolation
    python tools/artifacts.py dist wheelhouse

The CycloneDX 1.6 inventory covers the project wheel, packaged asset hashes and exact selected PyPI release wheels. Build-only components have excluded runtime scope. Nested metadata and pip vendor declarations record upstream versions, which can refer to partial copies such as pkg_resources. Check actual bundled code before inferring reachability. It does not enumerate native subcomponents embedded inside wheels. SHA256SUMS covers wheel, source archive and SBOM. Checksums alone do not establish authenticity.

## Final review of CVE-2026-137940 on 2026-12-27

The [upstream advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) identifies 13.1.0 as fixed. The official PyPI release index listed 13.0.0 as latest and had no 13.1.0 files. Check actual release files, wheel support, hashes and upstream advisories before updating. Keep the audit failing in the interim.

The affected operation requires Pillow ImageMath mode-I integer division or modulo with the exceptional signed operand pair. Traced CLI routes and helper scripts at source level against the 13.0.0 Windows installation. No project import or call to ImageMath, its native helper, expression evaluators or dynamic plugin loading from input. No other installed PIL Python module referenced ImageMath or _imagingmath. Generation and benchmark use local atlas decoding, Pillow text drawing, raster transforms, PNG encoding and an in-memory JPEG round trip. Validation uses PNG loads, RGB and L modes and NumPy mask arithmetic. Preview uses drawing and resizing. The review script uses L-mode point lookup with a fixed equality predicate. Score, CSV conversion and calibration use restricted PNG/JPEG readers with RGB conversion. An integer PNG alone cannot introduce an ImageMath expression. Neither TIFF nor a user expression is accepted. No reachable trigger found under trusted installation assumptions. This is not a guarantee for other programs importing Pillow, native vulnerabilities or future changes.

Preview and review now hash sidecars on use. Full validation, replay, synthetic scoring and previews recheck inventory before returning or publishing. Input handles check metadata before and after reads. Staging rechecks the parent identity. Quick is a point-in-time best effort and even repeated checks cannot prevent swap-and-restore or mutations after the last check. Require private stable directories. No hostile multiwriter guarantee.

On the reviewed candidate both pip dry runs with altered hashes and a local wheel failed with a hash mismatch. Use the lock generation commands above from the repository root. Verify clean installations with --require-hashes --only-binary=:all: for each lock separately. Do not use unverified build isolation. Keep the historical runtime field safety-v1 exactly as written.
