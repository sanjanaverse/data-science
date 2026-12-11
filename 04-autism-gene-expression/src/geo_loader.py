"""
Download and load a gene expression dataset from NCBI GEO (Gene Expression Omnibus).

Default dataset: GSE28521 (Voineagu et al., 2011, Nature), which measures gene expression
in post-mortem brain tissue from people with autism and from control donors.
https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE28521

Example:
    from src.geo_loader import load_gse
    gse = load_gse()
"""

from pathlib import Path

import GEOparse

# This file lives in src/, so the project folder is one level up.
# Building paths from here means the code works no matter where you run it from.
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"


def load_gse(gse_id="GSE28521"):
    """
    Return a GEO series (GSE) as a GEOparse object, downloading it only the first time.

    GEO stores each series as one compressed "SOFT" text file (<gse_id>_family.soft.gz).
    It holds the sample information (for example, autism or control) and the expression
    values for every sample.

    Parameters
    ----------
    gse_id : str
        The GEO series accession number, for example "GSE28521".

    Returns
    -------
    gse : GEOparse.GSE
        Useful parts:
          gse.gsms     -> a dictionary of samples (GSM objects), one per brain sample
          gse.gpls     -> the microarray platform (which probe measures which gene)
          gse.phenotype_data -> a table of sample information
    """
    # Make sure the download folder exists
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # This is the file name GEOparse uses when it downloads a series
    soft_file = RAW_DIR / f"{gse_id}_family.soft.gz"

    if soft_file.exists():
        # Already downloaded: read the local file and skip the download
        print(f"Using the saved file: {soft_file}")
        gse = GEOparse.get_GEO(filepath=str(soft_file), silent=True)
    else:
        # Not downloaded yet: fetch it from GEO and save it into data/raw/
        print(f"Downloading {gse_id} from GEO (this can take a few minutes)...")
        gse = GEOparse.get_GEO(geo=gse_id, destdir=str(RAW_DIR), silent=True)

    return gse
