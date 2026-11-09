"""Small statistics helpers shared by exports and reports."""

Z_95 = 1.959963984540054


def wilson(successes, total):
    """95% Wilson score interval for a proportion, or (None, None) when there are no trials."""
    if not total:
        return None, None
    proportion = successes / total
    denominator = 1 + Z_95 ** 2 / total
    center = (proportion + Z_95 ** 2 / (2 * total)) / denominator
    half = Z_95 * ((proportion * (1 - proportion) / total + Z_95 ** 2 / (4 * total * total)) ** 0.5) / denominator
    return max(0, center - half), min(1, center + half)
