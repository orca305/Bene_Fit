"""Download the selected public model into the project's local model directory."""
import json,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    config=json.loads((ROOT/"config/embedding.json").read_text(encoding="utf-8-sig"))
    folder=(ROOT/config["local_directory"]).resolve()
    allowed=[(ROOT/"data").resolve()]
    if config.get('backend') == 'postgresql':
        allowed.append(Path('D:/Bene_Fit/models').resolve())
    if not any(folder.is_relative_to(base) for base in allowed):
        raise ValueError("Model directory must be under project data/ or the configured desktop model root")
    os.environ["HF_HOME"]='D:/Bene_Fit/cache/huggingface' if config.get('backend')=='postgresql' else str(ROOT/"data/model-comparison/hf-cache")
    os.environ.setdefault('HF_HUB_DISABLE_XET','1')
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id=config["model"],revision=config["revision"],local_dir=folder,token=False,
        allow_patterns=["*.json","pytorch_model.bin","*.safetensors","*.model","vocab.txt","merges.txt","1_Pooling/*","2_Normalize/*"],max_workers=2)
    if not any(folder.glob("*.bin")) and not any(folder.glob("*.safetensors")):
        raise ValueError("Model weights missing")
    print("Selected embedding model ready:",config["model"],config["revision"])

if __name__=="__main__":main()
