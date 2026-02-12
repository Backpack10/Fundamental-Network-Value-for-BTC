from collections import deque

_REGIME_MEMORY = deque(maxlen=7)  # 7-day persistence

def detect_regime(mvrv):
    if mvrv < 1.0:
        candidate = "capitulation"
    elif mvrv < 1.5:
        candidate = "accumulation"
    elif mvrv < 2.5:
        candidate = "expansion"
    else:
        candidate = "mania"

    _REGIME_MEMORY.append(candidate)

    # Only switch if stable
    if _REGIME_MEMORY.count(candidate) >= 5:
        return candidate

    # Otherwise hold previous regime
    return _REGIME_MEMORY[0]
