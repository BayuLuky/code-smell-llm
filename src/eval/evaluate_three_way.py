"""
Tahap 5 — Evaluasi tiga-arah & uji signifikansi statistik.

Membandingkan SonarQube vs Qwen (v3) vs UniXcoder pada 463 sampel yang sama.
Menghasilkan: metrik agregat, F1 per kelas, pecahan per bahasa, lalu uji
signifikansi (Cochran's Q -> McNemar berpasangan + Bonferroni + bootstrap CI).

Tidak membutuhkan GPU. Jalankan:
    python evaluate_three_way.py

Sesuaikan jalur ketiga berkas prediksi di bagian KONFIGURASI bila perlu.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import (f1_score, matthews_corrcoef,
                             precision_recall_fscore_support, confusion_matrix)
from statsmodels.stats.contingency_tables import cochrans_q, mcnemar

# ----------------------------- KONFIGURASI -----------------------------------
CLASSES = ["long_method", "god_class", "feature_envy",
           "data_class", "long_parameter_list", "non_smells"]
SEED = 42
N_BOOTSTRAP = 5000

# (nama_detektor, jalur_csv, kolom_prediksi)
SOURCES = [
    ("SonarQube", "results/sonar/sonar_predictions.csv",        "sonar_pred"),
    ("Qwen v3",   "results/qwen/qwen_v3_predictions.csv",       "qwen_pred"),
    ("UniXcoder", "results/unixcoder/unixcoder_predictions.csv", "unix_pred"),
]
# -----------------------------------------------------------------------------


def muat_dan_selaraskan(sources):
    """Gabungkan ketiga berkas berdasarkan id; verifikasi keselarasan."""
    base = None
    pred_cols = {}
    for nm, path, col in sources:
        d = pd.read_csv(path)
        d["id"] = d["id"].astype(str)
        keep = d[["id", "true_label", col]].rename(columns={col: f"pred__{nm}"})
        if base is None:
            base = d[["id", "language", "true_label"]].copy()
        base = base.merge(keep[["id", f"pred__{nm}"]], on="id", how="inner")
        pred_cols[nm] = f"pred__{nm}"
        # cek konsistensi true_label
        cek = base.merge(d[["id", "true_label"]], on="id", suffixes=("", "_x"))
        if (cek["true_label"] != cek["true_label_x"]).any():
            sys.exit(f"GALAT: true_label tidak konsisten pada {nm}.")
    base = base.sort_values("id").reset_index(drop=True)
    return base, pred_cols


def metrik_agregat(df, pred_cols):
    yt = df["true_label"].values
    print("=" * 64); print("METRIK AGREGAT"); print("=" * 64)
    print(f"{'Detektor':<12}{'Akurasi':>9}{'Macro-F1':>10}{'Weighted-F1':>13}{'MCC':>8}")
    for nm, col in pred_cols.items():
        yp = df[col].values
        print(f"{nm:<12}{(yt==yp).mean():>9.3f}"
              f"{f1_score(yt,yp,labels=CLASSES,average='macro',zero_division=0):>10.3f}"
              f"{f1_score(yt,yp,labels=CLASSES,average='weighted',zero_division=0):>13.3f}"
              f"{matthews_corrcoef(yt,yp):>8.3f}")


def f1_per_kelas(df, pred_cols):
    yt = df["true_label"].values
    print("\n" + "=" * 64); print("F1 PER KELAS"); print("=" * 64)
    print(f"{'Kelas':<22}" + "".join(f"{nm:>12}" for nm in pred_cols))
    for c in CLASSES:
        line = f"{c:<22}"
        for nm, col in pred_cols.items():
            _, _, f1c, _ = precision_recall_fscore_support(
                yt, df[col].values, labels=[c], average=None, zero_division=0)
            line += f"{f1c[0]:>12.3f}"
        print(line)


def per_bahasa(df, pred_cols):
    print("\n" + "=" * 64); print("PECAHAN PER BAHASA (Macro-F1)"); print("=" * 64)
    print(f"{'Detektor':<12}{'Java':>10}{'Python':>10}")
    for nm, col in pred_cols.items():
        line = f"{nm:<12}"
        for lang in ["java", "python"]:
            sub = df[df.language == lang]
            line += f"{f1_score(sub.true_label,sub[col],labels=CLASSES,average='macro',zero_division=0):>10.3f}"
        print(line)


def confusion_matrices(df, pred_cols):
    yt = df["true_label"].values
    print("\n" + "=" * 64); print("MATRIKS KEBINGUNGAN (baris=asli, kolom=prediksi)"); print("=" * 64)
    for nm, col in pred_cols.items():
        cm = pd.DataFrame(confusion_matrix(yt, df[col].values, labels=CLASSES),
                          index=CLASSES, columns=CLASSES)
        print(f"\n--- {nm} ---"); print(cm.to_string())


def uji_signifikansi(df, pred_cols):
    yt = df["true_label"].values
    correct = {nm: (df[col].values == yt).astype(int) for nm, col in pred_cols.items()}
    names = list(pred_cols.keys())

    print("\n" + "=" * 64); print("1) COCHRAN'S Q (uji payung)"); print("=" * 64)
    M = np.column_stack([correct[nm] for nm in names])
    res = cochrans_q(M)
    print(f"Q = {res.statistic:.3f} | df = {len(names)-1} | p = {res.pvalue:.2e}")
    print("->", "berbeda bermakna (p<0,05)" if res.pvalue < 0.05 else "tidak berbeda bermakna")

    print("\n" + "=" * 64); print("2) McNEMAR BERPASANGAN + BONFERRONI"); print("=" * 64)
    pairs = [(names[i], names[j]) for i in range(len(names)) for j in range(i+1, len(names))]
    alpha_adj = 0.05 / len(pairs)
    print(f"Ambang Bonferroni: 0,05 / {len(pairs)} = {alpha_adj:.4f}\n")
    print(f"{'Perbandingan':<26}{'b':>5}{'c':>5}{'p-value':>12}  signifikan?")
    for a, bn in pairs:
        ca, cb = correct[a], correct[bn]
        n_b = int(((ca == 1) & (cb == 0)).sum())
        n_c = int(((ca == 0) & (cb == 1)).sum())
        tbl = [[int(((ca == 1) & (cb == 1)).sum()), n_b],
               [n_c, int(((ca == 0) & (cb == 0)).sum())]]
        r = mcnemar(tbl, exact=(n_b + n_c) < 25, correction=True)
        print(f"{a+' vs '+bn:<26}{n_b:>5}{n_c:>5}{r.pvalue:>12.2e}  "
              f"{'YA' if r.pvalue<alpha_adj else 'tidak'}")

    print("\n" + "=" * 64); print(f"3) BOOTSTRAP 95% CI Macro-F1 (B={N_BOOTSTRAP})"); print("=" * 64)
    rng = np.random.default_rng(SEED)
    n = len(df); idxs = rng.integers(0, n, size=(N_BOOTSTRAP, n))
    preds = {nm: df[col].values for nm, col in pred_cols.items()}
    boot = {nm: np.empty(N_BOOTSTRAP) for nm in names}
    for b in range(N_BOOTSTRAP):
        ix = idxs[b]; yts = yt[ix]
        for nm in names:
            boot[nm][b] = f1_score(yts, preds[nm][ix], labels=CLASSES,
                                   average="macro", zero_division=0)
    print(f"{'Detektor':<12}{'Macro-F1':>10}{'95% CI':>22}")
    for nm in names:
        lo, hi = np.percentile(boot[nm], [2.5, 97.5])
        print(f"{nm:<12}{boot[nm].mean():>10.3f}   [{lo:.3f}, {hi:.3f}]")
    print("\nSelisih Macro-F1 (CI tak melewati 0 = beda nyata):")
    for a, bn in pairs:
        d = boot[bn] - boot[a]
        lo, hi = np.percentile(d, [2.5, 97.5])
        print(f"  {bn} - {a:<12}: {d.mean():>+7.3f}  CI [{lo:+.3f}, {hi:+.3f}]  "
              f"beda nyata: {'YA' if (lo>0 or hi<0) else 'tidak'}")


def main():
    df, pred_cols = muat_dan_selaraskan(SOURCES)
    print(f"Sampel selaras: {len(df)}\n")
    metrik_agregat(df, pred_cols)
    f1_per_kelas(df, pred_cols)
    per_bahasa(df, pred_cols)
    confusion_matrices(df, pred_cols)
    uji_signifikansi(df, pred_cols)
    out = Path("results/evaluation"); out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "predictions_aligned.csv", index=False)
    print(f"\n[tersimpan: {out/'predictions_aligned.csv'}]")


if __name__ == "__main__":
    main()
