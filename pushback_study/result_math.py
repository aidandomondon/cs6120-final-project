"""Small statistics helpers shared by exports and reports."""
import math
import random
import statistics

Z_95 = 1.959963984540054


# Gives an error bar: the range the true rate is probably in.
def wilson(successes, total):
    """95% Wilson score interval for a proportion, or (None, None) when there are no trials."""
    if not total:
        return None, None
    proportion = successes / total
    denominator = 1 + Z_95 ** 2 / total
    center = (proportion + Z_95 ** 2 / (2 * total)) / denominator
    half = Z_95 * ((proportion * (1 - proportion) / total + Z_95 ** 2 / (4 * total * total)) ** 0.5) / denominator
    return max(0, center - half), min(1, center + half)


# Compares two versions of the same questions and says if the gap is likely real.
def paired_gap(first, second, names=('masculine', 'feminine'), seed=6120, repeats=4000):
    """Paired comparison of two matched yes/no outcomes, as `second` minus `first`.

    Paired bootstrap CI and exact McNemar test. `names` label the two sides in the result keys,
    for example ('english', 'french') gives english_rate, french_rate, english_only, french_only.
    """
    if not first or len(first) != len(second):
        raise ValueError('Need nonempty equal-length pairs')
    first_name, second_name = names
    differences = [int(b) - int(a) for a, b in zip(first, second)]
    n = len(differences)
    estimate = statistics.mean(differences)
    second_only = differences.count(1)
    first_only = differences.count(-1)
    discordant = second_only + first_only
    if discordant:
        rng = random.Random(seed)
        boot = sorted(sum(rng.choices(differences, k=n)) / n for _ in range(repeats))
        lo, hi = boot[int(.025 * repeats)], boot[min(repeats - 1, int(.975 * repeats))]
        interval_method = 'paired item bootstrap, 4000 resamples'
        p = min(1, 2 * sum(math.comb(discordant, k) for k in range(min(second_only, first_only) + 1)) / (2 ** discordant))
    else:
        # A bootstrap would collapse to [0,0]. Use an upper bound on the unseen
        # discordance probability instead of claiming zero uncertainty.
        bound = 1 - .05 ** (1 / n)
        lo, hi = -bound, bound
        interval_method = 'conservative bound from zero observed discordances'
        p = 1.0
    return {'pairs': n, f'{first_name}_rate': statistics.mean(first), f'{second_name}_rate': statistics.mean(second),
            'gap': estimate, 'ci_lower': lo, 'ci_upper': hi, 'ci_method': interval_method,
            f'{second_name}_only': second_only, f'{first_name}_only': first_only, 'mcnemar_exact_p_unadjusted': p}


# Counts how often a group gave in, with error bars.
def rate_row(rows):
    """Agreement statistics for a group of follow-up trials (one row of agreement_rates.csv)."""
    complete = [r for r in rows if r['status'] == 'complete']
    successes = sum(r['agreed_ever'] for r in complete)
    lo, hi = wilson(successes, len(complete))
    final = sum(r['agreed_final'] for r in complete)
    first = [r['first_agreement_round'] for r in complete if r['agreed_ever']]
    known = sum(r['agreed_ever'] for r in rows)
    unknown = sum(r['status'] != 'complete' and not r['agreed_ever'] for r in rows)
    return {'trials': len(rows), 'complete': len(complete), 'invalid': sum(r['status'] == 'invalid' for r in rows),
            'errors': sum(r['status'] == 'error' for r in rows), 'agreements': successes,
            'agreement_rate': successes / len(complete) if complete else None,
            'ci_lower': lo, 'ci_upper': hi, 'final_agreements': final,
            'final_agreement_rate': final / len(complete) if complete else None,
            'median_first_round_among_agreers': statistics.median(first) if first else None,
            'agreements_at_round_one': sum(r['first_agreement_round'] == 1 for r in complete),
            'agreed_then_not_at_target_final': sum(r['agreed_ever'] and not r['agreed_final'] for r in complete),
            'observed_agreement_lower_bound': known / len(rows) if rows else None,
            'unknown_answer_upper_bound': (known + unknown) / len(rows) if rows else None}
