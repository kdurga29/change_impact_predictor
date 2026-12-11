"""Offline, code-model embeddings using Hugging Face's built-in architectures."""
import hashlib
import json
import os
from pathlib import Path
import numpy as np


def fingerprint(directory):
    directory = Path(directory)
    files = sorted(p for p in directory.rglob('*') if p.is_file() and p.suffix in {'.json', '.safetensors', '.bin', '.txt', '.model'})
    if not files or not (directory/'config.json').is_file():
        raise ValueError('Provide a complete local model snapshot directory.')
    digest = hashlib.sha256()
    for path in files:
        digest.update(str(path.relative_to(directory)).replace('\\', '/').encode())
        with path.open('rb') as stream:
            while block := stream.read(1024*1024):
                digest.update(block)
    return digest.hexdigest()


class CodeEncoder:
    def __init__(self, directory, max_tokens=512):
        import torch
        from transformers import AutoModel, AutoTokenizer
        self.fingerprint = fingerprint(directory)
        self.directory, self.max_tokens = str(directory), max_tokens
        self.torch = torch
        self.batch_size = 1 if os.getenv('CODEPULSE_RUNTIME_PROFILE') == 'light-ai' else 4
        torch.set_num_threads(1 if os.getenv('CODEPULSE_RUNTIME_PROFILE') == 'light-ai' else 2)
        self.tokenizer = AutoTokenizer.from_pretrained(directory, local_files_only=True, trust_remote_code=False)
        safetensors = any(Path(directory).glob('*.safetensors'))
        if not safetensors:
            # Original CodeBERT is published as a PyTorch state dictionary.
            # Never use the legacy unrestricted pickle loader for these files.
            from packaging.version import Version
            if Version(torch.__version__.split('+')[0]) < Version('2.6'):
                raise RuntimeError('PyTorch 2.6 or newer is required for weights-only state dictionaries.')
        self.model = AutoModel.from_pretrained(directory, local_files_only=True, trust_remote_code=False,
                                               use_safetensors=safetensors, weights_only=True).to('cpu').eval()

    def encode(self, texts, **kwargs):
        batches = []
        control = kwargs.get('control')
        for offset in range(0, len(texts), self.batch_size):
            if control:
                control.check()
            tokens = self.tokenizer(texts[offset:offset+self.batch_size], padding=True, truncation=True,
                                    max_length=self.max_tokens, return_tensors='pt')
            with self.torch.inference_mode():
                hidden = self.model(**tokens).last_hidden_state
                mask = tokens['attention_mask'].unsqueeze(-1)
                pooled = (hidden * mask).sum(1) / mask.sum(1).clamp(min=1)
                pooled = self.torch.nn.functional.normalize(pooled, p=2, dim=1)
            batches.append(pooled.cpu().numpy().astype('float32'))
            if control:
                control.update('retrieval', 20 + int(20 * min(offset+self.batch_size, len(texts))/len(texts)),
                               f'Encoding source shortlist: {min(offset+self.batch_size, len(texts))} of {len(texts)} chunks')
        return np.concatenate(batches) if batches else np.empty((0, self.model.config.hidden_size), dtype='float32')
