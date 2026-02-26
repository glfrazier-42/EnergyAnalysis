"""Merge energy and weather data, compute heating statistics and performance metrics."""


def merge_energy_weather(energy_records, weather_dict):
    """Join daily energy records with weather data by date.

    Returns a list of merged dicts, only for dates present in both datasets:
      [{'date': str, 'kwh': float, 'temp_min': float, 'temp_max': float,
        'temp_mean': float, 'hdd': float}, ...]

    hdd = heating degree days (base 65°F): max(0, 65 - temp_mean)
    """
    merged = []
    for rec in energy_records:
        date = rec['date']
        if date in weather_dict:
            wx = weather_dict[date]
            hdd = max(0.0, 65.0 - wx['temp_mean'])
            merged.append({
                'date': date,
                'kwh': rec['kwh'],
                'temp_min': wx['temp_min'],
                'temp_max': wx['temp_max'],
                'temp_mean': wx['temp_mean'],
                'hdd': hdd,
            })
    return merged


def estimate_base_load(merged, warm_threshold=55.0):
    """Estimate non-HVAC base load from days where mean temp > warm_threshold.

    Returns average daily kWh on warm days, or None if insufficient data.
    """
    warm_days = [r for r in merged if r['temp_mean'] > warm_threshold]
    if len(warm_days) < 3:
        return None
    return sum(r['kwh'] for r in warm_days) / len(warm_days)


def compute_temperature_bins(merged, bin_width=5.0):
    """Group days into temperature bins by mean temp and compute average kWh per bin.

    Returns a list of dicts sorted by bin midpoint:
      [{'bin_low': float, 'bin_high': float, 'bin_mid': float,
        'avg_kwh': float, 'min_kwh': float, 'max_kwh': float,
        'count': int, 'dates': [str, ...]}, ...]
    """
    from collections import defaultdict
    import math

    bins = defaultdict(list)
    for rec in merged:
        bin_low = math.floor(rec['temp_mean'] / bin_width) * bin_width
        bins[bin_low].append(rec)

    result = []
    for bin_low in sorted(bins.keys()):
        days = bins[bin_low]
        kwh_values = [r['kwh'] for r in days]
        result.append({
            'bin_low': bin_low,
            'bin_high': bin_low + bin_width,
            'bin_mid': bin_low + bin_width / 2,
            'avg_kwh': sum(kwh_values) / len(kwh_values),
            'min_kwh': min(kwh_values),
            'max_kwh': max(kwh_values),
            'count': len(days),
            'dates': [r['date'] for r in days],
        })
    return result


def linear_regression(x, y):
    """Simple linear regression: y = slope * x + intercept.

    Returns (slope, intercept, r_squared).
    No external dependencies — pure Python.
    """
    n = len(x)
    if n < 2:
        return None, None, None

    sum_x = sum(x)
    sum_y = sum(y)
    sum_xy = sum(xi * yi for xi, yi in zip(x, y))
    sum_x2 = sum(xi * xi for xi in x)
    sum_y2 = sum(yi * yi for yi in y)

    denom = n * sum_x2 - sum_x * sum_x
    if denom == 0:
        return None, None, None

    slope = (n * sum_xy - sum_x * sum_y) / denom
    intercept = (sum_y - slope * sum_x) / n

    # R-squared
    ss_res = sum((yi - (slope * xi + intercept)) ** 2 for xi, yi in zip(x, y))
    mean_y = sum_y / n
    ss_tot = sum((yi - mean_y) ** 2 for yi in y)
    r_squared = 1.0 - (ss_res / ss_tot) if ss_tot != 0 else 0.0

    return slope, intercept, r_squared


def _r_squared(y_actual, y_predicted):
    """Compute R² given actual and predicted arrays."""
    import numpy as np
    ss_res = np.sum((y_actual - y_predicted) ** 2)
    ss_tot = np.sum((y_actual - np.mean(y_actual)) ** 2)
    return float(1.0 - (ss_res / ss_tot)) if ss_tot != 0 else 0.0


