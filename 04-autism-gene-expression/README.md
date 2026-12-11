# Autism Brain Gene Expression Analysis

A re-analysis of a public microarray dataset of post-mortem brain tissue, looking for genes and pathways that are expressed differently in autism compared with control donors.

**Headline:** in frontal cortex (16 autism vs 16 control), the analysis finds a **modest but non-random** autism-related expression signal (permutation p = 0.033). The clearest pattern is **higher immune and stress-response pathway activity in autism**, in line with the original study. Only **5 genes** pass FDR < 0.05, and that result depends on a single donor. The genes found here are **candidates for further research, not validated biomarkers**.

---

## 1. Background

**Autism spectrum disorder (ASD)** is a neurodevelopmental condition that affects social communication and behaviour. It is highly heritable, but hundreds of different genes are involved, and they vary from person to person.

**Gene expression** is how active each gene is in a tissue, measured by how much of its RNA is present. Comparing expression between autism and control samples can show which biological processes are different, even when the genetic causes vary between people.

**Why post-mortem brain?** Autism affects the brain, but brain tissue cannot be taken from living people. Brain banks collect tissue donated after death. This is the most relevant tissue available, but it is rare, so sample sizes are small. It is also affected by factors such as cause of death and time until the tissue was frozen.

## 2. Dataset

| | |
|---|---|
| **Source** | NCBI GEO, [GSE28521](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE28521) |
| **Study** | Voineagu *et al.* (2011), *Nature*: "Transcriptomic analysis of autistic brain reveals convergent molecular pathology" |
| **Platform** | [GPL6883](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GPL6883), Illumina HumanRef-8 v3.0 expression BeadChip |
| **Samples** | 79 post-mortem brain samples from 33 donors |
| **Processing (by the authors)** | log2-transformed and quantile-normalised; probes not detected in at least half the samples were removed (9,934 cortex probes remain) |

**Samples by diagnosis and brain region:**

| | Frontal cortex | Temporal cortex | Cerebellum | Total |
|---|---|---|---|---|
| Autism | 16 | 13 | 10 | 39 |
| Control | 16 | 13 | 11 | 40 |
| **Total** | **32** | **26** | **21** | **79** |

**Information available per sample:** GEO only records diagnosis and brain region. The donor ID was recovered from the sample titles (for example, `A_AN11989_C` means autism, donor AN11989, cerebellum). **Age, sex, RIN (RNA quality) and PMI (post-mortem interval) are not in GEO.** Sex was inferred from Y-chromosome genes (see QC).

**Why frontal cortex only?**
- **Each person appears once.** 29 of the 33 donors gave more than one brain region, and every temporal sample comes from someone who also gave a frontal sample. Using two regions from the same person in one t-test would break the assumption that samples are independent, and would make p-values too small.
- **It is the largest, balanced group** (16 vs 16).
- **The authors normalised cortex and cerebellum separately**, so mixing them would not be a fair comparison.
- **The original study found its strongest signal in cortex.**

Temporal cortex was used later as a consistency check (section 8).

## 3. Pipeline

```
GEO: GSE28521 (79 samples, SOFT file)
        │  01  download, build sample metadata, recover donor ID from titles
        ▼
Frontal cortex: 16 autism + 16 control   (one sample per donor)
        │  02  QC: confirm log2 + normalised, infer sex from Y genes,
        │      filter low expression, map probes → genes, PCA, outlier flags
        ▼
Gene-level matrix: 8,850 genes × 32 samples
        │  03  per-gene Welch t-test and linear model (expression ~ diagnosis + sex),
        │      Benjamini-Hochberg FDR, sensitivity check without the extreme sample
        ▼
Ranked DE results  ──────────────►  04  pathway enrichment (Enrichr: GO BP 2023, KEGG 2021),
        │                                expressed genes as background
        ▼
05  same QC + DE on temporal cortex → cross-region comparison + permutation tests
```

## 4. Project structure

