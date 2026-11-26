"""Draw the saved holdout predictions and errors."""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd


def main():
    root = Path('results')
    forecasts = pd.read_csv(root / 'forecasts.csv', index_col=0, parse_dates=True)
    metrics = pd.read_csv(root / 'metrics.csv').set_index('model')
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False,
                         'axes.edgecolor': '#c9d4dd', 'text.color': '#172e42',
                         'axes.labelcolor': '#172e42', 'svg.fonttype': 'none'})
    fig, (series, bars) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={'width_ratios': [2.1, 1]})
    fig.patch.set_facecolor('#f8fafc')
    for ax in (series, bars):
        ax.set_facecolor('#f8fafc')
        ax.grid(axis='y', color='#e2e8ed', linewidth=0.7)
        ax.set_axisbelow(True)
    series.plot(forecasts.index, forecasts['actual'], color='#a4b6c4', lw=0.9, label='Realised')
    series.plot(forecasts.index, forecasts['Random forest + VIX'], color='#177f79', lw=1.2, label='Forest + VIX')
    series.set(title='Five-session SPY volatility', ylabel='Annualised volatility points')
    series.legend(frameon=False, loc='upper left')
    selected = metrics.loc[['Random forest + VIX', 'Random forest', 'GARCH(1,1)'], 'RMSE']
    rects = bars.bar(['Forest\n+ VIX', 'Forest', 'GARCH'], selected, color=['#177f79', '#526e86', '#a4b6c4'], width=.6)
    bars.bar_label(rects, fmt='%.2f', padding=5)
    bars.set(title='Holdout RMSE', ylim=(0, 9.5))
    fig.suptitle('747 forecasts · 2023–2025', x=.07, ha='left', fontsize=16, fontweight='bold')
    fig.text(.07, .03, 'VIX ablation: the paired block-bootstrap interval includes zero.', color='#526779')
    fig.subplots_adjust(left=.07, right=.98, top=.82, bottom=.21, wspace=.27)
    fig.savefig(root / 'forecast_summary.svg', metadata={'Date': None})
    plt.close(fig)


if __name__ == '__main__':
    main()