def fit_models(temps, kwhs, base_load):
    """Fit multiple models to kWh vs. temperature data.

    All non-linear models pin the base load to the observed value rather
    than letting the optimizer choose a physically meaningless value.

    Returns a dict of model_name -> result_dict, where each result_dict has:
      - name: human label
      - form: equation string
      - parameters: dict of named parameter values
      - r_squared: goodness of fit
      - predict: callable(temp) -> predicted kWh

    Models that fail to fit are omitted from the result.
    """
    import numpy as np
    from scipy.optimize import curve_fit

    x = np.array(temps)
    y = np.array(kwhs)
    bl = base_load if base_load is not None else 50.0
    results = {}

    # --- Exponential: kwh = a * exp(-b * temp) + base_load ---
    try:
        def exp_model(temp, a, b):
            return a * np.exp(-b * temp) + bl

        a0 = max(y) - bl
        popt, _ = curve_fit(exp_model, x, y, p0=[a0, 0.05], maxfev=10000)
        a, b = popt
        r2 = _r_squared(y, exp_model(x, a, b))
        results['exponential'] = {
            'name': 'Exponential (pinned base load)',
            'form': 'kwh = a * exp(-b * temp) + base_load',
            'parameters': {'a': float(a), 'b': float(b), 'base_load': float(bl)},
            'r_squared': r2,
            'predict': lambda t, _a=a, _b=b, _bl=bl: float(_a * np.exp(-_b * t) + _bl),
        }
    except (RuntimeError, ValueError):
        pass

    # --- Power law: kwh = a * (65 - temp)^n + base_load ---
    try:
        def power_model(temp, a, n):
            delta = np.maximum(65.0 - temp, 0.0)
            return a * np.power(delta, n) + bl

        popt, _ = curve_fit(power_model, x, y, p0=[1.0, 1.3], maxfev=10000)
        a, n = popt
        r2 = _r_squared(y, power_model(x, a, n))
        results['power_law'] = {
            'name': 'Power law (pinned base load)',
            'form': 'kwh = a * (65 - temp)^n + base_load',
            'parameters': {'a': float(a), 'n': float(n), 'base_load': float(bl)},
            'r_squared': r2,
            'predict': lambda t, _a=a, _n=n, _bl=bl: float(_a * max(65.0 - t, 0.0)**_n + _bl),
        }
    except (RuntimeError, ValueError):
        pass

    # --- Quadratic: kwh = c0 + c1*temp + c2*temp^2 ---
    try:
        coeffs = np.polyfit(x, y, 2)
        poly = np.poly1d(coeffs)
        r2 = _r_squared(y, poly(x))
        c2, c1, c0 = [float(c) for c in coeffs]
        results['quadratic'] = {
            'name': 'Quadratic polynomial',
            'form': 'kwh = c0 + c1*temp + c2*temp^2',
            'parameters': {'c0': c0, 'c1': c1, 'c2': c2},
            'r_squared': r2,
            'predict': lambda t, _p=poly: float(_p(t)),
        }
    except (np.linalg.LinAlgError, ValueError):
        pass

    # --- Cubic: kwh = c0 + c1*temp + c2*temp^2 + c3*temp^3 ---
    try:
        coeffs = np.polyfit(x, y, 3)
        poly = np.poly1d(coeffs)
        r2 = _r_squared(y, poly(x))
        c3, c2, c1, c0 = [float(c) for c in coeffs]
        results['cubic'] = {
            'name': 'Cubic polynomial',
            'form': 'kwh = c0 + c1*temp + c2*temp^2 + c3*temp^3',
            'parameters': {'c0': c0, 'c1': c1, 'c2': c2, 'c3': c3},
            'r_squared': r2,
            'predict': lambda t, _p=poly: float(_p(t)),
        }
    except (np.linalg.LinAlgError, ValueError):
        pass

    return results