```
04-autism-gene-expression/
├── README.md
├── requirements.txt
├── data/
│   ├── raw/                          # GEO download (not in git, re-downloaded automatically)
│   └── processed/
│       ├── metadata.csv              # one row per sample (all 79)
│       ├── expression_frontal_genes.csv
│       └── sex_inferred_frontal.csv
├── notebooks/
│   ├── 01_download_metadata.ipynb
│   ├── 02_qc_normalisation.ipynb
│   ├── 03_differential_expression.ipynb
│   ├── 04_pathway_enrichment.ipynb
│   └── 05_consistency_check.ipynb
├── src/
│   ├── geo_loader.py                 # load_gse(): download or reuse the GEO file
│   ├── qc.py                         # matrix building, filtering, probe → gene, sex, outliers, covariates
│   └── de_analysis.py                # Welch t-test and linear-model DE with BH FDR
└── reports/
    ├── de_results_frontal.csv        # full linear-model results (8,850 genes)
    ├── enrichment_results.csv        # all enrichment terms, both lists, both libraries
    └── figures/
```

## 5. Quality control (frontal cortex)

- **Already log2 and normalised.** Values range from 7.45 to 15.44, and sample medians range only from 10.444 to 10.467. The data was **not** transformed or normalised again.
- **Sex inferred from Y-chromosome genes** (RPS4Y1, EIF1AY, NLGN4Y, UTY). Males and females separate clearly: 27 male, 5 female.
- **Low-expression filter.** The threshold (8.9) is the highest value Y-chromosome genes reach in female samples, where they can only be background noise. Probes had to be above it in at least half the samples. Only 8 of 9,934 probes were removed, because the authors had already filtered the data.
- **Probe → gene.** Every probe had a gene symbol. For the 954 genes measured by several probes, the probe with the highest mean expression was kept. That gives **8,850 genes**.

### PCA

![PCA coloured by diagnosis and sex](reports/figures/02_pca_diagnosis_sex.png)

- PC1 explains **32.6%** of the variance and **partly separates autism from control**. A group of autism samples sits apart from the controls, while the other autism samples mix in with them.
- Sex does not drive PC1 or PC2.
- **Array chip does not explain the main axes** (Kruskal-Wallis p = 0.161 for PC1 and 0.787 for PC2), and both groups are spread across chips.

### Covariates

| Covariate | Test | Autism | Control | p-value |
|---|---|---|---|---|
| Sex (inferred) | Fisher's exact | 4 female, 12 male | 1 female, 15 male | 0.333 |
| Age | – | not available in GEO | | |
| RIN | – | not available in GEO | | |
| PMI | – | not available in GEO | | |

Sex is not significantly unbalanced, but with only 5 females the test has little power, so sex is included in the model. **The missing age, RIN and PMI are the main limitation of this re-analysis.**

### Outliers

Sample-to-sample correlations range from 0.83 to 0.99. Four samples have an unusually low average correlation with the others (robust z < −3), and **all four are autism samples**:

| Sample | Robust z |
|---|---|
| A_AN09730_F | −7.8 |
| A_AN17138_F | −4.6 |
| A_AN16115_F | −4.5 |
| A_AN17254_F | −3.5 |

**None were removed.** Their expression distributions look normal, and they sit at the far autism end of PC1 and inside the autism cluster in the heatmap. So they look like biological variation, not failed arrays, and removing them would mainly remove autism signal. The effect of removing the most extreme one was tested instead (section 6).

## 6. Differential expression results (frontal cortex)

Two methods were used: a per-gene **Welch t-test**, and a per-gene **linear model** `expression ~ diagnosis + sex`, which gives the main results. P-values were corrected for testing 8,850 genes with **Benjamini-Hochberg FDR**.

| | Welch t-test | Linear model (+ sex) |
|---|---|---|
| p < 0.05 (uncorrected) | 1,904 | 1,723 |
| **FDR < 0.10** | 94 | **71** (16 up, 55 down) |
| **FDR < 0.05** | 4 | **5** (2 up, 3 down) |

- **The two methods agree closely.** The t-statistics have a Spearman correlation of 0.989, and 81 of the top 100 genes are shared.
- **Effect sizes are small.** The median |log2FC| is 0.11, about an 8% change.
- **Is the overall signal real?** Shuffling the diagnosis labels 300 times gave a median of 286 genes with p < 0.05, compared with 1,904 for the real labels (**permutation p = 0.033**). But some shuffles reached over 1,000 genes, so the evidence is **real but modest**.
- **Sensitivity check.** Without the most extreme sample (A_AN09730_F), the **gene ranking stays stable**: 82 of the top 100 genes are shared and ρ = 0.971. But **FDR < 0.05 drops from 5 to 0 genes, and FDR < 0.10 from 71 to 4.** The individual "significant" genes therefore depend on one donor.

