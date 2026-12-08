"""Render descriptive closure tables/figures from saved artifacts; NO inference.

Create-only output. Known-case AI references must never be described as fresh gold.
Usage: python scripts/final_closure_figures.py --output docs/figures/final-closure-20261205-01
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT) or out.exists():
        raise ValueError('NEW_REPOSITORY_OUTPUT_REQUIRED')
    known_path = ROOT / 'experiments/v6-dev-results-20261205-01.json'
    fresh_path = ROOT / 'experiments/final-closure-results-20261205-01.json'
    known = json.loads(known_path.read_bytes())
    current = json.loads(fresh_path.read_bytes())
    assert known['ops']['n'] == 48 and known['ops']['actual_human_judgments'] == 0
    assert current['fresh_evaluation']['status'] == 'NOT_RUN'
    assert current['final_selection']['selected_candidate'] is None
    metrics = known['ops']['metrics']
    arms = ['frozen-v5', 'nli-compact', 'adapter-compact', 'rules-compact',
        'full-compact', 'nli-structured', 'rules-structured', 'full-structured']
    rows = []
    for arm in arms:
        m = metrics[arm]
        rows.append({'arm': arm, 'AI_Macro_F1': m['macro_f1'],
            'N': m['n'], 'reference': 'EXPOSED_NONATOMIC_PARENT_AI_NOT_GOLD',
            'per_class': m['per_class'], 'confusion_matrix': m['confusion_matrix']})
    out.mkdir(parents=True, exist_ok=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 10, 'svg.fonttype': 'none'})
    fig, ax = plt.subplots(figsize=(10, 4.8), layout='constrained')
    bars = ax.barh([r['arm'] for r in rows], [r['AI_Macro_F1'] for r in rows], color='#376c8a')
    ax.bar_label(bars, fmt='%.6f', padding=4, fontsize=9)
    ax.set_xlim(0, 1.14)
    ax.invert_yaxis()
    ax.set_xlabel('Descriptive Macro-F1 against AI references')
    ax.set_title('Known-case regression only: 48 exposed parent claims, no human gold')
    ax.text(.99, .02, 'Not fresh evaluation or model selection', transform=ax.transAxes,
        ha='right', color='#8b271f', fontsize=9)
    for ext in ('svg', 'png'):
        fig.savefig(out / f'known-case-ablation.{ext}', dpi=160)
    plt.close(fig)
    stages = ['generation', 'model_load', 'verification', 'repair_and_reverification']
    labels = ['Compact cold', 'Compact cache-warm\nextracted RC', 'Structured cache-warm\nextracted RC']
    fig, ax = plt.subplots(figsize=(9.2, 4.8), layout='constrained')
    bottom = [0.0] * 3
    for stage in stages:
        values = [r['summary']['stage_seconds'][stage] for r in current['runs']]
        ax.bar(labels, values, bottom=bottom, label=stage.replace('_', ' '))
        bottom = [a+b for a, b in zip(bottom, values)]
    for i, run in enumerate(current['runs']):
        ax.text(i, bottom[i] + 1, f"{run['summary']['total_seconds']:.2f}s", ha='center')
    ax.set_ylim(0, max(bottom) * 1.2)
    ax.set_ylabel('Observed stage seconds')
    ax.set_title('Actual Qwen + ModernBERT synthetic smoke; one observation per condition')
    ax.legend(loc='upper right', fontsize=8)
    fig.text(.5, -.01, 'Cache-warm is not resident-model warm; no p95 or quality inference.', ha='center', fontsize=9)
    for ext in ('svg', 'png'):
        fig.savefig(out / f'actual-stage-latency.{ext}', dpi=160, bbox_inches='tight')
    plt.close(fig)
    with (out / 'tables.json').open('x', encoding='utf-8') as stream:
        json.dump({'known_case_ablation': rows,
            'actual_smoke': current['runs'], 'formal_metrics': None}, stream, indent=2)
    def sha(path):
        return hashlib.sha256(path.read_bytes()).hexdigest()
    with (out / 'manifest.json').open('x', encoding='utf-8') as stream:
        json.dump({'source_artifacts': {str(p.relative_to(ROOT)): sha(p)
            for p in (known_path, fresh_path)}, 'script_sha256': sha(Path(__file__)),
            'files_sha256': {p.name: sha(p) for p in out.iterdir()
                if p.is_file() and p.name != 'manifest.json'}}, stream, indent=2)
    print(json.dumps({'status': 'PASS_DESCRIPTIVE_FIGURES_NOT_INFERENCE', 'tables': len(rows)}))


if __name__ == '__main__':
    main()
