# Attention in Transformers: Concepts and Code in PyTorch — Q&A

---

## Part 1 — Foundations

### Attention and Transformers

**Question: What is attention?**
For each token, compare its **query** against every token's **key**; softmax turns the similarities into weights that combine the **values**. Result: a context-aware embedding — the same word gets different numbers depending on its context.

**Question: Why was attention a breakthrough?**
RNNs (recurrent neural network) compressed a whole sentence into one fixed vector and processed tokens sequentially. Attention connects every token to every other token directly, preserves per-token vectors, and parallelizes on GPUs.

**Question: What is the Transformer?**
The architecture from *"Attention Is All You Need"* (Vaswani et al., Google Brain, 2017). Three building blocks: **word embedding**, **positional encoding**, **attention**. Basis of modern LLMs.

**Question: Where did attention come from?**
Mid-2010s machine translation needed alignment across differing word orders/lengths. Bengio's (Montreal) and Manning's (Stanford) groups independently built encoder-decoder attention: the encoder produced one vector per word; the decoder weighted the relevant input vectors at each output step. The 2017 paper generalized this.

**Question: How do BERT (bidirectional encoder representations from transformers) and GPT (generative pre-trained transformer) relate?**
BERT (bidirectional encoder representations from transformers) uses the **encoder** (basis of embedding models for RAG/recommenders). GPT (generative pre-trained transformer) uses the **decoder** (basis of ChatGPT (generative pre-trained transformer) and most modern LLMs). The original used 6 attention layers; Llama 3.2-405B uses 126 — same architecture.

### Embeddings and Position

**Question: What is word embedding?**
A layer converting tokens (words, word parts, symbols) into numeric vectors, typically 512+ dimensions, because neural networks need numeric input.

**Question: Why train embeddings instead of assigning random numbers?**
Random numbers make similar words unrelated. Training on next-word prediction clusters words used in similar contexts (e.g., "great"/"awesome"); multiple numbers capture different senses (sincere vs. sarcastic "great"). The learned input-to-activation weights *are* the embeddings.

**Question: Why does context length matter, and what fixes word order?**
Predicting from one preceding word gives little context; using several preceding words helps but still ignores order (who ate whom). **Positional encoding** injects position information so order matters.

**Question: What is a context-aware (contextualized) embedding?**
The post-attention representation reflecting relationships with other tokens. Unlike word embeddings, these cluster similar sentences and documents; used for clustering, semantic search, and classifiers (neural nets or logistic regression).

---

## Part 2 — Self-Attention

**Question: What is self-attention?**
Attention where Q, K, and V (query, key value) all come from the same sequence. It computes similarity between every token and all others — including later tokens — then builds new representations, so a pronoun can attach to the noun it refers to.

**Question: What are Query, Key, and Value?**
An analogy from search: the **query** is the search term, **keys** are the records compared against it, and the **value** is what you get back for a match.

**Question: What is the equation, step by step?**
`Attention(Q,K,V) = softmax(QKᵀ / √d_k) · V`
1. `X` = word embeddings + positional encoding (one row per token).
2. `Q = XW_q`, `K = XW_k`, `V = XW_v` using learned weights.
3. `QKᵀ` = dot product of every query with every key (all similarity scores).
4. Divide by `√d_k`.
5. Row-wise softmax → weights summing to 1.
6. Weights `· V` → weighted average of values = final score per token.

**Question: Why transpose K?**
Required for the matrix multiplication *and* — more importantly — it computes every query–key dot product.

**Question: What is a dot product?**
The sum of element-wise products. It is an unscaled similarity measure, closely related to cosine similarity (which scales to [-1, 1]).

**Question: Why divide by √d_k?**
Large dimensions produce large dot products, making softmax too sharp and hurting training. The authors reported better performance; simple √d_k scaling is not a systematic normalization.

**Question: What does the softmax do?**
Converts each row of scaled similarities into positive weights summing to 1 — the share of influence each token has on a given token.

**Question: Why multiply the weights by V?**
The weights say how much each token contributes; multiplying and summing gives a weighted average of values.

**Question: How can you summarize the attention equation?**
Scaled dot-product similarities → softmax percentages → scale and combine the values.

---

## Part 3 — Masked Self-Attention

**Question: How does self-attention differ from masked self-attention?**
Self-attention sees tokens before **and after** the current token. Masked self-attention ignores everything after it.

**Question: How does the math change?**
Only the mask matrix `M` is added: `softmax(QKᵀ/√d_k + M) · V`. Q, K, V (query, key, value) are computed identically.

**Question: What is in the mask?**
`0` for allowed positions, `-∞` (negative infinity) for hidden ones. Adding 0 changes nothing; `-∞` (negative infinity) becomes 0% after softmax.