### Volcano plot

![Volcano plot](reports/figures/03_volcano_linear_model.png)

### Top 10 genes (linear model)

| Rank | Gene | log2FC | Change in autism | FDR |
|---|---|---|---|---|
| 1 | CCDC25 | −0.42 | 25% lower | 0.041 |
| 2 | BRPF1 | +0.30 | 23% higher | 0.041 |
| 3 | FH | −0.26 | 16% lower | 0.041 |
| 4 | MRPL2 | −0.31 | 19% lower | 0.046 |
| 5 | LOC91561 | +0.25 | 19% higher | 0.0497 |
| 6 | CHCHD4 | −0.31 | 19% lower | 0.051 |
| 7 | SHD | −0.62 | 35% lower | 0.067 |
| 8 | TTC1 | −0.21 | 13% lower | 0.070 |
| 9 | ACTR6 | −0.26 | 17% lower | 0.070 |
| 10 | NUDT3 | +0.30 | 24% higher | 0.070 |

The full table is in [`reports/de_results_frontal.csv`](reports/de_results_frontal.csv).

### Heatmap of the top 30 genes

![Heatmap of top 30 genes](reports/figures/03_heatmap_top30.png)

The pattern is strong in some autism samples and weak in others. Autism brains are heterogeneous, and the PCA shows the same thing.

## 7. Pathway enrichment

Only 16 genes go up and 55 go down at FDR < 0.10, which is too few to test. So the **top 200 genes by p-value in each direction** were used. **This analysis is exploratory.** The background was the 8,850 expressed genes, and the libraries were GO Biological Process 2023 and KEGG 2021 Human.

![Top enrichment terms](reports/figures/04_enrichment_top10.png)

| Gene list | GO terms with adjusted p < 0.05 | KEGG terms with adjusted p < 0.05 | Top terms |
|---|---|---|---|
| **Up in autism** | 1 | 37 | Response to cytokine (GO, adjusted p = 0.034); apoptosis, MAPK signalling, phagosome, B-cell receptor signalling (KEGG, adjusted p = 0.008) |
| **Down in autism** | 0 | 0 | Not significant. Terms near the top of the list include regulation of exocytosis and GABAergic synaptic transmission (GO), and TCA cycle and oxidative phosphorylation (KEGG) |

Some KEGG terms are named after diseases, such as "colorectal cancer". These reflect shared general signalling genes (for example *NRAS*, *PIK3R2*, *JUN*, *CASP9*), not a link to those diseases.

**Comparison with Voineagu et al. (2011).** The paper reported a neuronal/synaptic gene module lower in autism and an immune/glial module higher in autism. Standard marker genes, chosen before looking at the results, were checked in this data:

| Theme in the paper | This re-analysis | Strength |
|---|---|---|
| Immune / glial genes **up** | Immune and stress pathways enriched in the up list. All 6 astrocyte markers (e.g. *GFAP*, *AQP4*) and all 7 measured microglia/immune markers (e.g. *CD14*, *C1QB*) have higher expression | **Consistent**, and supported by significant enrichment |
| Neuronal / synaptic genes **down** | 8 of 10 neuronal markers are lower. *A2BP1* (*RBFOX1*), the paper's key gene, is lower (log2FC −0.35, p = 0.014) | **Same direction, but not statistically significant** here |

None of the individual marker genes reaches FDR < 0.10. This is also the **same dataset** the paper used, so agreement is a re-analysis check, not independent confirmation.

## 8. Frontal vs temporal consistency

The same QC and linear model were run on **temporal cortex** (13 autism vs 13 control). On its own, temporal cortex has 1,470 genes with p < 0.05 but **0 genes at FDR < 0.10**. The inferred sex matched the frontal sample for every donor. The two temporal outliers come from the same donors flagged in frontal cortex (AN09730 and AN17138).

![Frontal vs temporal log2FC](reports/figures/05_frontal_vs_temporal_log2fc.png)

