"""Balanced research cells. Weights express design choices, never traffic frequency."""

from collections import Counter
import numpy as np

LETTERS = "ABCDEFGHKLMNPSTUVXYZ"
PREFIXES = "01 02 03 04 05 06 07 08 09 10 42 44 45 46 87 91 96".split()
FONTS = ["Barlow", "Oswald", "RobotoCondensed"]
TIERS = ["easy", "moderate", "hard", "extreme"]
DEFAULT = {"leading": [1, 1, 1, 1, 1], "letters": [1] * 20, "digits": [1] * 10}


def draw(rng, symbols, weights, count):
    # Systematic resampling keeps each count within one of its quota.
    cdf = np.cumsum(weights)
    slots = (np.arange(count) + rng.random()) * cdf[-1] / count
    values = np.array(list(symbols))[np.searchsorted(cdf, slots, side="right")]
    rng.shuffle(values)
    return values.tolist()


def parents(seed, weights):
    if not isinstance(weights, dict) or weights.keys() != DEFAULT.keys():
        raise ValueError("expected leading, letters and digits weights")
    for key, expected in DEFAULT.items():
        w = weights[key]
        if (
            not isinstance(w, list)
            or len(w) != len(expected)
            or any(type(x) is not int or not 1 <= x <= 100 for x in w)
        ):
            raise ValueError(f"invalid weights for {key}")
    rng = np.random.default_rng(seed)
    letters = draw(rng, LETTERS, weights["letters"], 36)
    result = []
    for layout in ("double", "single"):
        leading = draw(rng, "01489", weights["leading"], 12)
        pools = {}
        for c in sorted(set(leading)):
            opts = [v for v in PREFIXES if v.startswith(c)]
            pools[c] = draw(rng, opts, [1] * len(opts), leading.count(c))
        digits = [draw(rng, "0123456789", weights["digits"], 12) for _ in range(5)]
        for i, c in enumerate(leading):
            series = letters.pop() + (letters.pop() if layout == "double" else "")
            tail = "".join(d[i] for d in digits)
            if tail == "00000":
                tail = tail[:-1] + str(rng.integers(1, 10))
            result.append(
                [pools[c].pop() + series + tail, layout, int(rng.integers(-9, 10))]
            )
    return result


def vary(light, parent, index):
    i = index % 12
    tier, j = divmod(i, 3)
    rng = np.random.default_rng(int(parent, 16))
    tag = ["clear", "shadow", ["motion", "wet", "motion"][j], "edge"][tier]
    return dict(
        key=light,
        lighting=light,
        condition=tag,
        difficulty=TIERS[tier],
        typeface=FONTS[(j + tier + index // 12) % 3],
        style=(j + tier + index // 12) % 4,
        scale=round(
            rng.uniform(0.55, 0.82) if tier != 3 else rng.uniform(0.77, 0.88), 3
        ),
        vertical=int(rng.integers(-10, 16)),
        shift=int(rng.integers(-13, 14)),
        surround=rng.integers(8, 96, 3).tolist(),
        yaw=round(rng.uniform(-0.17, 0.17), 3),
        roll=0,
        width=[214, 165, 115, 89][tier] + j * 7,
        jpeg=[78, 59, 39, 27][tier] + j,
        sigma=[0.78, 1.12, 1.68, 2.0][tier],
        motion=9 if tag == "motion" else [1, 3, 3, 7][tier],
        noise=[2, 4, 6, 8][tier],
        tint=[0.98, 1, 0.98],
    )


def domain_parents(rows, mixed=False, seed=42173):
    """A length challenge, with artificial prefixes inherited from the sampler."""
    result = []
    counts = Counter(c for t, _, _ in rows for c in t if c.isalpha())
    for i, (token, layout, angle) in enumerate(rows):
        if i >= 12 and i % 3 == 1:
            layout = "double"
        if i in (2, 6, 10):
            # Prefer retaining the rarer letter when shortening a series.
            keep, drop = sorted(token[2:4], key=counts.get)
            counts[drop] -= 1
            series_digit = (
                str(np.random.default_rng([seed, i, 23]).integers(1, 10))
                if mixed
                else token[4]
            )
            token = token[:2] + keep + series_digit + token[-4:]
        elif mixed and i in (1, 5, 8):
            # Older research category with a letter-digit series and five digits.
            keep, drop = sorted(token[2:4], key=counts.get)
            counts[drop] -= 1
            token = (
                token[:2]
                + keep
                + str(np.random.default_rng([seed, i, 23]).integers(1, 10))
                + token[4:]
            )
        elif i in (12, 20):
            token = token[:3] + token[-4:]
        elif i == 16:
            token = token[:3] + token[-3:]
        if mixed:
            start = 4 if i < 12 else 3
            if not int(token[start:]):
                token = token[:-1] + "1"
        result.append([token, layout, angle])
    return result


def capture(p, index, token, layout):
    bike = index < 12
    rng = np.random.default_rng(913 + index)
    tier, j = divmod(index % 12, 3)
    p.update(
        vehicle="motorcycle" if bike else "car",
        series_end=4 if bike else 3,
        suffix_length=len(token) - (4 if bike else 3),
        mount="tail"
        if bike
        else "recess"
        if layout == "double" or index in (14, 18)
        else "grille",
        body_roll=int(rng.integers(-5, 6)),
        roll=int(rng.integers(-6, 7)),
        scale=[0.59, 0.49, 0.72, 0.81, 0.45, 0.60, 0.48, 0.57, 0.68, 0.62, 0.75, 0.51][
            index % 12
        ],
        shift=int(rng.integers(-29, 30)),
        vertical=int(rng.integers(-19, 23)),
        width=[184, 158, 117, 94][tier] + [4, 24, -7][j],
        resample=["linear", "cubic", "linear"][(index + tier) % 3],
        shade=[0.53, 1.09, 0.8, 0.42, 0.94, 0.63][index % 6],
        night_mode=["cool", "warm", "mono", "warm", "cool", "warm"][index % 6],
        obstruction=["left", "bottom", "right"][j] if tier == 3 else "none",
    )
    return p
