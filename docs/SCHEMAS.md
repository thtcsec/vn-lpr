# Dataset contracts

## Synthetic output

A fresh run is staged alongside the requested directory. It becomes visible at the destination only after replay and validation. Existing destinations are refused. Each relative path below uses the same sample stem.

| File | Contract |
|---|---|
| manifest.json | Schema `vn-lpr-v1`, synthetic flag, recipe and seed, font SHA-256, ordered classes, near-pair links and records. Each record has a stable ID, parent, family, group, partition, layout, profile, settings, image seed, projected corners and file hashes. |
| images/*.png | 392 × 298 RGB. The upper 272 rows are the scene. A 26-pixel synthetic footer is always present. |
| masks/*.png | 8-bit ordinal image. Background is 0. Values 1–9 identify the characters in reading order. These are instance ordinals, not class IDs. |
| ocr/*.json | `fiction-ocr-v2` stores the sample ID, punctuated display text with line breaks and a nine-character normalized transcript. |
| detection/*.json | `visible-ink-v2` contains ID, [width,height] and ordered boxes. Coordinates [left,top,right,bottom] are half-open pixel edges. Row and class IDs are zero-based. Ordinals are one-based. |
| yolo/*.txt | One row per glyph, class ID then center x, center y, width and height normalized by the full marked image dimensions. |

Class indices follow `0123456789KQXZY`. Punctuation and the footer are excluded. Projected mask extents are measured after clipping and occlusion. Visibility counts surviving pixels against a padded projection. Lighting, optical streaks, filtering and JPEG degradation can obscure ink without changing its geometric box. The metric is not readability.

Each parent owns six profiles. Equal transcripts and aligned near-duplicate pairs connect parents transitively. Exact image duplicates fail. The near test compares 32 × 22 grayscale thumbnails of the scene and links pairs with mean absolute difference at most 5 on a 0–255 scale. This heuristic can miss shifted or recolored copies. Sorted components are assigned whole by parent-count deficits against train, validation and test weights of 6, 1 and 1. Three independent groups are required. Small datasets reserve a group for each partition. Adding families may change earlier split assignments. Freeze the manifest before comparison.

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

Exact match is the fraction of identical test strings. CER is the sum of unit-cost insertions, deletions and substitutions divided by total reference length. Insertions can push CER above 1. Only aggregate test counts, edits, exact match and CER are returned. Record the dataset release, preprocessing, independent grouping and prediction source with any result.