At first the two regions look very similar. The log2FC correlation is r = 0.83, and 12 of the top 100 genes are shared, against about 1 expected by chance. All 100 of the frontal top genes change in the same direction in temporal cortex.

**This is not an independent replication.** All 26 temporal samples come from donors who are also in the frontal analysis. A permutation test kept the donors but shuffled the autism/control labels (500 times):

| | Real labels | Shuffled labels (median) | Permutation p |
|---|---|---|---|
| log2FC correlation | 0.78 | 0.72 | 0.35 |
| Top-100 overlap | 8 | 14 | 0.91 |

![Permutation test](reports/figures/05_permutation_shared_donors.png)

**Random labels agree just as well as the real ones.** Each donor's brain has its own expression profile shared by both regions, so any grouping of donors creates matching differences. The temporal data is **consistent** with the frontal findings, but it **cannot confirm** them.

## 9. Why these candidate genes are NOT validated biomarkers

- **Small sample.** 16 vs 16 donors. Only 5 genes pass FDR < 0.05, and that drops to 0 when one donor is removed.
- **Post-mortem brain tissue.** A test based on brain tissue cannot be used to diagnose living people. A clinical biomarker has to be measurable in an accessible tissue such as blood.
- **Single study, single platform.** All results come from one dataset on one microarray type.
- **Confounders not controlled.** Age, RIN, PMI and cause of death are not available, so their effects cannot be separated from autism. This applies especially to the immune/stress signal, which can also reflect how a person died or how the tissue was handled.
- **Correlation, not causation.** Expression differences in adult post-mortem brain could be a cause of autism, a consequence of living with autism, or a result of other factors such as medication.
- **No independent replication or lab validation.** The temporal "replication" uses the same donors (section 8), and no qPCR or protein-level confirmation was done.

## 10. Limitations and next steps

**Limitations**
- Small sample, with no age, RIN or PMI data.
- Microarray annotation from about 2010. Some gene symbols have since been renamed, which reduces coverage in the enrichment libraries (64% of genes are annotated in GO, 37% in KEGG).
- Enrichment used an exploratory top-200 gene list, not FDR-significant genes.
- Only one brain region was used for the main analysis.

**Next steps**
1. **Independent cohort.** Test whether the same genes and pathways change in a separate autism brain study with different donors, ideally **RNA-seq** data, which measures expression with a different technology.
2. **Add covariates.** Add age, RIN and PMI from the paper's supplementary table, matched by donor ID, and include the most important ones in the model.
3. **limma in R.** It is the standard method for microarray DE. It "borrows" variance information across genes, which gives more stable results with small samples. Its `duplicateCorrelation` function can also use both cortex regions while accounting for the same donor appearing twice.
4. **Co-expression network analysis (WGCNA).** This is the approach used in the original paper. It finds groups of genes that change together, which is better at detecting many small, coordinated changes than testing one gene at a time.
5. **Ranked gene-set analysis** (GSEA prerank with `gseapy.prerank`), using the full ranked gene list instead of a top-200 cut-off.
6. **Lab validation.** qPCR and protein-level checks of the top candidates in independent tissue.

## 11. How to reproduce

Requirements: Python 3 and an internet connection (to download from GEO and Enrichr).

```bash
# from the repository root
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r 04-autism-gene-expression/requirements.txt
```

Then run the notebooks in `04-autism-gene-expression/notebooks/` in order (01 → 05). Notebook 01 downloads GSE28521 (about 11 MB) into `data/raw/` the first time it runs, and later runs reuse the saved file. Each notebook saves the files the next one needs to `data/processed/` and `reports/`.

To run every notebook from the command line:

```bash
cd 04-autism-gene-expression/notebooks
jupyter nbconvert --to notebook --execute --inplace 0*.ipynb
```

## 12. Citation

- Voineagu I., Wang X., Johnston P., Lowe J.K., Tian Y., Horvath S., Mill J., Cantor R.M., Blencowe B.J., Geschwind D.H. (2011). **Transcriptomic analysis of autistic brain reveals convergent molecular pathology.** *Nature* 474, 380–384. doi:[10.1038/nature10110](https://doi.org/10.1038/nature10110). PubMed ID 21614001.
- Data: NCBI Gene Expression Omnibus, accession **[GSE28521](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE28521)**.
