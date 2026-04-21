import argparse
from pathlib import Path

import torch

from model import TinyTransformer
from tokenizer import BPETokenizer


def resolve_device(device):
    if device == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"

    if device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError(
            "Has pedido --device cuda, pero torch no detecta ninguna GPU CUDA disponible"
        )

    return device


def load_checkpoint(checkpoint_path, device):
    checkpoint = torch.load(checkpoint_path, map_location=device)
    tokenizer = BPETokenizer.from_state(checkpoint["tokenizer_state"])
    model = TinyTransformer(**checkpoint["model_config"])
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device)
    return checkpoint, tokenizer, model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Genera texto desde un checkpoint entrenado.")
    parser.add_argument(
        "--checkpoint",
        default=Path(__file__).resolve().parent / "checkpoints" / "tiny_transformer.pt",
    )
    parser.add_argument("--prompt", default="alice ")
    parser.add_argument("--max-new-tokens", type=int, default=80)
    parser.add_argument("--temperature", type=float, default=0.8)
    parser.add_argument("--device", choices=["auto", "cpu", "cuda"], default="auto")
    args = parser.parse_args()

    device = resolve_device(args.device)
    checkpoint, tokenizer, model = load_checkpoint(args.checkpoint, device)

    print(f"Checkpoint: {args.checkpoint}")
    print(f"Época guardada: {checkpoint['epoch']}")
    print(f"Última val loss guardada: {checkpoint['val_loss']:.4f}")
    print(f"Generando en {device}...")

    prompt_tokens = tokenizer.encode(args.prompt)
    generated = model.generate(
        prompt_tokens,
        max_tokens=args.max_new_tokens,
        temperature=args.temperature,
    )

    print(f"\nPrompt: {args.prompt}")
    print(tokenizer.decode(generated))
