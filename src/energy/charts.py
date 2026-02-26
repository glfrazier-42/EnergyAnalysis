"""Generate charts for energy vs. temperature analysis using matplotlib."""

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend — no display required
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
from pathlib import Path


# Colors and styles for model curves, in a consistent order.
_MODEL_STYLES = {
    'linear':      {'color': '#2c3e50', 'linestyle': '--',      'linewidth': 1,   'alpha': 0.4},
    'exponential': {'color': '#8e44ad', 'linestyle': '-',       'linewidth': 1.8, 'alpha': 0.8},
    'power_law':   {'color': '#16a085', 'linestyle': (0,(5,2)), 'linewidth': 1.8, 'alpha': 0.8},
    'quadratic':   {'color': '#c0392b', 'linestyle': '-.',      'linewidth': 1.8, 'alpha': 0.8},
    'cubic':       {'color': '#2980b9', 'linestyle': (0,(1,2)), 'linewidth': 1.8, 'alpha': 0.8},
}


def plot_scatter_with_regression(merged, regression, output_path,
                                 models=None,
                                 title="Daily Energy Usage vs. Outdoor Temperature"):
    """Scatter plot of daily kWh vs. mean temperature with fitted curves.

    Args:
        merged: list of dicts with 'temp_mean' and 'kwh' keys
        regression: dict with 'slope', 'intercept', 'r_squared'
        output_path: path to save the PNG
        models: dict of model_name -> model_dict from fit_models()
        title: chart title
    """
    temps = [r['temp_mean'] for r in merged]
    kwhs = [r['kwh'] for r in merged]

    fig, ax = plt.subplots(figsize=(10, 6))

    # Scatter points, colored by month
    colors = []
    for r in merged:
        month = r['date'][:7]
        if month == '2025-11':
            colors.append('#2ecc71')   # green — Nov
        elif month == '2025-12':
            colors.append('#3498db')   # blue — Dec
        elif month == '2026-01':
            colors.append('#e74c3c')   # red — Jan
        else:
            colors.append('#95a5a6')   # gray — other

    ax.scatter(temps, kwhs, c=colors, alpha=0.7, edgecolors='white', linewidth=0.5, s=60)

    # Smooth x range for curves
    import numpy as np
    x_min, x_max = min(temps) - 2, max(temps) + 2
    x_curve = np.linspace(x_min, x_max, 200)

    # Linear regression
    slope = regression['slope']
    intercept = regression['intercept']
    r_sq = regression['r_squared']
    if slope is not None:
        style = _MODEL_STYLES['linear']
        y_line = [slope * x + intercept for x in [x_min, x_max]]
        ax.plot([x_min, x_max], y_line, label=f'Linear  (R²={r_sq:.3f})', **style)

    # All fitted models
    if models:
        # Sort by R² descending so the best model is listed first in legend
        for name, model in sorted(models.items(),
                                   key=lambda kv: kv[1]['r_squared'], reverse=True):
            style = _MODEL_STYLES.get(name, {'color': '#7f8c8d', 'linestyle': '-',
                                              'linewidth': 1.5, 'alpha': 0.7})
            y_pred = [model['predict'](t) for t in x_curve]
            label = f'{model["name"]}  (R²={model["r_squared"]:.3f})'
            ax.plot(x_curve, y_pred, label=label, **style)

    # Reference lines
    ax.axvline(x=20, color='#e67e22', linestyle=':', alpha=0.3, linewidth=1)
    ax.text(21, max(kwhs) * 0.95, 'Aux heat\nthreshold (20°F)',
            fontsize=8, color='#e67e22', va='top')

    ax.set_xlabel('Mean Daily Temperature (°F)', fontsize=12)
    ax.set_ylabel('Daily Energy Usage (kWh)', fontsize=12)
    ax.set_title(title, fontsize=14)
    ax.grid(True, alpha=0.3)

    # Fit legend (upper right)
    ax.legend(loc='upper right', fontsize=8)

    # Month legend (upper left)
    from matplotlib.lines import Line2D
    legend_elements = [
        Line2D([0], [0], marker='o', color='w', markerfacecolor='#2ecc71', markersize=8, label='Nov 2025'),
        Line2D([0], [0], marker='o', color='w', markerfacecolor='#3498db', markersize=8, label='Dec 2025'),
        Line2D([0], [0], marker='o', color='w', markerfacecolor='#e74c3c', markersize=8, label='Jan 2026'),
    ]
    ax2 = ax.twinx()
    ax2.set_yticks([])
    ax2.legend(handles=legend_elements, loc='upper left', fontsize=9)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_temperature_bins(bins, output_path, base_load=None,
                          title="Average Daily Energy by Temperature Range"):
    """Bar chart of average kWh per temperature bin with min/max range.

    Args:
        bins: list of dicts from compute_temperature_bins()
        output_path: path to save the PNG
        base_load: optional base load estimate to draw as reference line
        title: chart title
    """
    mids = [b['bin_mid'] for b in bins]
    avgs = [b['avg_kwh'] for b in bins]
    mins = [b['min_kwh'] for b in bins]
    maxs = [b['max_kwh'] for b in bins]
    counts = [b['count'] for b in bins]
    width = bins[0]['bin_high'] - bins[0]['bin_low'] if bins else 5

    fig, ax = plt.subplots(figsize=(10, 6))

    # Bars
    bars = ax.bar(mids, avgs, width=width * 0.8, color='#3498db', alpha=0.7,
                  edgecolor='white', linewidth=0.5)

    # Error bars showing min/max range
    err_low = [a - mn for a, mn in zip(avgs, mins)]
    err_high = [mx - a for a, mx in zip(avgs, maxs)]
    ax.errorbar(mids, avgs, yerr=[err_low, err_high], fmt='none',
                ecolor='#2c3e50', elinewidth=1, capsize=3, alpha=0.5)

    # Count labels on bars
    for bar, count in zip(bars, counts):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 5,
                f'n={count}', ha='center', va='bottom', fontsize=8, color='#7f8c8d')

    # Base load reference
    if base_load is not None:
        ax.axhline(y=base_load, color='#27ae60', linestyle='--', alpha=0.6, linewidth=1.5)
        ax.text(max(mids), base_load + 5, f'Est. base load: {base_load:.0f} kWh/day',
                ha='right', fontsize=9, color='#27ae60')

    # Aux heat threshold
    ax.axvline(x=20, color='#e67e22', linestyle=':', alpha=0.5, linewidth=1)
    ax.text(20.5, max(avgs) * 0.95, 'Aux heat\nthreshold', fontsize=8, color='#e67e22', va='top')

    # Labels
    ax.set_xlabel('Mean Daily Temperature (°F)', fontsize=12)
    ax.set_ylabel('Average Daily Energy (kWh)', fontsize=12)
    ax.set_title(title, fontsize=14)
    ax.grid(True, axis='y', alpha=0.3)

    # Format x-axis as temperature ranges
    ax.set_xticks(mids)
    ax.set_xticklabels([f'{b["bin_low"]:.0f}–{b["bin_high"]:.0f}' for b in bins],
                       fontsize=9, rotation=45)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)


