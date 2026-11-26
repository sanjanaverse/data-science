"""
Download and load EEG recordings from the PhysioNet EEG Motor Movement/Imagery dataset.

Source: PhysioNet, "EEG Motor Movement/Imagery Dataset" (109 volunteers, 64 EEG channels, 160 Hz)
https://physionet.org/content/eegmmidb/1.0.0/

Example:
    from src.data_loader import load_subject
    raw = load_subject(1)
"""

from pathlib import Path

import mne
from mne.datasets import eegbci

# This file lives in src/, so the project folder is one level up.
# Building paths from here means the code works no matter where you run it from.
PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw"


def load_subject(subject, runs=(4, 8, 12)):
    """
    Download (if needed) and load one subject's EEG recordings as a single MNE Raw object.

    Each subject did 14 recording runs. Runs 4, 8 and 12 are the same task repeated three
    times: motor IMAGERY of the left vs right fist. The person only imagines opening and
    closing a fist, without actually moving.

    Each run contains event markers (called annotations in MNE):
        T0 = rest
        T1 = imagine moving the LEFT fist
        T2 = imagine moving the RIGHT fist

    Parameters
    ----------
    subject : int
        Subject number, from 1 to 109.
    runs : tuple of int
        Which runs to load. The default (4, 8, 12) gives the left vs right fist imagery runs.

    Returns
    -------
    raw : mne.io.Raw
        All the chosen runs joined end to end, with standard channel names and electrode positions.
    """
    # Make sure the download folder exists
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Download the EDF files (one per run) into data/raw/.
    #    Files that are already there are not downloaded again.
    #    update_path=False stops MNE from saving this folder as its global default.
    file_paths = eegbci.load_data(subject, list(runs), path=RAW_DIR, update_path=False)

    # 2. Read each EDF file into a Raw object.
    #    preload=True loads the signal into memory, which is needed for filtering later.
    raws = [mne.io.read_raw_edf(path, preload=True) for path in file_paths]

    # 3. Join the runs into one continuous recording (the annotations are kept)
    raw = mne.concatenate_raws(raws)

    # 4. Clean up channel names. The files use names like "Fc5." and "Cz..";
    #    standardize() turns them into the standard names "FC5" and "Cz".
    eegbci.standardize(raw)

    # 5. Tell MNE where each electrode sits on the head, using the standard 10-05 layout.
    #    This is needed later for plotting scalp maps.
    montage = mne.channels.make_standard_montage("standard_1005")
    raw.set_montage(montage)

    return raw
