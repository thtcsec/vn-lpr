# A plausible crop can carry the wrong answer

A character detector needs boxes in the same coordinates as the image it sees. A recognition benchmark needs genuinely independent examples. An image can look convincing while failing both tests.

## What a new seed changes

The fixed primary study registers the same eight vehicle mounts in every run. A seed changes text and image variation while preserving framing and tier. A development split with unique parent IDs can therefore contain a background seen during training if several runs are combined. Measure cross-run similarity, assign connected samples to the same partition and reserve unseen scenes for independent evaluation. The primary and control runs share character masks, boxes and transcripts by design. Their IDs intentionally match. Use the pair to inspect context sensitivity.

## Why representative data is difficult

Vietnamese traffic-camera crops vary in row layout, viewing angle, exposure, sampling and compression. A bright region may erase part of a stroke. A small crop enlarged for display may look large while carrying very little detail. Real data may include private identifiers, and related frames are often more abundant than independent scenes. [Access conditions](VNLP.md) limit what a public example can reproduce.

Earlier computer vision work in Vietnam led to experiments in synthetic generation and automated training. We revisited their public histories to identify which assumptions should be tested directly.

## Findings from the historical code

| Observed in source | Consequence |
|---|---|
| In the [January generator](https://github.com/thtcsec/vn-lpr-gpu-synthesis/blob/62e2e9867a1bcb40f90cacfe7bbe15a1ad73b887/synthesis_engine.py#L316-L334), the output image passes through augmentation while contours are extracted from the original canvas. | A perspective transform can move a character away from its label. This is a code-path finding, not a measured mislabeling rate. |
| The [March renderer](https://github.com/thtcsec/vn-lpr-gpu-synthesis/blob/7380fc17393c01fdd27ef7ed91616b839d95af02/synthesis_engine.py#L392-L419) transforms boxes with images and returns the original pair on exceptions. | Pairing improves, but exception handling can quietly change the mix of conditions. |
| The [January trainer](https://github.com/thtcsec/vn-lpr-auto-trainer/blob/aceb7f9fd0d033d971cc2457d63498226b5c9254/trainer.py#L109-L130) declares directories in YAML. The [March trainer](https://github.com/thtcsec/vn-lpr-auto-trainer/blob/99d02a32fd84af2caf3b84213b4c96e17598fca1/trainer.py#L116-L150) shuffles image paths and copies files into reusable directories. | Sibling variants or old copies can cross partitions. We have no evidence that any particular published score suffered that contamination. |

## The geometry test

![Image, ordinal mask, visible boxes and transcript](images/annotation-pipeline.png)

The generator renders an instance mask in reading order. It projects the mask into a padded frame, crops it to the scene and applies the geometric obstruction. The padded mask supplies the denominator for each visibility fraction. The visible pixels supply the box.

During gallery development, two independent warps disagreed at a half-pixel boundary. A glyph had 946 visible pixels but only 945 projected pixels in the reference calculation. The validator stopped the run. Cropping from a single projection removed this rounding inconsistency. The corrected gallery retains all 48 samples.

![Challenging conditions across both row layouts](images/hard-cases.png)

Motion can smear a character with 100% geometric visibility. Conversely, a human may infer a partially hidden glyph from context. The visibility fraction is a description of the mask, not a measure of confidence.

## Testing generalization

Deterministic recipes and content hashes support replay. Parent identity, equal transcripts and near-duplicate links keep related generated samples together. For independently authorized data we preserve provenance and check declared capture groups. Missing identities remain unknown. An unreported capture relationship cannot be recovered from a filename convention.

**Hypothesis.** Controlled variation may help identify where OCR breaks down. A small synthetic holdout cannot prove transfer. The next useful evidence would come from a separately authorized, grouped and untouched real-image evaluation set with the normalization policy fixed before predictions are collected. No recognition system was trained or evaluated on real records in this study.

## When the sampler creates a shortcut

An early preview used four leading pairs that all began with zero. Repeating each text six times inflated the apparent amount of variation. Daytime paint and road surfaces also shared the dark baseline of the night renderer. Brightening only the plate left the context underexposed. The revised experiment separates ambient lighting from impairment and measures the background separately. It doubles each transcript for a controlled comparison. [Results and residual biases](QUALITY.md) include the missing leading digits and the risk of classifying lighting by brightness alone.

## From local batches to a global split

The previous 256-view exercise used 16 independent manifests. It had zero repeated parent IDs across partitions but 200 cross-partition similarity candidates. The native schedule chooses compatible mounts without replacement per 24-parent cycle, balances each consecutive 16-view block across vehicle, light and severity, and assigns components only after examining every pair. Holding out a scene means holding out all its day, night and text variants. This can move the split away from the nominal 6:1:1 ratio. Never treat candidate similarity as confirmed identity.

[BlenderProc camera sampling](https://github.com/DLR-RM/BlenderProc/blob/main/examples/basics/camera_sampling/main.py) aims variable camera poses at a subject and can render depth and normals. [Domain randomization](https://arxiv.org/abs/1703.06907) motivates varying multiple factors. For this CPU prototype we use discrete, hand-registered viewpoints, a checked crop around each mount and the existing OpenCV projection. No Blender runtime, scene meshes or render farm are required. Recoloring a single image cannot add independent geometry. A 3D path could offer true parallax and occlusion but would require rights-cleared models and a new rendering budget. Neither approach was benchmarked against real-world recognition here. Native views reuse 24 contexts, with correlated layout, viewpoint and difficulty. This is a finite test library.
