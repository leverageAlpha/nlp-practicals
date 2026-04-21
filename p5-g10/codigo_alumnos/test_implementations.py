import torch
from attention import Attention
from block import TransformerBlock
from data import TextDataset, make_dataloader
from embeddings import Embeddings
from model import TinyTransformer
from tokenizer import BPETokenizer

def test_attention():
    print("Testing Attention...")
    d_model = 16
    n_heads = 4
    max_seq_len = 10
    dropout = 0.1
    
    model = Attention(d_model, n_heads, max_seq_len, dropout)
    model.eval()
    x = torch.randn(2, 5, d_model) # batch=2, tokens=5, dim=16
    
    # Test forward causal
    z_causal = model(x, causal=True)
    assert z_causal.shape == x.shape, f"Expected {x.shape}, got {z_causal.shape}"
    print("Causal attention shape OK.")
    
    # Test forward non-causal
    z_non_causal = model(x, causal=False)
    assert z_non_causal.shape == x.shape, f"Expected {x.shape}, got {z_non_causal.shape}"
    print("Non-causal attention shape OK.")
    
    # Verify causal mask: changing future tokens should not affect past tokens
    x1 = torch.randn(1, 5, d_model)
    x2 = x1.clone()
    x2[0, 4, :] += 1.0 # Change the last token
    
    y1 = model(x1, causal=True)
    y2 = model(x2, causal=True)
    
    # First 4 tokens should be identical
    assert torch.allclose(y1[0, :4, :], y2[0, :4, :], atol=1e-5), "Causal mask failed!"
    print("Causal mask verification OK.")

def test_tokenizer():
    print("\nTesting Tokenizer...")
    text = "hola mundo hola luna"
    vocab_size = 30
    tokenizer = BPETokenizer(text, vocab_size=vocab_size)
    
    encoded = tokenizer.encode("hola mundo")
    decoded = tokenizer.decode(encoded)
    
    assert decoded == "hola mundo", f"Expected 'hola mundo', got '{decoded}'"
    print("Encoding/Decoding OK.")
    
    # Test _apply_merge specifically
    tokens = [1, 2, 3, 1, 2, 4]
    merged = tokenizer._apply_merge(tokens, 1, 2, 5)
    assert merged == [5, 3, 5, 4], f"Expected [5, 3, 5, 4], got {merged}"
    print("_apply_merge OK.")

    tokenizer2 = BPETokenizer.from_state(tokenizer.to_state())
    assert tokenizer2.encode("hola mundo") == encoded, "Tokenizer serialization failed!"
    assert tokenizer2.decode(encoded) == decoded, "Tokenizer deserialization failed!"
    print("Tokenizer save/load OK.")

def test_embeddings():
    print("\nTesting Embeddings...")
    vocab_size = 20
    d_model = 8
    max_seq_len = 10

    model = Embeddings(vocab_size, d_model, max_seq_len)
    x = torch.tensor([[1, 2, 3], [4, 5, 6]])
    y = model(x)

    assert y.shape == (2, 3, d_model), f"Expected (2, 3, {d_model}), got {y.shape}"
    print("Embedding shape OK.")

    # El mismo token en distinta posicion no debe dar exactamente el mismo vector.
    x_same = torch.tensor([[7, 7]])
    y_same = model(x_same)
    assert not torch.allclose(y_same[0, 0], y_same[0, 1]), "Position embeddings failed!"
    print("Position embeddings OK.")

def test_block():
    print("\nTesting Transformer Block...")
    d_model = 16
    n_heads = 4
    max_seq_len = 10
    dropout = 0.1

    model = TransformerBlock(d_model, n_heads, max_seq_len, dropout)
    model.eval()
    x = torch.randn(2, 5, d_model)
    y = model(x)

    assert y.shape == x.shape, f"Expected {x.shape}, got {y.shape}"
    print("Block shape OK.")

def test_model():
    print("\nTesting Tiny Transformer...")
    vocab_size = 30
    d_model = 16
    n_heads = 4
    max_seq_len = 10
    dropout = 0.1
    n_layers = 2

    model = TinyTransformer(vocab_size, d_model, n_heads, max_seq_len, dropout, n_layers)
    model.eval()
    x = torch.tensor([[1, 2, 3, 4], [5, 6, 7, 8]])
    y, loss = model(x)

    assert loss is None, f"Expected loss None, got {loss}"
    assert y.shape == (2, 4, vocab_size), f"Expected (2, 4, {vocab_size}), got {y.shape}"
    print("Model shape OK.")

    targets = torch.tensor([[2, 3, 4, 5], [6, 7, 8, 9]])
    y, loss = model(x, targets)
    assert y.shape == (2, 4, vocab_size), f"Expected (2, 4, {vocab_size}), got {y.shape}"
    assert loss.ndim == 0, f"Expected scalar loss, got shape {loss.shape}"
    print("Model loss OK.")

    generated = model.generate([1, 2, 3], max_tokens=5)
    assert len(generated) == 5, f"Expected 5 generated tokens, got {len(generated)}"
    print("Model generate OK.")


def test_dataset():
    print("\nTesting Text Dataset...")
    tokens = [10, 11, 12, 13, 14]
    dataset = TextDataset(tokens, seq_len=3)

    assert len(dataset) == 2, f"Expected 2 samples, got {len(dataset)}"
    x0, y0 = dataset[0]
    assert torch.equal(x0, torch.tensor([10, 11, 12])), f"Unexpected x0: {x0}"
    assert torch.equal(y0, torch.tensor([11, 12, 13])), f"Unexpected y0: {y0}"
    print("Dataset samples OK.")

    dataloader = make_dataloader(tokens, seq_len=3, batch_size=2, shuffle=False)
    x_batch, y_batch = next(iter(dataloader))
    assert x_batch.shape == (2, 3), f"Expected (2, 3), got {x_batch.shape}"
    assert y_batch.shape == (2, 3), f"Expected (2, 3), got {y_batch.shape}"
    print("Dataloader batching OK.")

if __name__ == "__main__":
    try:
        test_attention()
        test_tokenizer()
        test_embeddings()
        test_block()
        test_model()
        test_dataset()
        print("\nAll tests passed!")
    except Exception as e:
        print(f"\nTests failed: {e}")
        import traceback
        traceback.print_exc()
