"""Derived quality reporting. No timing data enters the dataset."""

from collections import Counter
from .groups import dimensions
from .profiles import TIERS, FONTS
from .sampling import MOUNTS


def quality(records, recipe):
    bins = {}
    for name in ("all", "train", "validation", "test"):
        rows = [r for r in records if name == "all" or r["partition"] == name]
        fields = [dimensions(r) for r in rows]
        counts = {
            key: Counter(d[key] for d in fields) for key in dimensions(records[0])
        }
        if "typography" in recipe:
            counts["single_car_tier_font_style"] = Counter(
                "/".join(p[k] for k in ("difficulty", "typeface", "letter_style"))
                for r in rows
                if "letter_style" in (p := r["settings"])
            )
        chars = Counter()
        for r in rows:
            spec = r["settings"]["format"]
            chars.update(spec["slot"] + spec["series"] + spec["sequence"])
        bins[name] = dict(
            images=len(rows),
            groups=len({r["group"] for r in rows}),
            parents=len({r["parent"] for r in rows}),
            scenes=len({r["lineage"]["scene"] for r in rows}),
            characters=chars,
            counts=counts,
            missing={
                k: sorted(set(bins["all"]["counts"][k]) - set(v))
                for k, v in counts.items()
            }
            if name != "all"
            else {},
        )
    if recipe.get("backend") == "traffic-v3":
        for name, stats in bins.items():
            subset = [r for r in records if name == "all" or r["partition"] == name]
            for key in ("category", "mode", "aspect", "weather"):
                stats["counts"][key] = Counter(r["settings"][key] for r in subset)
                if name != "all":
                    stats["missing"][key] = sorted(
                        set(bins["all"]["counts"][key]) - set(stats["counts"][key])
                    )
            stats["sources"] = Counter(r["lineage"]["sheet"] for r in subset)
            stats["scene_reuse"] = stats["images"] - stats["scenes"]
            stats["joint"] = Counter(
                "/".join(
                    (
                        r["settings"]["category"],
                        r["layout"],
                        r["settings"]["mode"],
                        r["settings"]["difficulty"],
                    )
                )
                for r in subset
            )
    deviation = {}
    for key, names in dict(
        mount=MOUNTS, font=FONTS, difficulty=TIERS, lighting=["day", "night"]
    ).items():
        w = recipe["sampling"][key]
        deviation[key] = {
            name: round(
                bins["all"]["counts"][key][name] - len(records) * weight / sum(w), 3
            )
            for name, weight in zip(names, w)
        }
    if recipe.get("backend") == "traffic-v3":
        from .road import VEHICLES, options

        weights = options(**recipe["road"])[2]
        deviation["category"] = {
            k: round(
                bins["all"]["counts"]["category"][k] - len(records) * w / sum(weights),
                3,
            )
            for k, w in zip(VEHICLES, weights)
        }
    return dict(
        partitions=bins,
        requested_weights=recipe["sampling"],
        actual_minus_target=deviation,
        partition_delta={
            k: bins[k]["images"] - len(records) * v
            for k, v in dict(train=0.75, validation=0.125, test=0.125).items()
        },
        has_three_splits=all(v["images"] > 0 for v in bins.values()),
        warnings=["insufficient independent groups, train only"]
        if bins["all"]["groups"] < 3
        else ["missing strata in at least one split"]
        if any(any(b["missing"].values()) for b in bins.values())
        else [],
    )


def summary(report):
    q = report["quality"]
    lines = ["partition  images  parents  scenes  groups  characters"]
    for k, v in q["partitions"].items():
        lines.append(
            f"{k:10} {v['images']:6} {v['parents']:8} {v['scenes']:7} {v['groups']:7} {len(v['characters']):11}"
        )
        for field, counts in v["counts"].items():
            lines.append(
                f"  {field} "
                + " ".join(f"{key}={n}" for key, n in sorted(counts.items()))
            )
    lines.append(
        f"Exact duplicates {report['exact_duplicates']} / candidates {report['candidate_near_pairs']} / lineage leaks {report['lineage_leaks']}"
    )
    lines.append(
        f"Validated glyphs {report['glyphs']} / partial geometry {report['partial']} / OCR readability unknown"
    )
    return "\n".join(lines + q["warnings"])
