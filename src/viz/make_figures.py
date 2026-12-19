"""
Tahap 6 — Pembuatan 8 visualisasi hasil untuk Bab IV.

Membaca prediksi tergabung (results/evaluation/predictions_aligned.csv) dan
keempat berkas Qwen, lalu menghasilkan 8 gambar siap-cetak ke results/figures/.
Tanpa GPU. Jalankan:  python make_figures.py
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from sklearn.metrics import (f1_score, matthews_corrcoef, confusion_matrix,
                             precision_recall_fscore_support)

# ----------------------------- KONFIGURASI -----------------------------------
CLASSES = ["long_method", "god_class", "feature_envy",
           "data_class", "long_parameter_list", "non_smells"]
DET = ["SonarQube", "Qwen v3", "UniXcoder"]
COL = {"SonarQube": "#4C72B0", "Qwen v3": "#DD8452", "UniXcoder": "#55A868"}
SEED = 42
B = 5000

ALIGNED = "results/evaluation/predictions_aligned.csv"
QWEN_FILES = {  # untuk grafik progresi prompt
    "v1\nzero-shot": "results/qwen/qwen_predictions.csv",
    "v2\nCoT":       "results/qwen/qwen_cot_predictions.csv",
    "v3\nseimbang":  "results/qwen/qwen_v3_predictions.csv",
    "v4\nfew-shot":  "results/qwen/qwen_v4_predictions.csv",
}
OUT = Path("results/figures"); OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 11, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.axisbelow": True, "figure.dpi": 120})
# -----------------------------------------------------------------------------


def load():
    df = pd.read_csv(ALIGNED)
    ren = {f"pred__{d}": d for d in DET}
    df = df.rename(columns=ren)
    return df


def disp(c):  # nama kelas ringkas untuk sumbu
    return c.replace("_", "\n")


def macro(yt, yp):
    return f1_score(yt, yp, labels=CLASSES, average="macro", zero_division=0)


# ---- Gambar 1: metrik agregat ----
def fig1(df):
    yt = df["true_label"].values
    mets = ["Macro-F1", "MCC", "Akurasi"]
    vals = {d: [macro(yt, df[d]), matthews_corrcoef(yt, df[d]),
                (yt == df[d]).mean()] for d in DET}
    x = np.arange(len(mets)); w = 0.25
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, d in enumerate(DET):
        bars = ax.bar(x + (i-1)*w, vals[d], w, label=d, color=COL[d])
        for b in bars:
            ax.text(b.get_x()+b.get_width()/2, b.get_height()+0.01,
                    f"{b.get_height():.3f}", ha="center", va="bottom", fontsize=9)
    ax.set_xticks(x); ax.set_xticklabels(mets); ax.set_ylim(0, 1)
    ax.set_ylabel("Skor"); ax.set_title("Perbandingan Metrik Agregat Tiga Detektor")
    ax.legend()
    fig.tight_layout(); fig.savefig(OUT/"gbr1_metrik_agregat.png", dpi=300); plt.close(fig)


# ---- Gambar 2: F1 per kelas (bar berkelompok) ----
def fig2(df):
    yt = df["true_label"].values
    f1c = {d: [precision_recall_fscore_support(yt, df[d], labels=[c], average=None,
               zero_division=0)[2][0] for c in CLASSES] for d in DET}
    x = np.arange(len(CLASSES)); w = 0.25
    fig, ax = plt.subplots(figsize=(11, 5.5))
    for i, d in enumerate(DET):
        ax.bar(x + (i-1)*w, f1c[d], w, label=d, color=COL[d])
    ax.set_xticks(x); ax.set_xticklabels([disp(c) for c in CLASSES], fontsize=9)
    ax.set_ylim(0, 1); ax.set_ylabel("F1")
    ax.set_title("F1 per Kelas untuk Tiga Detektor")
    ax.legend()
    fig.tight_layout(); fig.savefig(OUT/"gbr2_f1_per_kelas.png", dpi=300); plt.close(fig)


# ---- Gambar 3: tiga confusion matrix ----
def fig3(df):
    yt = df["true_label"].values
    fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
    cmap = LinearSegmentedColormap.from_list("b", ["#ffffff", "#4C72B0"])
    for ax, d in zip(axes, DET):
        cm = confusion_matrix(yt, df[d], labels=CLASSES)
        cmn = cm / cm.sum(axis=1, keepdims=True)
        im = ax.imshow(cmn, cmap=cmap, vmin=0, vmax=1)
        ax.set_xticks(range(6)); ax.set_yticks(range(6))
        ax.set_xticklabels([c[:8] for c in CLASSES], rotation=45, ha="right", fontsize=8)
        ax.set_yticklabels([c[:12] for c in CLASSES], fontsize=8)
        for r in range(6):
            for c in range(6):
                ax.text(c, r, cm[r, c], ha="center", va="center", fontsize=8,
                        color="white" if cmn[r, c] > 0.5 else "black")
        ax.set_title(d); ax.set_xlabel("Prediksi")
        if d == DET[0]: ax.set_ylabel("Label asli")
        ax.grid(False)
    fig.suptitle("Matriks Kebingungan (warna = proporsi baris/recall)", y=1.02)
    fig.tight_layout(); fig.savefig(OUT/"gbr3_confusion.png", dpi=300, bbox_inches="tight"); plt.close(fig)


# ---- Gambar 4: bootstrap Macro-F1 + CI ----
def fig4(df):
    yt = df["true_label"].values
    rng = np.random.default_rng(SEED); n = len(df)
    idx = rng.integers(0, n, size=(B, n))
    preds = {d: df[d].values for d in DET}
    boot = {d: np.array([macro(yt[ix], preds[d][ix]) for ix in idx]) for d in DET}
    fig, ax = plt.subplots(figsize=(8, 5))
    for i, d in enumerate(DET):
        lo, hi = np.percentile(boot[d], [2.5, 97.5]); mn = boot[d].mean()
        parts = ax.violinplot(boot[d], positions=[i], widths=0.7, showmeans=False,
                              showextrema=False)
        for pc in parts["bodies"]:
            pc.set_facecolor(COL[d]); pc.set_alpha(0.35)
        ax.errorbar(i, mn, yerr=[[mn-lo], [hi-mn]], fmt="o", color=COL[d],
                    capsize=6, lw=2, ms=8)
        ax.text(i, hi+0.012, f"{mn:.3f}\n[{lo:.3f}, {hi:.3f}]", ha="center", fontsize=9)
    ax.set_xticks(range(len(DET))); ax.set_xticklabels(DET)
    ax.set_ylabel("Macro-F1"); ax.set_ylim(0.25, 0.92)
    ax.set_title("Macro-F1 dengan Selang Kepercayaan Bootstrap 95%\n(selang tidak tumpang-tindih = berbeda nyata)")
    fig.tight_layout(); fig.savefig(OUT/"gbr4_bootstrap_ci.png", dpi=300); plt.close(fig)


# ---- Gambar 5: per bahasa ----
def fig5(df):
    langs = ["java", "python"]; lab = {"java": "Java", "python": "Python"}
    x = np.arange(len(DET)); w = 0.35
    fig, ax = plt.subplots(figsize=(8, 5))
    hatch = {"java": "", "python": "//"}
    for j, lg in enumerate(langs):
        vals = []
        for d in DET:
            sub = df[df.language == lg]
            vals.append(macro(sub["true_label"].values, sub[d].values))
        bars = ax.bar(x + (j-0.5)*w, vals, w, label=lab[lg],
                      color=[COL[d] for d in DET], alpha=0.6 if j else 1.0,
                      hatch=hatch[lg], edgecolor="white")
        for b, v in zip(bars, vals):
            ax.text(b.get_x()+b.get_width()/2, v+0.01, f"{v:.3f}",
                    ha="center", va="bottom", fontsize=8)
    ax.set_xticks(x); ax.set_xticklabels(DET); ax.set_ylim(0, 1)
    ax.set_ylabel("Macro-F1"); ax.set_title("Macro-F1 per Bahasa (Java vs Python)")
    ax.legend(title="Bahasa")
    fig.tight_layout(); fig.savefig(OUT/"gbr5_per_bahasa.png", dpi=300); plt.close(fig)


# ---- Gambar 6: progresi prompt Qwen ----
def fig6():
    names, vals = [], []
    for nm, fn in QWEN_FILES.items():
        d = pd.read_csv(fn)
        names.append(nm)
        vals.append(macro(d["true_label"].values, d["qwen_pred"].values))
    best = int(np.argmax(vals))
    fig, ax = plt.subplots(figsize=(8.5, 5))
    cols = ["#bbbbbb"]*len(vals); cols[best] = "#DD8452"
    bars = ax.bar(range(len(vals)), vals, color=cols, width=0.6)
    ax.plot(range(len(vals)), vals, "o-", color="#333333", lw=1.5, ms=6, alpha=0.7)
    for i, v in enumerate(vals):
        ax.text(i, v+0.012, f"{v:.3f}", ha="center", fontsize=10,
                fontweight="bold" if i == best else "normal")
    ax.set_xticks(range(len(names))); ax.set_xticklabels(names)
    ax.set_ylim(0, 0.65); ax.set_ylabel("Macro-F1")
    ax.set_title("Pengaruh Rancangan Prompt terhadap Macro-F1 (Qwen2.5-Coder)\nv3 seimbang = terbaik; few-shot tidak lebih baik dari zero-shot (tidak signifikan)")
    fig.tight_layout(); fig.savefig(OUT/"gbr6_progresi_prompt.png", dpi=300); plt.close(fig)


# ---- Gambar 7: heatmap F1 per kelas ----
def fig7(df):
    yt = df["true_label"].values
    M = np.array([[precision_recall_fscore_support(yt, df[d], labels=[c], average=None,
                   zero_division=0)[2][0] for c in CLASSES] for d in DET])
    cmap = LinearSegmentedColormap.from_list("g", ["#fff5eb", "#d94801", "#7f2704"])
    fig, ax = plt.subplots(figsize=(10, 3.6))
    im = ax.imshow(M, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(6)); ax.set_xticklabels([disp(c) for c in CLASSES], fontsize=9)
    ax.set_yticks(range(len(DET))); ax.set_yticklabels(DET)
    for r in range(len(DET)):
        for c in range(6):
            ax.text(c, r, f"{M[r,c]:.2f}", ha="center", va="center", fontsize=9,
                    color="white" if M[r, c] > 0.55 else "black")
    ax.set_title("Peta F1 per Kelas (semakin gelap = semakin baik)")
    ax.grid(False); fig.colorbar(im, ax=ax, fraction=0.025, pad=0.02, label="F1")
    fig.tight_layout(); fig.savefig(OUT/"gbr7_heatmap_f1.png", dpi=300); plt.close(fig)


# ---- Gambar 8: ketidaksepakatan McNemar ----
def fig8(df):
    yt = df["true_label"].values
    corr = {d: (df[d].values == yt).astype(int) for d in DET}
    pairs = [("SonarQube", "Qwen v3"), ("SonarQube", "UniXcoder"), ("Qwen v3", "UniXcoder")]
    fig, ax = plt.subplots(figsize=(9, 5))
    yps = np.arange(len(pairs))
    for i, (a, bn) in enumerate(pairs):
        b = int(((corr[a] == 1) & (corr[bn] == 0)).sum())   # hanya a benar
        c = int(((corr[a] == 0) & (corr[bn] == 1)).sum())   # hanya bn benar
        ax.barh(i, -b, color=COL[a], height=0.6)
        ax.barh(i,  c, color=COL[bn], height=0.6)
        ax.text(-b-3, i, f"{b}", va="center", ha="right", fontsize=10)
        ax.text(c+3, i, f"{c}", va="center", ha="left", fontsize=10)
        ax.text(0, i+0.34, f"← hanya {a} benar    |    hanya {bn} benar →",
                ha="center", fontsize=8, color="#555")
    ax.axvline(0, color="black", lw=1)
    ax.set_yticks(yps); ax.set_yticklabels([f"{a}\nvs {bn}" for a, bn in pairs])
    ax.set_xlabel("Jumlah sampel (ketidaksepakatan)")
    ax.set_title("Ketidaksepakatan Berpasangan McNemar\n(ketimpangan besar → perbedaan signifikan)")
    ax.set_xlim(-220, 220)
    fig.tight_layout(); fig.savefig(OUT/"gbr8_mcnemar.png", dpi=300); plt.close(fig)


def main():
    df = load()
    fig1(df); fig2(df); fig3(df); fig4(df); fig5(df); fig6(); fig7(df); fig8(df)
    print("8 gambar tersimpan di", OUT)


if __name__ == "__main__":
    main()
