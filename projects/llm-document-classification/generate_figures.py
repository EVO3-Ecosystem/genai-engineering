"""Regenerate figures/ from data/processed/cleaned_documents.parquet and reports/metrics.json."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parent
FIG = ROOT / "figures"


def main() -> None:
    FIG.mkdir(exist_ok=True)
    df = pd.read_parquet(ROOT / "data" / "processed" / "cleaned_documents.parquet")
    metrics = json.loads((ROOT / "reports" / "metrics.json").read_text())
    fetched = metrics["fetched_at_utc"]

    counts = df["label"].value_counts().sort_index()
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(counts.index, counts.values, color="#3b6ea5")
    for i, v in enumerate(counts.values):
        ax.text(v + 1, i, str(v), va="center")
    ax.set_title(f"Documents per label (n={len(df)}, fetched {fetched})")
    ax.set_xlabel("Documents")
    fig.tight_layout()
    fig.savefig(FIG / "class_distribution.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 6))
    for src, g in df.groupby("source"):
        ax.hist(g["text"].str.len(), bins=40, alpha=0.6, label=f"{src} (median {int(g['text'].str.len().median())})")
    ax.set_title("Document length by source")
    ax.set_xlabel("Characters")
    ax.set_ylabel("Documents")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "document_length_distribution.png", dpi=150)
    plt.close(fig)

    names = list(metrics["models"])
    x = np.arange(len(names))
    fig, ax = plt.subplots(figsize=(8, 5))
    for off, key in ((-0.2, "accuracy"), (0.2, "macro_f1")):
        vals = [metrics["models"][n][key] for n in names]
        ax.bar(x + off, vals, 0.4, label=key.replace("_", " "))
        for xi, v in zip(x + off, vals):
            ax.text(xi, v + 0.01, f"{v:.3f}", ha="center")
    ax.set_xticks(x)
    ax.set_xticklabels(names)
    ax.set_ylim(0, 1.1)
    ax.set_title(f"Held-out performance (n_test={metrics['n_test']})")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "model_comparison.png", dpi=150)
    plt.close(fig)

    for name in names:
        m = metrics["models"][name]
        cm = np.array(m["confusion_matrix"])
        fig, ax = plt.subplots(figsize=(9, 8))
        ax.imshow(cm, cmap="Blues")
        ax.set_xticks(range(len(m["labels"])))
        ax.set_yticks(range(len(m["labels"])))
        ax.set_xticklabels(m["labels"], rotation=60, ha="right", fontsize=8)
        ax.set_yticklabels(m["labels"], fontsize=8)
        for i in range(cm.shape[0]):
            for j in range(cm.shape[1]):
                ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=7)
        ax.set_xlabel("Predicted")
        ax.set_ylabel("True")
        ax.set_title(f"Confusion matrix: {name} (accuracy {m['accuracy']:.3f})")
        fig.tight_layout()
        fig.savefig(FIG / f"confusion_matrix_{name}.png", dpi=150)
        plt.close(fig)

    labels = metrics["models"][names[0]]["labels"]
    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(10, 7))
    for k, n in enumerate(names):
        ax.barh(y + (k - 0.5) * 0.4, [metrics["models"][n]["per_class_f1"][l] for l in labels], 0.4, label=n)
    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("F1")
    ax.set_title("Per-class F1 on held-out split")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIG / "per_class_f1.png", dpi=150)
    plt.close(fig)
    print(f"wrote {len(list(FIG.glob('*.png')))} figures to {FIG}")


if __name__ == "__main__":
    main()