**Question: Why `-∞` (negative infinity) instead of zero?**
Zeroing a score before softmax still leaves it with probability after normalization. `-∞` (negative infinity) guarantees exactly 0%.

**Question: What does a causal mask look like?**
Lower-triangular: token 1 attends only to itself; token 2 to the first two; token 3 to all three, and so on.

**Question: How is the mask built in PyTorch?**
`mask = torch.tril(torch.ones(3, 3)); mask = mask == 0` marks the upper triangle `True`. `scaled_sims.masked_fill(mask=mask, value=-1e9)` runs before softmax. `True` means hide that score. The scripts use `-1e9` rather than `-inf`.

**Question: What is an encoder-only transformer?**
It uses only self-attention and produces context-aware embeddings for clustering, search, and classification. BERT (bidirectional encoder representations from transformers) is the main example.

**Question: What is a decoder-only transformer?**
It uses only masked self-attention, is trained to predict the next token, and generates new tokens one at a time. GPT (generative pre-trained transformer)-style models are the main examples.

**Question: Why can decoder-only models generate text?**
Training shows a prefix and updates weights until a likely continuation is produced. Inference generates one token at a time, feeding each output back as context.

**Question: Why is masking essential for generation?**
Without it, the model would copy future tokens instead of learning to predict them. At generation time only the past exists.

---

## Part 4 — Encoder-Decoder and Multi-Head

**Question: What is encoder-decoder (cross) attention?**
**Q comes from the decoder; K and V come from the encoder.** The decoder asks which encoder outputs are relevant to what it is generating now.

**Question: Where do "encoder-only" / "decoder-only" names come from?**
The original sequence-to-sequence transformer had an encoder (self-attention) and a decoder (masked self-attention) linked by cross-attention. Models keeping one half are named accordingly.

**Question: What was the original transformer designed for?**
Machine translation (e.g., English → Spanish). The encoder embeds the source in one pass; the decoder generates the target token by token while attending to the encoder.

**Question: Is encoder-decoder attention still used?**
Yes — notably in **multimodal models**, where an image/audio encoder feeds context-aware embeddings into a text decoder for captions or audio responses.

**Question: How does the encoder/decoder each process data?**
Encoder: full input once with self-attention. Decoder: output-so-far with masked self-attention, then cross-attention to the encoder; each output is fed back as the next input.

**Question: What is multi-head attention?**
Multiple attention heads run in parallel, each with its own `W_q`, `W_k`, `W_v`. Outputs are concatenated and passed through a linear projection. The original paper used 8 heads.

**Question: Why multiple heads?**
One attention pattern cannot capture all relationships. Heads can specialize (syntax, coreference, nearby context), giving a richer representation.

**Question: How does multi-head attention return to the original width?**
A full Transformer concatenates the heads and projects them back to `d_model` with `W_o`. `MultiHeadAttention` in this folder only concatenates, so `d_model=2` and `num_heads=2` returns 4 columns.

**Question: How is multi-head attention coded?**
`MultiHeadAttention` stores one `Attention` head per entry in an `nn.ModuleList`. `forward(encodings_for_q, encodings_for_k, encodings_for_v)` concatenates the head outputs with `torch.cat(..., dim=col_dim)`. This demo does not add an output `nn.Linear`.

---

## Part 5 — PyTorch Implementation

**Question: How is a self-attention module structured in PyTorch?**
`SelfAttention(nn.Module)` takes `d_model=2`, `row_dim=0`, and `col_dim=1`. `__init__` creates `W_q`, `W_k`, and `W_v` as `nn.Linear(..., bias=False)`. `forward(token_encodings)` computes Q, K, and V (query, key value) and applies the equation.

**Question: What is `d_model`?**
Number of embedding values per token; sets weight-matrix size (d_model=2 → 2×2 matrices; 512+ typical). Only constraint: matrix math must be dimensionally valid.

**Question: Why do the attention linear layers use `bias=False`?**
The original Transformer adds no bias terms when computing attention.

**Question: What does the attention `forward` method compute?**
`q = W_q(token_encodings)`, and the same for `k` and `v`. `sims = torch.matmul(q, k.transpose(dim0=row_dim, dim1=col_dim))`. Divide by `k.size(col_dim)**0.5`, then `F.softmax(..., dim=col_dim)`, then `torch.matmul(attention_percents, v)`.

