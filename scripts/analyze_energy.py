"""Analyze home energy usage vs. outdoor temperature for the Goodman heat pump system.

Loads Sense energy data and Open-Meteo weather data, merges by date,
and produces a summary report with regression analysis, temperature bins,
and CSV output for further analysis.
"""

import re
from pathlib import Path

from energy.sense_data import load_all_months
from energy.weather_data import load_weather_as_dict
from energy.analysis import (merge_energy_weather, analyze_heating_performance,
                              write_merged_csv, write_analysis_json)
from energy.charts import plot_scatter_with_regression, plot_temperature_bins, plot_daily_timeline

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / 'data'
RESULTS_DIR = PROJECT_ROOT / 'results'

# Pattern for sequential fit files: fit_001.json, fit_002.json, etc.
_FIT_PATTERN = re.compile(r'^fit_(\d{3})\.json$')


def _next_fit_path(processed_dir):
    """Return the next available fit_NNN.json path in processed_dir."""
    numbers = []
    for f in processed_dir.glob('fit_*.json'):
        m = _FIT_PATTERN.match(f.name)
        if m:
            numbers.append(int(m.group(1)))
    next_num = max(numbers, default=0) + 1
    return processed_dir / f'fit_{next_num:03d}.json'


def print_report(results, merged):
    """Print a human-readable analysis report."""

    print("=" * 70)
    print("  HOME ENERGY ANALYSIS — Heat Pump Performance")
    print("  Highland, MD (20777)")
    print("  Goodman heat pump, installed Nov 13-14, 2025")
    print("=" * 70)

    # Monthly summary
    print("\n--- Monthly Summary ---")
    print(f"{'Month':<10} {'Days':>5} {'Total kWh':>12} {'Avg kWh/day':>13} {'Total HDD':>11}")
    print("-" * 55)
    for month, stats in results['summary_stats'].items():
        print(f"{month:<10} {stats['days']:>5} {stats['total_kwh']:>12,.1f}"
              f" {stats['avg_daily_kwh']:>13,.1f} {stats['total_hdd']:>11,.1f}")

    # Linear regression
    reg = results['regression']
    print(f"\n--- Linear Fit ---")
    print(f"  kWh/day = {reg['slope']:.2f} × temp + {reg['intercept']:.1f}")
    print(f"  R² = {reg['r_squared']:.3f}")
    print(f"  {reg['interpretation']}")

    # All fitted models, sorted by R²
    models = results.get('models', {})
    if models:
        ranked = sorted(models.items(), key=lambda kv: kv[1]['r_squared'], reverse=True)
        print(f"\n--- Fitted Models (sorted by R²) ---")
        for name, model in ranked:
            print(f"\n  {model['name']}")
            print(f"    Form: {model['form']}")
            print(f"    R² = {model['r_squared']:.4f}")
            for pname, pval in model['parameters'].items():
                print(f"    {pname} = {pval:.6f}")
            # Predicted values at key temperatures
            print(f"    Predictions:")
            for t in [10, 20, 30, 40, 50, 60]:
                print(f"      {t:>3}°F → {model['predict'](t):>6.1f} kWh/day")

        best_name, best_model = ranked[0]
        print(f"\n  ★ Best fit: {best_model['name']} (R²={best_model['r_squared']:.4f})")

    # Base load
    if results['base_load_kwh'] is not None:
        print(f"\n--- Base Load (non-HVAC estimate, days > 55°F mean) ---")
        print(f"  ~{results['base_load_kwh']:.1f} kWh/day")

    # Temperature bins
    print(f"\n--- Energy by Temperature Range ---")
    print(f"{'Temp Range °F':<16} {'Avg kWh':>9} {'Min kWh':>9} {'Max kWh':>9} {'Days':>6}")
    print("-" * 52)
    for b in results['temperature_bins']:
        print(f"{b['bin_low']:>5.0f}–{b['bin_high']:<5.0f}"
              f"     {b['avg_kwh']:>9.1f} {b['min_kwh']:>9.1f} {b['max_kwh']:>9.1f} {b['count']:>6}")

    # Cold days (potential aux heat)
    print(f"\n--- Potential Auxiliary Heat Days (daily low ≤ 20°F) ---")
    print(f"  {results['cold_day_count']} days")
    if results['cold_days']:
        print(f"  {'Date':<12} {'Low °F':>8} {'Mean °F':>9} {'kWh':>9}")
        print("  " + "-" * 42)
        for r in sorted(results['cold_days'], key=lambda x: x['temp_min']):
            print(f"  {r['date']:<12} {r['temp_min']:>8.1f} {r['temp_mean']:>9.1f} {r['kwh']:>9.1f}")

    # Extremes
    print(f"\n--- Extremes ---")
    by_temp = sorted(merged, key=lambda r: r['temp_mean'])
    print("  5 coldest days (by mean temp):")
    for r in by_temp[:5]:
        print(f"    {r['date']}  mean={r['temp_mean']:.1f}°F  low={r['temp_min']:.1f}°F  {r['kwh']:.1f} kWh")
    print("  5 warmest days (by mean temp):")
    for r in by_temp[-5:]:
        print(f"    {r['date']}  mean={r['temp_mean']:.1f}°F  low={r['temp_min']:.1f}°F  {r['kwh']:.1f} kWh")

    print(f"\n  Total days analyzed: {results['total_days']}")


