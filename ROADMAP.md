# Research roadmap

The alpha provides a reproducible 24-scene baseline. These are future research goals, with no release dates attached.

| Priority | Goal | Evidence required |
| --- | --- | --- |
| 1 | Extensible scene libraries | Load a separately versioned, local pack with mount coordinates, scene families, asset hashes, license notices and provenance. Reject missing permissions or inconsistent metadata. Verify that the bundled baseline still replays unchanged. |
| 2 | Diversity reporting | Count distinct scenes and parents separately from views. Report vehicle, layout, viewpoint, light, difficulty and character position by partition. Flag empty cells and overused backgrounds. |
| 3 | Scalable duplicate detection | Compare indexed candidate retrieval with exhaustive thumbnail checks on a fixed corpus. Measure recall, false positives, runtime and peak memory. Preserve transitive grouping and verify zero cross-split links before changing the default. |
| 4 | Independent OCR evaluation | Obtain documented permission for a real holdout. Separate related capture groups and lock normalization rules before scoring. Report exact transcript match, character error rate, denominators and uncertainty by stratum, including ambiguous labels. Keep imagery and identifiers local. |

Generation must remain usable offline without external datasets. No recognition-performance claim follows from passing synthetic checks.
