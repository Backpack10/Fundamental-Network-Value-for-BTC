import numpy as np

def compute_percentile(value, historical_series):
    """
    Returns percentile rank of `value` relative to `historical_series`.
    """
    historical = np.asarray(historical_series)
    historical = historical[~np.isnan(historical)]

    if len(historical) == 0:
        return None

    return float((historical < value).sum() / len(historical))
