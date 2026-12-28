"""Marking, the paired comparison and what is left out.

Limits: an exact sign test on the items where only one of two takers is right. It says whether a gap on these items is
more than chance, not how good anybody mixes. Items whose source page the pool cites are dropped for every taker, so that
an arm is never scored on a page its own knowledge was written from; an unnoticed rewrite of a page stays possible.
"""
from __future__ import annotations

from math import comb


def independent(items: list[dict], pool_sources: set[str]) -> tuple[list[dict], list[str]]:
    """``(items kept, ids dropped because the pool cites their source)``."""
    def key(url: str) -> str:
        return url.split("://", 1)[-1].removeprefix("www.").split("#")[0].rstrip("/")

    cited = {key(u) for u in pool_sources}
    dropped = [i["id"] for i in items if i["source"] and key(i["source"]) in cited]
    return [i for i in items if i["id"] not in dropped], dropped


def mark(items: list[dict], answers: dict[str, int | None]) -> dict[str, bool]:
    """``{id: right}``; a missing answer is wrong."""
    return {i["id"]: answers.get(i["id"]) == i["answer"] for i in items}


def sign_test(only_first: int, only_second: int) -> float:
    """Two-sided exact p for the split of the items only one taker got right."""
    n = only_first + only_second
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, k) for k in range(max(only_first, only_second), n + 1)) / 2 ** n)


def compare(first: dict[str, bool], second: dict[str, bool]) -> dict:
    """The paired result over the items both took."""
    both = sorted(set(first) & set(second))
    a = sum(first[i] and not second[i] for i in both)
    b = sum(second[i] and not first[i] for i in both)
    return {"items": len(both), "first_right": sum(first[i] for i in both), "second_right": sum(second[i] for i in both),
            "only_first": a, "only_second": b, "p": round(sign_test(a, b), 4)}


def longest_choice(items: list[dict]) -> int:
    """How many a taker gets who always picks the longest choice: a check that the writing does not give the key away."""
    return sum(max(range(4), key=lambda k: len(i["choices"][k])) == i["answer"] for i in items)


def support(results: list[dict], right: dict[str, bool]) -> dict:
    """For the pool arm (DJAI-543): right answers that rest on an entry it really opened, and those that do not."""
    held = {r["id"] for r in results if set(r["cites"]) & set(r["opened"])}
    invented = sorted({c for r in results for c in r["cites"] if c not in r["opened"]})
    return {"right_from_pool": sum(ok and i in held for i, ok in right.items()),
            "right_without_pool": sum(ok and i not in held for i, ok in right.items()),
            "cited_not_opened": invented}