def plot_daily_timeline(merged, output_path,
                        title="Daily Energy Usage Over Time"):
    """Timeline plot showing daily kWh and temperature on dual axes.

    Args:
        merged: list of dicts with 'date', 'kwh', 'temp_mean', 'temp_min'
        output_path: path to save the PNG
        title: chart title
    """
    dates = [r['date'] for r in merged]
    kwhs = [r['kwh'] for r in merged]
    temps = [r['temp_mean'] for r in merged]
    temp_mins = [r['temp_min'] for r in merged]

    fig, ax1 = plt.subplots(figsize=(14, 6))

    # Energy bars
    color_kwh = '#3498db'
    ax1.bar(range(len(dates)), kwhs, color=color_kwh, alpha=0.6, width=0.8)
    ax1.set_ylabel('Daily Energy (kWh)', fontsize=12, color=color_kwh)
    ax1.tick_params(axis='y', labelcolor=color_kwh)

    # Temperature line on secondary axis
    ax2 = ax1.twinx()
    color_temp = '#e74c3c'
    ax2.plot(range(len(dates)), temps, color=color_temp, linewidth=1.5, alpha=0.8, label='Mean temp')
    ax2.plot(range(len(dates)), temp_mins, color='#e67e22', linewidth=1, alpha=0.5,
             linestyle='--', label='Low temp')
    ax2.set_ylabel('Temperature (°F)', fontsize=12, color=color_temp)
    ax2.tick_params(axis='y', labelcolor=color_temp)
    ax2.axhline(y=20, color='#e67e22', linestyle=':', alpha=0.3)
    ax2.legend(loc='upper right', fontsize=9)

    # X-axis: show date labels every 7 days
    tick_positions = list(range(0, len(dates), 7))
    ax1.set_xticks(tick_positions)
    ax1.set_xticklabels([dates[i] for i in tick_positions], rotation=45, fontsize=8)

    ax1.set_title(title, fontsize=14)
    ax1.grid(True, axis='y', alpha=0.3)

    fig.tight_layout()
    fig.savefig(output_path, dpi=150)
    plt.close(fig)
