from collections import defaultdict
import hashlib
import random

_PRIME = 2_305_843_009_213_693_951


def _stable_hash(value: str) -> int:
    digest = hashlib.blake2b(value.encode("utf-8"), digest_size=8).digest()
    return int.from_bytes(digest, "big")


def jaccard(left: set, right: set) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def _hash_parameters(num_perm: int, seed: int):
    rng = random.Random(seed)
    return [(rng.randrange(1, _PRIME), rng.randrange(0, _PRIME)) for _ in range(num_perm)]


def signature(items, parameters):
    values = {_stable_hash(str(item)) for item in items}
    if not values:
        raise ValueError("Нельзя построить MinHash-подпись для пустого множества.")
    return tuple(min((a * value + b) % _PRIME for value in values) for a, b in parameters)


def build_lsh_index(signatures: dict, bands: int):
    if not signatures:
        raise ValueError("Нет профилей для построения LSH-индекса.")
    signature_size = len(next(iter(signatures.values())))
    if not 1 <= bands <= signature_size:
        raise ValueError("Количество полос должно быть от 1 до числа хешей.")
    index = defaultdict(set)
    for entity, sig in signatures.items():
        for band in range(bands):
            start = band * signature_size // bands
            end = (band + 1) * signature_size // bands
            index[(band, sig[start:end])].add(entity)
    return index


def find_candidates(entity, signatures: dict, index: dict, bands: int):
    sig = signatures[entity]
    signature_size = len(sig)
    candidates = set()
    for band in range(bands):
        start = band * signature_size // bands
        end = (band + 1) * signature_size // bands
        candidates.update(index.get((band, sig[start:end]), set()))
    candidates.discard(entity)
    return candidates


def find_similar_profiles(
    pairs,
    threshold: float = 0.5,
    num_perm: int = 128,
    bands: int = 32,
    seed: int = 42,
    max_profiles: int = 800,
):
    """Ищет похожие множества. Для больших CSV детерминированно ограничивает число профилей."""
    if not 0 <= threshold <= 1:
        raise ValueError("Порог Jaccard должен быть от 0 до 1.")
    if num_perm < 1 or not 1 <= bands <= num_perm:
        raise ValueError("Проверьте num_perm и bands.")

    profiles = defaultdict(set)
    for entity, item in pairs:
        if entity is not None and item is not None:
            profiles[str(entity)].add(str(item))
    profiles = {key: items for key, items in profiles.items() if items}
    if len(profiles) < 2:
        raise ValueError("Нужно минимум два непустых профиля.")

    profiles_total = len(profiles)
    if max_profiles is not None and len(profiles) > max_profiles:
        selected = random.Random(seed).sample(sorted(profiles), max_profiles)
        profiles = {entity: profiles[entity] for entity in selected}

    params = _hash_parameters(num_perm, seed)
    signatures = {entity: signature(items, params) for entity, items in profiles.items()}
    index = build_lsh_index(signatures, bands)
    matches = []
    for entity in sorted(profiles):
        candidates = find_candidates(entity, signatures, index, bands)
        for other in sorted(candidates):
            if other <= entity:
                continue
            similarity = jaccard(profiles[entity], profiles[other])
            if similarity >= threshold:
                matches.append({"left": entity, "right": other, "similarity": similarity})
    matches.sort(key=lambda row: row["similarity"], reverse=True)
    return {
        "profiles": len(profiles),
        "profiles_total": profiles_total,
        "sampled": len(profiles) < profiles_total,
        "pairs": len(matches),
        "matches": matches[:100],
        "num_perm": num_perm,
        "bands": bands,
        "threshold": threshold,
    }
