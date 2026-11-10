from pathlib import Path

import kagglehub


def main():
    output_dir = Path(__file__).resolve().parents[2] / "data" / "raw"
    path = kagglehub.dataset_download(
        "sumitm004/arxiv-scientific-research-papers-dataset",
        output_dir=str(output_dir),
    )

    print("Path to dataset files:", path)

if __name__ == "__main__":
    main()