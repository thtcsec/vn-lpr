# Traffic Pilot 02 · experimental profile

Use the installed CLI with a new destination. The default renderer and historical recipes are unchanged.

    vn-lpr generate pilot02 --traffic --seed 92367
    vn-lpr validate pilot02 --mode quick
    vn-lpr validate pilot02 --mode full
    vn-lpr validate pilot02 --mode replay
    vn-lpr preview pilot02 inspection --limit 24 --format both

The native-v2 backend traffic-v2 requires 24 samples, one worker, bundled sources and the built-in sampling profile. Change the seed to resample fictional content, fonts, difficulty allocation and optics. Parent, asset, transcript and thumbnail links remain active. Every source atlas is also a grouping key. Never pool separate runs without regrouping. Three independent source groups permit only three eight-image splits if no groups merge. The generic 75/12.5/12.5 target in quality reports is infeasible here. This pilot is unsuitable for estimating recognition performance.

The planner scores 512 bounded schedules against a feasible starting design. Each source gets two of each tier. Scooters, motorcycles and passenger cars each cover all tiers. Vans and trucks each cover three. Quality parameters use overlapping ranges and separate seeded draws. Difficulty names express designed stress, not measured readability. The renderer projects glyphs before sampling and compressing the observation, then crops. Masks represent projected ink before optical degradation. The synthetic footer stays outside all boxes.

## Provenance and limitations

Three locally packaged OpenAI ImageGen atlases were generated once from original text descriptions of a junction, a flyover and a market street. No private pixels or historical predictions were supplied. Each atlas has eight cells. The SHA-256 pins in traffic.py cover original PNGs. Each record also stores the RGB tile digest. Separate tiles can share styles and road geometry. Do not interpret them as independent camera sites. Lighting, wetness, vehicle appearance and angle are scene tags, not sensor measurements. All monochrome scenes are wet night views and all two-wheel views are rear. The long and compact research formats reuse the existing fictional grammar. No registration validity is implied.

No external generation service is used at runtime. Existing font notices apply. See [asset terms and notices](../ATTRIBUTION.md).
