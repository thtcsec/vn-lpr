# Dataset contracts

## Synthetic output

A fresh run is staged alongside the requested directory. It becomes visible at the destination only after replay and validation. Existing destinations are refused. Each relative path below uses the same sample stem.

| File | Contract |
|---|---|
| manifest.json | Schema `vn-lpr-v1`, synthetic flag, recipe and seed, font SHA-256, ordered classes, near-pair links and records. Each record has a stable ID, parent, family, group, partition, layout, profile, settings, image seed, projected corners and file hashes. |
| images/*.png | 392 × 298 RGB. The upper 272 rows are the scene. A 26-pixel synthetic footer is always present. |
| masks/*.png | 8-bit ordinal image. Background is 0. Values 1 through transcript length identify the characters in reading order. These are instance ordinals, not class IDs. |
| ocr/*.json | `fiction-ocr-v2` stores the sample ID, punctuated display text with line breaks and a normalized transcript of eight characters for gallery cars and nine for gallery motorcycles and all classic examples. The separate domain challenge permits 6–9 characters. |
| detection/*.json | `visible-ink-v2` contains ID, [width,height] and ordered boxes. Coordinates [left,top,right,bottom] are half-open pixel edges. Row and class IDs are zero-based. Ordinals are one-based. |
| yolo/*.txt | One row per glyph, class ID then center x, center y, width and height normalized by the full marked image dimensions. |

Use the ordered classes in the manifest. The classic alphabet is `0123456789KQXZY`. Gallery v3 appends `ABCDEFGHLMNPSTUV` to preserve all previous IDs. Q remains reserved for classic samples. Punctuation and the footer are excluded. Projected mask extents are measured after clipping and occlusion. Visibility counts surviving pixels against a padded projection. Lighting, optical streaks, filtering and JPEG degradation can obscure ink without changing its geometric box. The metric is not readability.

Classic parents own six profiles. Each gallery parent owns one day/night pair. For gallery scoring, condition means lighting. The settings field condition gives the impairment. Validation reports positions by layout and one-based transcript index, with counts including repeated views. Cells count images by layout, lighting and tier for gallery-v3. In domain-v1 they use vehicle, lighting and tier. Read settings.vehicle separately from layout. In double-row images the first row ends at settings.series_end (3 for domain cars, 4 for motorcycles). Equal transcripts and aligned near-duplicate pairs connect parents transitively. Exact image duplicates fail. The near test compares 32 × 22 grayscale thumbnails of the scene and links pairs with mean absolute difference at most 5 on a 0–255 scale. This heuristic can miss shifted or recolored copies. Sorted components are assigned whole by parent-count deficits against train, validation and test weights of 6, 1 and 1. Three independent groups are required. Small datasets reserve a group for each partition. Adding families may change earlier split assignments. Freeze the manifest before comparison.

The packaged recipe and font are fixed. Replay reads the run's seed and family count and recreates the expected bytes. Keep the runtime and rendering libraries fixed. A changed byte or unlisted file fails the check. The manifest hash identifies a run and is not a digital signature.

## External OCR evaluation

Supply two JSON files on trusted local storage **outside the repository**. No dataset is fetched. Use a dataset you are authorized to process, with an independently held-out partition. The following schema illustration uses arbitrary words and an imaginary relative crop path.

```json
{
  "schema": "licensed-crops-v1",
  "authorized": true,
  "license": "Replace with the actual permitted use and license reference",
  "source": "Replace with the dataset provenance",
  "version": "Replace with the exact edition",
  "items": [
    {"id": "example-a", "group": "capture-a", "partition": "test",
     "image": "crops/a.png", "text": "ALPHA"}
  ]
}
```

Predictions are a JSON array such as `[{"id":"example-a","text":"ALPA"}]`. Use every test ID once and no others. Empty predictions count as deletions. References must be nonempty. The length limit is 128 Unicode code points. No whitespace trimming, case folding, punctuation removal or Unicode normalization is performed. Normalize both files identically under a policy fixed before prediction.

Include train and validation items to check overlap against those partitions. They need no text. Use the same group for related captures. Images must be local PNG or JPEG crops of at most four million pixels under the manifest directory. The checker rejects repeated IDs, decoded RGB duplicates and groups crossing partitions. It cannot detect omitted data, false authorization, mislabeled groups or all near duplicates. Predictions are supplied by an external system. The CLI runs no inference.

Exact match is the fraction of identical test strings. CER is the sum of unit-cost insertions, deletions and substitutions divided by total reference length. Insertions can push CER above 1. Each summary includes test counts, edits, exact match and CER. Optional layout, condition and difficulty fields produce separate breakdowns when present. Missing values enter an unknown bucket and wholly unknown dimensions are omitted. Missing groups make the leakage check incomplete. See the [adapter contract](VNLP.md) for supported fields. Record the dataset release, preprocessing, independent grouping and prediction source with any result.

## Matched control and calibrated runs

The domain contracts also apply to control-v1 and calibrated-v1. The settings.format field distinguishes vehicle, row layout, letter or letter-digit series and suffix length. The calibrated settings add rounded appearance targets. Parent and sample IDs are shared across arms. Use the recipe and manifest digest to distinguish runs. Never pool the two views of a parent across splits.

## native-v1 recipe

A single vn-lpr-v1 manifest owns the run. For every ID there are images/ID.png, masks/ID.png, detection/ID.json, ocr/ID.json, yolo/ID.txt and metadata/ID.json. Metadata mirrors the manifest record including partition and group, without a recursive self hash. Replay checks all bytes. The lineage object names the scene, viewpoint and composition, container sheet and SHA-256, zero-based row-major tile, and asset_sha256 of the unmodified 512 by 384 RGB tile bytes. The sheet is packaging, the tile is the independent source asset. The parent identifies a fictional content and pose pair. Near pairs are review candidates based on 32 by 22 grayscale MAE at most five excluding the footer. Exact PNG duplicates abort the run. The same group connects matching parents, transcripts, scenes, tile hashes and candidate pairs transitively.

## Runtime provenance

New manifests include runtime.generator, recipe_revision (safety-v1), Python version, operating system, machine, dependency versions and packaged font and scene hashes. The recipe still identifies the rendering family. A platform or Python patch change can fail replay even where image pixels match. Older manifests without runtime can replay only if regenerated legacy content still matches byte for byte. Use an explicitly selected full check to inspect annotations without a reproducibility claim.

## Native-v2

The recipe names native-v2 with sampling, scene_pack (bundled catalog SHA-256) and local_pack (null or the exact provided JSON file SHA-256). Never resolve a local filename from a dataset manifest. Supply --pack explicitly to replay. Local provenance uses a source slug, license, approved file digest and decoded RGB digest. No external paths are persisted. The preexisting safety-v1 environment field is preserved. Only native-v2 uses indexed grouping and marginal stratification. JSON validation summaries add quality.partitions, requested_weights, actual_minus_target and partition_delta. See [engineering](ENGINEERING.md).