def analyze_heating_performance(merged, aux_heat_threshold=20.0):
    """Compute key heating performance metrics.

    Returns a dict with:
      - regression: slope/intercept/r² of kWh vs mean temp
      - base_load_kwh: estimated daily non-HVAC load
      - temperature_bins: binned averages
      - cold_days: days where temp_min <= aux_heat_threshold
      - summary_stats: monthly totals and averages
    """
    # Overall regression: kWh vs mean temp
    temps = [r['temp_mean'] for r in merged]
    kwhs = [r['kwh'] for r in merged]
    slope, intercept, r_sq = linear_regression(temps, kwhs)

    # Base load
    base_load = estimate_base_load(merged)

    # Fit all non-linear models
    models = fit_models(temps, kwhs, base_load)

    # Temperature bins
    bins = compute_temperature_bins(merged)

    # Days where aux heat likely engaged
    cold_days = [r for r in merged if r['temp_min'] <= aux_heat_threshold]

    # Monthly summaries
    from collections import defaultdict
    monthly = defaultdict(lambda: {'kwh': 0, 'days': 0, 'hdd': 0})
    for r in merged:
        month_key = r['date'][:7]  # YYYY-MM
        monthly[month_key]['kwh'] += r['kwh']
        monthly[month_key]['days'] += 1
        monthly[month_key]['hdd'] += r['hdd']

    summary_stats = {
        k: {
            'total_kwh': v['kwh'],
            'days': v['days'],
            'avg_daily_kwh': v['kwh'] / v['days'] if v['days'] > 0 else 0,
            'total_hdd': v['hdd'],
        }
        for k, v in sorted(monthly.items())
    }

    return {
        'regression': {
            'slope': slope,
            'intercept': intercept,
            'r_squared': r_sq,
            'interpretation': (
                f"Each 1°F drop in mean temp adds ~{abs(slope):.1f} kWh/day"
                if slope is not None else "Insufficient data"
            ),
        },
        'base_load_kwh': base_load,
        'models': models,
        'temperature_bins': bins,
        'cold_days': cold_days,
        'cold_day_count': len(cold_days),
        'summary_stats': summary_stats,
        'total_days': len(merged),
    }


def write_merged_csv(merged, filepath):
    """Write merged energy+weather data to CSV for external analysis."""
    import csv
    with open(filepath, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=[
            'date', 'kwh', 'temp_min', 'temp_max', 'temp_mean', 'hdd'
        ])
        writer.writeheader()
        writer.writerows(merged)


def write_analysis_json(results, merged, filepath, label=None):
    """Write analysis parameters to a JSON file for archival and comparison.

    The output is a self-describing record: it identifies the models,
    their parameters, the data range they were fit to, and summary statistics.
    """
    import json
    from datetime import date

    dates = [r['date'] for r in merged]
    reg = results['regression']

    # Build models dict for JSON (exclude non-serializable 'predict' functions)
    models_json = {
        'linear': {
            'name': 'Linear regression',
            'form': 'kwh = slope * temp + intercept',
            'parameters': {
                'slope': reg['slope'],
                'intercept': reg['intercept'],
            },
            'r_squared': reg['r_squared'],
        },
    }

    for name, model in results.get('models', {}).items():
        models_json[name] = {
            'name': model['name'],
            'form': model['form'],
            'parameters': model['parameters'],
            'r_squared': model['r_squared'],
        }

    # Sort by R² descending and note the best
    ranked = sorted(models_json.items(), key=lambda kv: kv[1]['r_squared'], reverse=True)
    best_name = ranked[0][0] if ranked else None

    record = {
        'generated': date.today().isoformat(),
        'label': label or 'unlabeled',
        'data_range': {
            'start': min(dates),
            'end': max(dates),
            'days': len(merged),
        },
        'base_load_kwh': results['base_load_kwh'],
        'best_model': best_name,
        'models': models_json,
        'summary_stats': results['summary_stats'],
    }

    with open(filepath, 'w') as f:
        json.dump(record, f, indent=2)

    return record
