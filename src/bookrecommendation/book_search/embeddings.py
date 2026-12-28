from typing import Any

import torch
import torch.nn.functional as F_nn
from transformers import AutoModel, AutoTokenizer

from book_search.config import SETTINGS


def patch_nomic_attention_mask(model: Any) -> None:
    """Fallback shim if transformers v5+ removes get_extended_attention_mask."""
    if hasattr(model, "get_extended_attention_mask"):
        return

    def _get_extended_attention_mask(attention_mask, input_shape, device=None, dtype=None):
        if attention_mask.dim() == 3:
            extended = attention_mask[:, None, :, :]
        elif attention_mask.dim() == 2:
            extended = attention_mask[:, None, None, :]
        else:
            raise ValueError(f"Unsupported attention_mask dim: {attention_mask.dim()}")
        target_dtype = dtype or next(model.parameters()).dtype
        extended = extended.to(dtype=target_dtype)
        return (1.0 - extended) * torch.finfo(target_dtype).min

    model.get_extended_attention_mask = _get_extended_attention_mask


def load_embedder(model_name: str = SETTINGS.model_name):
    tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
    model = AutoModel.from_pretrained(model_name, trust_remote_code=True).to("cpu").eval()
    patch_nomic_attention_mask(model)
    return tokenizer, model


def embed_query(query: str, tokenizer, model, max_length: int = SETTINGS.max_length) -> list[float]:
    prefixed_query = f"search_query: {query}"

    enc = tokenizer(
        [prefixed_query],
        padding=True,
        truncation=True,
        max_length=max_length,
        return_tensors="pt",
    )
    with torch.no_grad():
        out = model(**enc)
        mask = enc["attention_mask"].unsqueeze(-1).to(out.last_hidden_state.dtype)
        emb = (out.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
        return F_nn.normalize(emb, p=2, dim=1)[0].tolist()