# Offline traffic-v3 candidate

The new profile is opt-in. The existing --traffic schedule replays the frozen 24-image traffic-v2 pilot. Without either option the original renderer, --sampling and --pack scene-pack-v1 path remain available. Local packs accepted by that path have no traffic observation metadata and cannot be mixed into this backend.

    vn-lpr generate road --traffic-set all --count 64 --seed 38141
    vn-lpr generate subset --traffic-set 0,2,6,7 --count 32 --resolution 294x230 --vehicles 1,1,3,2,1 --workers 1
    vn-lpr report road
    vn-lpr validate road --mode replay
    vn-lpr preview road gallery --limit 24 --format both

Use all or sorted unique source numbers from 0 to 7. Sizes are 392x298, 343x264 and 294x230 with a 26 px footer. Weights are integers from 0 through 100 for scooter, motorcycle, passenger car, van and truck. Default 2,2,2,1,1 follows available scenes. At least one must be positive. Each run has 1–256 images with one or two workers subject to memory and disk preflight. Keep each run separate. New seeds do not create new source groups.

## Sampling and validation

A largest-deficit stream chooses category. Prefer least used compatible tiles and then least used sources. Among least used tiers minimize prior occurrences across vehicle, layout, illumination, source and view. The seed resolves ties. Font, transcript and exposure use separate streams. Stress tiers influence overlapping JPEG, motion and pixel ranges. They do not predict readability. The projected ordinal mask uses crop coordinates before optical degradation. A primary synthetic target alone is labeled. No detector or recognition claim.

The source atlas, its RGB tile hash, scene, transcript, parent and verified thumbnail links join transitive components. Every selected atlas is read and checked in full validation. With fewer than three surviving groups, only train is populated. A nonempty split does not guarantee usable evaluation. Inspect quality.partitions for source counts, missing categories, reuse and joint frequencies. Generic lighting and mount weights in the report are comparison targets, not constraints. Each record has mode, weather, category and aspect. Weather is unknown when the source gives insufficient evidence. Fixed photographs or synthetic illustrations cannot support arbitrary relighting or a new viewpoint simply by reassigning metadata.

## Asset provenance

IDs 0–2 come from Traffic Pilot 02 (junction, overpass, market), 3–5 from Pilot 01 (daylight, rainy night, monochrome), 6–7 from this study (port approach and roundabout). One text-only ImageGen job per sheet. Each has eight compositions, with some common geometry or scene motifs. Do not treat 64 crops as independent cameras. Hash pins reside in traffic.py and road.py. No original private references, predictions, historical fonts or camera metadata are distributed. The UI and previous OCR were excluded. No inference service, model or network access is needed after installation.

Two-wheel views are rear only. Vehicle category, layout, weather and illumination come from the artwork. Rounded bins are qualitative labels. Shared backgrounds, narrow mounts, artificial lettering, logo-like details, limited harsh occlusion and repeated road geometry remain review items. The research tokens use existing fictional slots, with no issuance check. See [asset terms and notices](../ATTRIBUTION.md).