```python
class SelfAttention(nn.Module):
    def __init__(self, d_model=2, row_dim=0, col_dim=1):
        super().__init__()
        self.W_q = nn.Linear(in_features=d_model, out_features=d_model, bias=False)
        self.W_k = nn.Linear(in_features=d_model, out_features=d_model, bias=False)
        self.W_v = nn.Linear(in_features=d_model, out_features=d_model, bias=False)
        self.row_dim = row_dim
        self.col_dim = col_dim

    def forward(self, token_encodings):
        q = self.W_q(token_encodings)
        k = self.W_k(token_encodings)
        v = self.W_v(token_encodings)
        sims = torch.matmul(q, k.transpose(dim0=self.row_dim, dim1=self.col_dim))
        scaled_sims = sims / torch.tensor(k.size(self.col_dim)**0.5)
        attention_percents = F.softmax(scaled_sims, dim=self.col_dim)
        return torch.matmul(attention_percents, v)
```

**Question: Why do PyTorch `nn.Linear` weights look transposed vs. the math?**
PyTorch stores `nn.Linear` weights transposed relative to math notation; transpose `W_q.weight` to verify by hand.

**Question: How do you verify an attention implementation?**
Print the weight matrices, compute Q, K, and V (query, key value) manually (or call `W_q(x)`), and compare with the class output.

**Question: Why set a manual seed?**
Weights are randomly initialized. The scripts call `torch.manual_seed(42)` so the printed matrices match across files.

**Question: Does this attention class train the weights?**
No — it implements only the attention math, not a full transformer. The tensors are set up so backpropagation could train them later.

**Question: What changes for masked self-attention?**
`MaskedSelfAttention.forward(token_encodings, mask=None)` uses the same Q/K/V path. When `mask` is set, `scaled_sims.masked_fill(mask=mask, value=-1e9)` runs before softmax.

```python
class MaskedSelfAttention(nn.Module):
    def forward(self, token_encodings, mask=None):
        q = self.W_q(token_encodings)
        k = self.W_k(token_encodings)
        v = self.W_v(token_encodings)
        sims = torch.matmul(q, k.transpose(dim0=self.row_dim, dim1=self.col_dim))
        scaled_sims = sims / torch.tensor(k.size(self.col_dim)**0.5)
        if mask is not None:
            scaled_sims = scaled_sims.masked_fill(mask=mask, value=-1e9)
        attention_percents = F.softmax(scaled_sims, dim=self.col_dim)
        return torch.matmul(attention_percents, v)
```

**Question: Can one class implement all three attention types?**
The scripts use three classes. `SelfAttention.forward` takes `token_encodings`. `MaskedSelfAttention.forward` adds an optional `mask`. `Attention.forward` takes `encodings_for_q`, `encodings_for_k`, and `encodings_for_v`, plus an optional `mask`.

**Question: What happens with more heads?**
`torch.cat` along `col_dim` adds `d_model` columns per head. `num_heads=1` stays width 2; `num_heads=2` returns width 4. The scripts reset `torch.manual_seed(42)` before the second run.

**Question: Why learn attention with a tiny embedding size?**
So the matrix math can be checked by hand. The same code generalizes to typical sizes such as 512.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Transformer | 2017 architecture; basis of modern LLMs |
| Token | Word, word part, or symbol processed by the model |
| Word embedding | Learned numeric vector for a token |
| Positional encoding | Adds token-order information |
| Attention | Weighted combination of values via query-key similarity |
| Self-attention | Q, K, V (query, key, value) from the same sequence |
| Masked self-attention | Cannot see future tokens |
| Cross-attention | Q from decoder; K/V from encoder |
| Query / Key / Value | Search vector / compared vectors / returned vectors |
| Dot product | Unscaled similarity (sum of element-wise products) |
| `d_model` / `d_k` | Embedding size per token / key dimension used in √d_k |
| Softmax | Scores → positive weights summing to 1 |
| Mask (M) | 0 = allowed, -∞ = hidden |
| Context-aware embedding | Representation reflecting surrounding context |
| Encoder-only | Self-attention; embeddings (BERT (bidirectional encoder representations from transformers)) |
| Decoder-only | Masked self-attention; generation (GPT (generative pre-trained transformer)) |
| Encoder-decoder | Self + masked + cross-attention (translation) |
| Multi-head | Parallel heads, concatenated and projected |
| `nn.Linear` | Holds weights and performs the matrix math |
| `bias=False` | No bias, as in the original paper |
| `torch.tril` / `masked_fill` | Build the causal mask / set masked scores to `-1e9` |
| `torch.matmul` | Matrix multiply used by the scripts; `k.transpose(dim0=row_dim, dim1=col_dim)` |

---

## Formulas

- **Self:** `softmax(QKᵀ / √d_k) · V`
- **Masked:** `softmax(QKᵀ / √d_k + M) · V`
- **Cross:** `Q = X_decoder·W_q`, `K,V = X_encoder·W_k, X_encoder·W_v`
- **Multi-head:** `Concat(head₁ … headₕ) · W_o`

---
