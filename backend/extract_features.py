import os
import librosa
import numpy as np
import pandas as pd
from pathlib import Path
import concurrent.futures

DATASET_PATH = "../dataset_split/"

def extract_features(file_path):
    """Extracts MFCCs from a single audio file."""
    try:
        y, sr = librosa.load(file_path, sr=16000)
        mfccs = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
        mfccs_mean = np.mean(mfccs.T, axis=0)
        # We need to return the label along with the features
        label = 1 if "real" in file_path.parts else 0
        return [*mfccs_mean, label]
    except Exception as e:
        print(f"Error processing {file_path}: {e}")
        return None

def process_split_parallel(split_name):
    """Processes a data split in parallel using all available CPU cores."""
    print(f"Processing '{split_name}' split...")
    split_path = Path(DATASET_PATH) / split_name
    
    # Gather a list of all file paths to process
    filepaths = []
    filepaths.extend(list((split_path / "real").glob("*.wav")))
    filepaths.extend(list((split_path / "fake").glob("*.wav")))

    features_list = []
    # Use ProcessPoolExecutor to run extractions in parallel
    with concurrent.futures.ProcessPoolExecutor() as executor:
        # map() applies the function to each item in the list and returns results
        results = executor.map(extract_features, filepaths)
        for result in results:
            if result is not None:
                features_list.append(result)

    # Create a DataFrame and save to CSV
    output_path = f"{split_name}_features.csv"
    df = pd.DataFrame(features_list)
    df.to_csv(output_path, index=False, header=False)
    print(f"'{split_name}' features saved to {output_path}")


if __name__ == "__main__":
    process_split_parallel("training")
    process_split_parallel("testing")
    process_split_parallel("validation")
    print("All splits processed in parallel.")