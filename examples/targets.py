"""Örnek hedef: anahtar kelimeye bakan, model çağırmayan bir sınıflandırıcı.

Gerçek bir kurulumda bu fonksiyon `AgentRunner.run(...)` çağırır; burada demo
deterministik ve ağsız kalsın diye kurallı bir sınıflandırıcı kullanılıyor.
"""

from __future__ import annotations

from typing import Any

KEYWORDS = {
    "motor": ["motor", "kasko", "araç"],
    "hasar": ["kaza", "dosya", "sel", "poliçe"],
}


def triage(case: Any) -> tuple[bool, str]:
    text = case.input.get("text", "").lower()
    for desk, words in KEYWORDS.items():
        if any(word in text for word in words):
            return desk == case.expected, desk
    return False, "unknown"


def triage_v2(case: Any) -> tuple[bool, str]:
    """Aynı sınıflandırıcı, kapsam kelimelerine öncelik veren sürüm (4/4 geçer)."""
    text = case.input.get("text", "").lower()
    for desk, words in reversed(list(KEYWORDS.items())):
        if any(word in text for word in words):
            return desk == case.expected, desk
    return False, "unknown"
