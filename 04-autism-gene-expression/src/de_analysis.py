"""
Differential expression (DE) analysis: find genes whose expression differs
between autism and control brain samples.

Two methods, used in notebooks/03_differential_expression.ipynb:
    welch_ttest_de()   -> simple per-gene t-test (no covariates)
    linear_model_de()  -> per-gene linear regression: expression ~ diagnosis + covariates

Both return one row per gene with:
    log2FC  : autism mean minus control mean (on the log2 scale)
    p_value : chance of a difference at least this large if there were no real difference
    fdr     : p-value adjusted for testing thousands of genes (Benjamini-Hochberg)
"""

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats
from statsmodels.stats.multitest import multipletests


def bh_fdr(p_values):
    """Benjamini-Hochberg adjustment: turns p-values into FDR values (q-values)."""
    p_values = np.asarray(p_values)
    fdr = np.full(p_values.shape, np.nan)
    ok = ~np.isnan(p_values)                    # ignore genes that could not be tested
    fdr[ok] = multipletests(p_values[ok], method="fdr_bh")[1]
    return fdr


def welch_ttest_de(expr, groups, case="autism", control="control"):
    """
    Per-gene Welch t-test between two groups.

    expr   : genes x samples table (log2 expression)
    groups : Series, index = sample ID, value = group label (e.g. "autism" / "control")

    Welch's t-test does not assume the two groups have the same variance,
    which is safer than the classic t-test when one group is more variable.
    """
    groups = groups.reindex(expr.columns)
    case_expr = expr.loc[:, groups == case]
    control_expr = expr.loc[:, groups == control]

    # On the log2 scale, a difference of means IS the log2 fold change:
    # log2(A) - log2(B) = log2(A / B)
    log2fc = case_expr.mean(axis=1) - control_expr.mean(axis=1)

    # axis=1 runs one t-test per row (gene) in a single call
    result = stats.ttest_ind(case_expr, control_expr, axis=1, equal_var=False)

    out = pd.DataFrame({
        "log2FC": log2fc,
        "t_stat": result.statistic,
        "p_value": result.pvalue,
    }, index=expr.index)
    out["fdr"] = bh_fdr(out["p_value"])
    return out.sort_values("p_value")


def linear_model_de(expr, metadata, covariates, group_col="diagnosis", case="autism"):
    """
    Per-gene ordinary least squares (OLS) regression:

        expression = intercept + b_diagnosis * is_autism + b_cov1 * cov1 + ... + error

    b_diagnosis is the autism-vs-control difference AFTER accounting for the covariates,
    so it is a log2 fold change "adjusted" for e.g. sex.

    expr       : genes x samples table
    metadata   : table indexed by sample ID, with `group_col` and the covariate columns
    covariates : list of column names, e.g. ["sex_inferred"]. Text columns become 0/1
                 dummy variables; number columns are used as they are.
    """
    meta = metadata.reindex(expr.columns)[[group_col] + list(covariates)]

    # Samples with a missing covariate cannot be used in the model
    meta = meta.dropna()
    expr = expr[meta.index]

    # Build the design matrix X (the same for every gene):
    #   is_autism = 1 for autism, 0 for control
    X = pd.DataFrame({"is_autism": (meta[group_col] == case).astype(float)}, index=meta.index)
    for cov in covariates:
        if pd.api.types.is_numeric_dtype(meta[cov]):
            X[cov] = meta[cov].astype(float)
        else:
            # e.g. sex -> one column "sex_inferred_male" (1 = male, 0 = female)
            dummies = pd.get_dummies(meta[cov], prefix=cov, drop_first=True, dtype=float)
            X = X.join(dummies)
    X = sm.add_constant(X)          # adds the intercept column

    # Fit one regression per gene and keep the diagnosis results
    rows = []
    for gene, y in expr.iterrows():
        fit = sm.OLS(y.values, X.values).fit()
        i = list(X.columns).index("is_autism")
        rows.append((gene, fit.params[i], fit.tvalues[i], fit.pvalues[i]))

    out = pd.DataFrame(rows, columns=["gene", "log2FC", "t_stat", "p_value"]).set_index("gene")
    out["fdr"] = bh_fdr(out["p_value"])
    out.attrs["design_columns"] = list(X.columns)    # remember which terms were in the model
    out.attrs["n_samples"] = len(X)
    return out.sort_values("p_value")