def main():
    # Load data
    print("Loading Sense energy data...")
    energy = load_all_months(DATA_DIR)
    print(f"  {len(energy)} daily records loaded")

    print("Loading weather data...")
    weather = load_weather_as_dict(DATA_DIR / 'temps_highland_md.json')
    print(f"  {len(weather)} daily records loaded")

    # Merge
    merged = merge_energy_weather(energy, weather)
    print(f"  {len(merged)} days with both energy and weather data")

    # Filter to post-install only (heat pump installed Nov 13-14, 2025)
    # Include from Nov 15 onward for clean data
    merged_post_install = [r for r in merged if r['date'] >= '2025-11-15']
    print(f"  {len(merged_post_install)} days after heat pump installation (Nov 15+)")

    # Analyze
    results = analyze_heating_performance(merged_post_install, aux_heat_threshold=20.0)

    # Report
    print_report(results, merged_post_install)

    # Save CSV
    RESULTS_DIR.mkdir(exist_ok=True)
    csv_path = RESULTS_DIR / 'energy_vs_temperature.csv'
    write_merged_csv(merged_post_install, csv_path)
    print(f"\nCSV saved to {csv_path}")

    # Also save full range (including pre-install) for reference
    csv_all = RESULTS_DIR / 'energy_vs_temperature_all.csv'
    write_merged_csv(merged, csv_all)
    print(f"Full range CSV saved to {csv_all}")

    # Save analysis parameters to data/processed/ for archival
    processed_dir = DATA_DIR / 'processed'
    processed_dir.mkdir(exist_ok=True)
    json_path = _next_fit_path(processed_dir)
    write_analysis_json(results, merged_post_install, json_path,
                        label='Baseline: pre-outdoor-unit-replacement')
    print(f"Analysis parameters saved to {json_path}")

    # Generate charts
    print("\nGenerating charts...")

    scatter_path = RESULTS_DIR / 'scatter_kwh_vs_temp.png'
    plot_scatter_with_regression(merged_post_install, results['regression'], scatter_path,
                                 models=results['models'])
    print(f"  Scatter plot: {scatter_path}")

    bins_path = RESULTS_DIR / 'temperature_bins.png'
    plot_temperature_bins(results['temperature_bins'], bins_path,
                          base_load=results['base_load_kwh'])
    print(f"  Temperature bins: {bins_path}")

    timeline_path = RESULTS_DIR / 'daily_timeline.png'
    plot_daily_timeline(merged_post_install, timeline_path)
    print(f"  Daily timeline: {timeline_path}")

    print("\nDone.")


if __name__ == '__main__':
    main()
