import threading
from pathlib import Path
from app.utils.similarity import normalize


class SpeakerService:
    model_id = "speechbrain/spkrec-ecapa-voxceleb"
    revision = "0f99f2d0ebe89ac095bcc5903c4dd8f72b367286"
    version = "speechbrain-1.1.1/ecapa-voxceleb/" + revision

    def __init__(self):
        self.model = None
        self.lock = threading.Lock()

    def load(self, directory):
        from speechbrain.inference.classifiers import EncoderClassifier
        from speechbrain.utils.fetching import FetchConfig

        self.model = EncoderClassifier.from_hparams(
            source=self.model_id,
            savedir=str(Path(directory) / "ecapa"),
            fetch_config=FetchConfig(
                revision=self.revision,
                huggingface_cache_dir=str(Path(directory) / "huggingface"),
            ),
            run_opts={"device": "cpu"},
        )

    def embed(self, wave):
        if self.model is None:
            raise RuntimeError("Speaker verification unavailable")
        import torch

        with self.lock, torch.inference_mode():
            return normalize(
                self.model.encode_batch(torch.from_numpy(wave).unsqueeze(0))
                .squeeze()
                .cpu()
                .numpy()
            )
