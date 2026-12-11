"""
Quality control (QC) helpers for the GSE28521 expression data.

The usual order of use (see notebooks/02_qc_normalisation.ipynb):
    1. build_expression_matrix()     -> probes x samples table of expression values
    2. filter_low_expression()       -> drop probes that are not really expressed
    3. collapse_probes_to_genes()    -> one row per gene instead of one per probe
    4. infer_sex()                   -> sex from Y-chromosome genes (not recorded in GEO)
    5. flag_outliers()               -> samples that look unlike the others
    6. compare_covariates()          -> are autism and control groups balanced?
"""

import numpy as np
import pandas as pd
from scipy import stats

# Genes on the Y chromosome: expressed in males, (almost) absent in females.
Y_GENES = ["RPS4Y1", "EIF1AY", "NLGN4Y", "UTY", "DDX3Y", "KDM5D", "USP9Y"]


def build_expression_matrix(gse, sample_ids):
    """
    Return a table with one row per probe and one column per sample.

    Each GEO sample (GSM) stores its values in a small table with columns
    ID_REF (the probe ID) and VALUE (the expression value). We line these up side by side.
    """
    columns = {}
    for sample_id in sample_ids:
        sample_table = gse.gsms[sample_id].table
        # Use the probe ID as the row label, so pandas lines up the same probe across samples
        columns[sample_id] = sample_table.set_index("ID_REF")["VALUE"]

    expr = pd.DataFrame(columns)
    expr.index.name = "probe_id"
    return expr


def filter_low_expression(expr, threshold, min_fraction=0.5):
    """
    Keep probes whose value is above `threshold` in at least `min_fraction` of the samples.

    Why "in at least half the samples"? A gene that is switched on only in one group
    (e.g. only in autism) would still pass, because each group is about half the samples.
    """
    # True/False table: is this probe above the threshold in this sample?
    above = expr > threshold
    # Fraction of samples where the probe is above the threshold
    fraction_above = above.mean(axis=1)
    keep = fraction_above >= min_fraction
    return expr[keep]


def collapse_probes_to_genes(expr, probe_to_symbol):
    """
    Turn a probe-level table into a gene-level table (one row per gene symbol).

    Some genes are measured by several probes. For each gene we keep the single probe
    with the highest average expression, because a stronger signal is further above the
    background noise and so is measured more reliably.

    probe_to_symbol: a pandas Series, index = probe ID, value = gene symbol.
    Returns (gene_expr, chosen_probes):
        gene_expr     -> genes x samples table
        chosen_probes -> Series saying which probe was kept for each gene
    """
    # Attach the gene symbol to each probe and drop probes without one
    symbols = probe_to_symbol.reindex(expr.index)
    has_symbol = symbols.notna() & (symbols.astype(str).str.strip() != "")
    expr = expr[has_symbol]
    symbols = symbols[has_symbol]

    # For each gene, find the probe with the highest mean expression
    probe_means = expr.mean(axis=1)
    best_probe = probe_means.groupby(symbols).idxmax()   # gene symbol -> probe ID

    # Keep only those probes and relabel the rows with the gene symbol
    gene_expr = expr.loc[best_probe.values]
    gene_expr.index = best_probe.index
    gene_expr.index.name = "gene"
    return gene_expr, best_probe


def infer_sex(gene_expr, y_genes=Y_GENES):
    """
    Guess each sample's biological sex from Y-chromosome gene expression.

    We average the Y genes that are present in the data. Males have a clearly higher
    average than females, so the values form two groups. We split them at the midpoint
    between the lowest and the highest sample.

    Returns (sex, y_score): two Series indexed by sample.
    """
    present = [g for g in y_genes if g in gene_expr.index]
    if not present:
        raise ValueError("None of the Y-chromosome genes are in the data.")

    y_score = gene_expr.loc[present].mean(axis=0)
    cutoff = (y_score.min() + y_score.max()) / 2
    sex = pd.Series(np.where(y_score > cutoff, "male", "female"), index=y_score.index)
    return sex, y_score


def flag_outliers(expr, n_mads=3):
    """
    Flag samples whose average correlation with all other samples is unusually low.

    Steps:
      1. Correlate every sample with every other sample (Pearson, across genes).
      2. For each sample, take the mean correlation with the others.
      3. Flag samples more than `n_mads` median absolute deviations (MADs) below the median.
         The median and MAD are used instead of mean and SD because a single outlier
         cannot pull them much.

    Returns a DataFrame with the mean correlation, the robust z-score and a flag per sample.
    """
    corr = expr.corr()                                     # samples x samples
    n = corr.shape[0]
    # Mean correlation with OTHER samples (remove the 1.0 on the diagonal)
    mean_corr = (corr.sum(axis=1) - 1) / (n - 1)

    median = mean_corr.median()
    mad = (mean_corr - median).abs().median()
    # 1.4826 makes the MAD comparable to a standard deviation for normal data
    robust_z = (mean_corr - median) / (1.4826 * mad)

    return pd.DataFrame({
        "mean_correlation": mean_corr,
        "robust_z": robust_z,
        "possible_outlier": robust_z < -n_mads,
    })


def compare_covariates(metadata, group_col, numeric_cols, categorical_cols):
    """
    Compare covariates between the two groups in `group_col` (e.g. autism vs control).

    - Numeric covariates (age, RIN, PMI): Welch's t-test (does not assume equal variances).
    - Categorical covariates (sex): Fisher's exact test for a 2x2 table, otherwise chi-square.
      Fisher's test is used for 2x2 because chi-square is unreliable with small counts.
    Covariates with no data are listed as "not available" instead of being tested.
    """
    groups = sorted(metadata[group_col].dropna().unique())
    if len(groups) != 2:
        raise ValueError(f"Expected 2 groups in {group_col}, found {groups}")
    g1, g2 = groups

    rows = []
    for col in numeric_cols:
        values = pd.to_numeric(metadata[col], errors="coerce")
        a = values[metadata[group_col] == g1].dropna()
        b = values[metadata[group_col] == g2].dropna()
        if len(a) < 2 or len(b) < 2:
            rows.append({"covariate": col, "test": "not available", g1: "-", g2: "-", "p_value": np.nan})
            continue
        result = stats.ttest_ind(a, b, equal_var=False)
        rows.append({"covariate": col, "test": "Welch t-test",
                     g1: f"{a.mean():.1f} ± {a.std():.1f}", g2: f"{b.mean():.1f} ± {b.std():.1f}",
                     "p_value": result.pvalue})

    for col in categorical_cols:
        if metadata[col].isna().all():
            rows.append({"covariate": col, "test": "not available", g1: "-", g2: "-", "p_value": np.nan})
            continue
        table = pd.crosstab(metadata[col], metadata[group_col])
        if table.shape == (2, 2):
            test_name, p = "Fisher exact", stats.fisher_exact(table.values).pvalue
        else:
            test_name, p = "chi-square", stats.chi2_contingency(table.values).pvalue
        # Show the counts in each group, e.g. "female 2, male 14"
        describe = lambda g: ", ".join(f"{level} {table.loc[level, g]}" for level in table.index)
        rows.append({"covariate": col, "test": test_name, g1: describe(g1), g2: describe(g2), "p_value": p})

    return pd.DataFrame(rows)
