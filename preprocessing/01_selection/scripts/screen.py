"""Reproduce Step 3 sampling from the reviewed product manifest."""

from collections import Counter, defaultdict
import random
import re

from .corpus import MANIFESTS, read_csv, read_json


def priority(row):
    group = int(row["group_id"])
    ingredients = row["active_ingredients"].casefold()
    strength = row["registered_strength_and_form"].casefold()
    if group == 2:
        required, strengths = ("phenylephrine", "paracetamol", "chlorphen"), (500, 10, 2)
    elif group == 5:
        required, strengths = ("hydroxide", "magnesium", "simeth"), (178, 233, 30)
    else:
        return False
    return all(x in ingredients for x in required) and all(
        re.search(rf"\b{x}\s*mg\b", strength) for x in strengths
    )


def stratified_order(rows, rng):
    buckets = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["product_id"]):
        key = (row["active_ingredients"].casefold(), row["registered_strength_and_form"].casefold())
        buckets[key].append(row)
    keys = sorted(buckets)
    rng.shuffle(keys)
    for key in keys:
        rng.shuffle(buckets[key])
    while any(buckets.values()):
        for key in keys:
            if buckets[key]:
                yield buckets[key].pop()


def select(repo, quota=10, cap=15, target=100, seed=42):
    if not 0 < quota <= cap or target < 1:
        raise ValueError("Require positive quotas with quota at or below the group cap")
    manifest = read_csv(repo / MANIFESTS / "step3_manifest.csv")
    groups = defaultdict(dict)
    for row in manifest:
        if row["status"] in {"Eligible", "Included"} or row["reason"] == "Eligible, outside the frozen sample allocation.":
            groups[int(row["group_id"])].setdefault(row["leaflet_id"], row)
    rng = random.Random(seed)
    selected, surplus = {}, {}
    for group, candidates in sorted(groups.items()):
        preferred = [x for x in candidates.values() if priority(x)]
        other = [x for x in candidates.values() if not priority(x)]
        order = [*stratified_order(preferred, rng), *stratified_order(other, rng)]
        if len(selected) < target:
            for row in order[:min(quota, target-len(selected))]:
                selected[row["leaflet_id"]] = group
        surplus[group] = order[quota:cap]
    while len(selected) < target and any(surplus.values()):
        for group, rows in surplus.items():
            if rows and len(selected) < target:
                selected[rows.pop(0)["leaflet_id"]] = group
    reference = read_json(repo / MANIFESTS / "step3_snapshot.json")
    frozen = {r["leaflet_id"] for r in reference["leaflets"]}
    return {
        "selected_count": len(selected), "target": target, "seed": seed,
        "group_counts": dict(sorted(Counter(selected.values()).items())),
        "matches_published_snapshot": set(selected) == frozen,
        "selected_leaflet_ids": sorted(selected),
    }
