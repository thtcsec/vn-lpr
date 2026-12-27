# Local VNLP adapter

## Access and scope

The [official VNLP repository](https://github.com/fict-labs/VNLP/tree/2d8d04d213f8cdb874efc66b5bcba802ad94d6dc) describes approximately 37,300 images, one- and two-row subsets, plate locations and character labels. The authors specify **noncommercial research only** and [access by request](https://github.com/fict-labs/VNLP#dataset-access). Obtain permission for your intended handling before opening the data. The public description reviewed for this release does not define an archive serialization or capture-group convention.

This adapter consumes **VN-LPR's own CSV interchange**. There is no inferred native parser. If you receive a release, inspect its documentation, use only authorized pre-cropped images and map verified transcript fields to the columns below. Preserve the supplied partitions. No cropping from scene photographs, filename decoding or guesses about capture identity are performed. Raw data, temporary exports and scores belong outside the checkout.

## Input

Use UTF-8 CSV with one crop per row. The example below is an invented schema illustration. The words and filenames are unrelated to any provider records.

```csv
id,image,text,partition,group,layout,condition,difficulty
a,crops/a.png,ALPHA,test,session-a,single,day,easy
b,crops/b.png,BETA,test,,double,night,hard
```

| Column | Rule |
|---|---|
| id | Required unique opaque nonempty string |
| image | Required relative PNG/JPEG path below the CSV directory. Maximum four million pixels |
| text | Required exact transcript, 1–128 printable Unicode code points without outer whitespace |
| partition | Required train, validation or test. Include at least one test row |
| group | Optional source-defined identity shared by related captures. Blank, unknown, N/A and null mean missing |
| layout | Optional single or double |
| condition | Optional public-safe condition name of at most 40 characters. Do not use device IDs or private metadata |
| difficulty | Optional easy, moderate, hard or extreme |

Only supply metadata grounded in the edition, annotation protocol or an independently documented review. Leave unavailable values blank. The adapter checks syntax and consistency. It cannot establish that a transcript matches the visible text or that the declared license is valid.

## Convert and score

In the authorized data directory, replace the placeholder values with the actual source edition and permission reference. Use the same folder for both CSV and new manifest so image paths remain valid.

```sh
vn-lpr vnlp mapped.local.csv refs.local.json --authorized --source VNLP --version "EDITION" --license "PERMISSION REFERENCE"
vn-lpr score refs.local.json predictions.local.json
```

The converter records those values and the CSV SHA-256 in [licensed-crops-v1](SCHEMAS.md#external-ocr-evaluation). It writes no image copies. It reports row count, issues, source dimensions as min/max, per-character counts, layout and split distributions and unknown group count. Treat all summaries as local data.

Repeated IDs or decoded RGB images, group leakage, broken paths and invalid annotations block conversion with a nonzero exit. Fix reported rows at the source and rerun. A missing group stays null. A successful conversion with unknown groups **cannot establish split independence**. The score includes an incomplete-group warning. Omitting training rows prevents checks against those rows.

For codec changes or related frames with different pixels, exact duplicate checking is insufficient. Preserve the provider's grouping metadata and audit near duplicates separately. The synthetic thumbnail heuristic is not applied to real crops.

## Test status

[Adapter tests](../tests/test_vnlp.py) construct tiny solid-color fixtures and artificial transcripts to verify the file contract, failure paths and arithmetic. No authorized VNLP edition was available for this release. Native compatibility, real annotation quality and real OCR accuracy remain untested.
