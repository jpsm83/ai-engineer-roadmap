# Sarvam AI — AI Engineer — Q&A

Fast-reference answers for the Sarvam AI Engineer interview.
**Transformer architecture → multilingual LLMs → speech → production inference.**

Speak the first sentences. Use the diagram or the code when the interviewer asks you to go deeper.

---

## Round 1 — AI and ML technical

### Transformer architecture

**Question: What is the architecture of a Transformer, and how do self-attention and multi-head attention work?**
A **Transformer** maps a sequence to a sequence with stacked blocks. Each block is **multi-head self-attention**, then a position-wise feed-forward network. A residual add and a layer norm wrap each sub-layer. Current LLMs use **pre-norm** (norm before the sub-layer). The 2017 design used post-norm and added sinusoidal position vectors to the token embeddings. Decoder LLMs now usually use **rotary position embeddings (RoPE)**: Q and K are rotated by position inside attention, so the dot product depends on relative distance.

**Self-attention** lets every token look at every other token in one step. For queries `Q`, keys `K`, and values `V`:

`Attention(Q, K, V) = softmax(Q Kᵀ / √d_k) V`

`Q`, `K`, and `V` are linear projections of the same input. The scale `√d_k` keeps the dots from growing with dimension, which would make softmax saturate. A **causal mask** sets future positions to `-∞` before the softmax, so a decoder token cannot see future tokens. Masked positions must be `-∞`, not `0`. A `0` would still receive probability mass.

**Multi-head attention** runs `h` attentions in parallel, each with its own projection. Head `i` is `Attention(Q W_i^Q, K W_i^K, V W_i^V)`. Heads are concatenated and multiplied by `W^O`. One head can track syntax while another tracks a name. `d_k` is usually `d_model / h`.

```mermaid
flowchart TD
  X[Token states] --> N1[Layer norm]
  N1 --> QKV[Project Q, K, V per head]
  QKV --> ATT["softmax of Q K transpose over square root of d_k, then times V"]
  ATT --> MIX[Concatenate heads and project]
  MIX --> R1[Add residual]
  R1 --> N2[Layer norm]
  N2 --> FFN[Feed-forward: expand, nonlinearity, project back]
  FFN --> R2[Add residual]
  R2 --> NEXT[Next block or output head]
```

### Encoder-only, decoder-only, and encoder-decoder

**Question: What is the difference between encoder-only, decoder-only, and encoder-decoder models?**
The difference is which context each token may use, and whether the model generates.

- **Encoder-only** (BERT and modern embedding models): every token sees the full sequence. Train with a masked-token loss. Use it to classify or to embed a passage. It does not generate token by token.
- **Decoder-only** (GPT, Llama): each token sees only itself and the past, via a causal mask. Train with next-token prediction. This is the standard LLM. Generation reuses the past keys and values.
- **Encoder-decoder** (the original Transformer, T5, Whisper): a bidirectional encoder reads the source. A causal decoder writes the target and uses **cross-attention** into the encoder states. Use it when input and output are different sequences: translation, summarization, speech to text.

```mermaid
flowchart LR
  subgraph encOnly [Encoder-only]
    A1[Full sequence in] --> A2[Label or embedding out]
  end
  subgraph decOnly [Decoder-only]
    B1[Past tokens only] --> B2[Next token]
  end
  subgraph encDec [Encoder-decoder]
    C1[Source] --> C2[Encoder]
    C2 --> C4[Cross-attention]
    C3[Target so far] --> C5[Decoder]
    C5 --> C4
    C4 --> C6[Next target token]
  end
```

### Multilingual LLMs for Indian languages

**Question: How would you build a multilingual LLM that supports multiple Indian languages?**
Continue pretraining a strong base on a balanced mix of those languages, with a tokenizer that was trained on the same mix. Training from scratch is justified only when you control a very large Indic corpus and the compute to match a frontier run.

1. **Tokenizer.** Train SentencePiece (Unigram or BPE) on native script, romanized text, and code-mixed text. Normalize to Unicode NFC first. A vocabulary fit on English splits Indic scripts into bytes.
2. **Data.** Mix trusted web text, books, and parallel text. Drop boilerplate. Keep English in the mix so the base skills survive. Include code-mixed lines (Hindi-English, Telugu-English), because that is how people type and talk.
3. **Sampling.** If you sample a language in proportion to its size, Hindi and English dominate. Sample with `p_l ∝ n_l^α` and `α < 1` so smaller languages appear more often, without throwing away the high-resource data.
4. **Train.** Continued pretraining with the original next-token loss. Then supervised fine-tuning on native instructions. Translated instructions are a start; native answers matter more, because translation has its own style.
5. **Prove it per language.** A single average score hides a model that is good at Hindi and weak at Malayalam or Odia.

### Low-resource languages

**Question: What challenges arise when training LLMs on low-resource languages?**
There is too little clean text, and the text you do have is a biased slice of the language.

- Crawls are noisy: boilerplate, religious text, and copied English. Cleaning can delete the language by accident.
- Many Indian languages are morphologically rich, so one lemma has many surface forms and a fixed vocabulary covers fewer words.
- Scripts differ (Devanagari, Tamil, Telugu, Bengali, Perso-Arabic for Urdu). An English tokenizer spends the context window on bytes. Measured on FLORES-200, GPT-4’s `cl100k_base` used about 8× as many tokens as English across ten Indian languages, and about 13× on Malayalam.
- Spoken language, dialect, and romanized spelling diverge from the formal text the model sees.
- In a joint training mix, the large languages win. Related-language transfer helps (Hindi toward Bhojpuri) and can also overwrite the smaller language.
- Instruction and preference data are scarcer than raw text, so the model stays a weak follower in that language even after pretraining.
- Public test sets are thin, so you can ship a regression and not see it. Hold out native text before training and score each language on its own.

### Tokenization

**Question: What is tokenization, and how does it affect Indian languages and code-mixed text?**
**Tokenization** cuts text into the integer ids the model embeds. Modern LLMs use subwords: **byte-pair encoding (BPE)** or **Unigram**, often via SentencePiece. A word can be one token or many. **Fertility** is tokens per word (or per byte). Higher fertility means less text fits in the context window, higher cost, and a harder prediction problem, because the model must reassemble a word it never saw whole.

English-heavy BPE merges fail on Indic scripts, so characters fall through to single bytes. Dravidian scripts are hit hardest. Code-mixed text is worse in a second way: a line like “meeting ki timings cheppu” mixes English with Telugu words and often with Telugu script in the same sentence. A tokenizer trained on only one of those will fragment the other. Train the vocabulary on native, romanized, and code-mixed text, then compare bytes-per-token per language before you spend a pretraining run. Unigram tends to need slightly fewer tokens than BPE on Indic text. A bigger vocabulary lowers fertility and raises the cost of the embedding and output matrices.

### Pre-training, SFT, and RLHF

**Question: What is the difference between pre-training, supervised fine-tuning (SFT), and RLHF?**
They teach different things, in that order.

- **Pre-training** predicts the next token on raw text. The model learns language and facts. It does not reliably follow an instruction.
- **Supervised fine-tuning (SFT)** trains on prompt–answer pairs written or approved by people. The loss is still next-token, but only the answer side is the target. The model imitates a helpful format.
- **RLHF** (InstructGPT) then aligns the model to preferences. People rank several answers. A **reward model** is trained so the preferred answer scores higher: `log σ(r(x, y_win) − r(x, y_lose))`. **PPO** then maximizes that reward minus a KL penalty back toward the SFT model, so the policy does not drift into nonsense the reward model never saw.

**Direct preference optimization (DPO)** is the usual cheaper alternative. It trains on the same chosen/rejected pairs and never builds a reward model or runs an online RL loop. Use PPO or a newer online method when the reward is an external checker (tests, a constraint). Use DPO when you have a fixed set of preference pairs and need a stable run.

```mermaid
flowchart LR
  PT[Pre-training on raw text] --> SFT[SFT on good answers]
  SFT --> PREF[People rank answers]
  PREF --> RM[Reward model]
  RM --> PPO[PPO with a KL penalty to SFT]
  PREF --> DPO[Or DPO directly on the pairs]
```

### LoRA and QLoRA

**Question: How would you fine-tune an open-source LLM using LoRA or QLoRA?**
Freeze the base weights and train a low-rank update. **LoRA** writes a pretrained matrix as `W = W₀ + (α / r) B A`, with `B` shaped `d × r`, `A` shaped `r × k`, and rank `r` much smaller than `d` or `k`. `A` starts random and `B` starts at zero, so training begins at the original model. The original paper adapted attention projections, often `W_q` and `W_v`. A small `r` (8 to 64) is the usual starting point. After training you can add `BA` into `W₀` and serve with no extra latency.

**QLoRA** does the same on a base that is stored in **4-bit NormalFloat (NF4)** and computed in bfloat16. Only the LoRA weights get gradients. **Double quantization** also compresses the quantization scales (the FP32 scales become FP8), which cuts the scale overhead from about 0.5 bits per parameter to about 0.13. **Paged optimizers** move optimizer state to CPU when a gradient-checkpointing spike would otherwise run out of GPU memory. The QLoRA setup puts adapters on all linear layers. NF4 with double quantization matched 16-bit LoRA on the paper’s MMLU runs, which is the reason to prefer it over plain FP4.

Practical loop: pick a base with a license you can ship, format instructions as the model’s chat template, train with a parameter-efficient library, evaluate on a held-out set in every target language, and save the adapter separately so you can swap tasks without duplicating the base.

### Multilingual evaluation

**Question: How would you evaluate an LLM’s performance across multiple languages?**
Score each language on its own, then take a macro-average. A micro-average, or a test set that is mostly Hindi and English, will call a weak model a success.

- **Generation:** native speakers rate helpfulness, fluency, and faithfulness on the same prompts translated by humans, not only by the model. Include code-mixed prompts.
- **Understanding:** a reading set such as Belebele, and a translation set such as FLORES, reported per language pair.
- **Intrinsic:** held-out perplexity, plus tokenizer fertility, so a “good” score is not an artifact of a shorter token sequence.
- **Behavior:** instruction following, refusal on the same harmful prompt in each language, and format compliance. Safety that works only in English is a failure.
- **Leakage:** overlap between train text and the test set. Public benchmarks are often in the crawl.
- **Production:** sample real traffic per language. A multiple-choice score will not show that the model switches script or answers in English when asked in Tamil.

Report the worst language next to the average. That is the number that decides whether the system is ready.

---

## Round 2 — Speech AI and coding

### Automatic speech recognition

**Question: What is the architecture of an automatic speech recognition (ASR) system?**
**ASR** maps a waveform to text. The classical stack is features, then an acoustic model, then a decoder with a pronunciation lexicon and a language model. Production systems are now end-to-end: the network emits text directly.

A current reference is Whisper. Audio is resampled to 16 kHz, cut into 30-second windows, and turned into an 80-bin log-Mel spectrogram (25 ms window, 10 ms hop). A Transformer **encoder** reads that spectrogram. A Transformer **decoder** generates text tokens one by one, conditioned on the encoder through cross-attention. The decoder also receives a task and language token, so the same model can transcribe or translate.

Two other end-to-end losses matter in interviews:

- **CTC** labels each frame, including a blank, and collapses repeats. It does not model output dependence well by itself, so it is often paired with an external language model.
- A **transducer** (RNN-T) adds a prediction network over previous labels and a joiner. It is the usual streaming design. A **Conformer** encoder (convolution plus self-attention) is the common acoustic front end for streaming ASR.

```mermaid
flowchart LR
  WAV[Waveform] --> FE[Log-Mel spectrogram]
  FE --> ENC[Audio encoder]
  ENC --> DEC[Token decoder]
  DEC --> TXT[Transcript]
```

For a live mic, a voice-activity detector cuts the stream into speech segments before this model runs. The encoder is a one-shot cost per segment. The decoder is autoregressive and is where serving cost and latency go.

### Voice activity detection

**Question: What is voice activity detection (VAD), and how would you implement it?**
**Voice activity detection** labels short frames as speech or not speech. ASR should not run on silence, and a voice assistant needs an endpoint: the user has stopped talking.

Implementation: (1) frame the 16 kHz stream, (2) score each frame, (3) turn the scores into segments. Close a segment after a minimum silence, drop blips shorter than a minimum speech length, and pad both edges so you do not clip the first or last phoneme. Cap segment length so a long utterance is flushed.

Three scorers, in the order you would actually choose:

- A neural VAD such as **Silero** (a small network, speech probability per frame, about 32 ms at 16 kHz). This is the production default. It holds up better in noise.
- **WebRTC VAD**, a Gaussian-mixture model on band energies, 10/20/30 ms frames, aggressiveness 0–3. Tiny and fine in a quiet room. Weak when noise has energy in the speech bands.
- Frame energy. Fine for a unit test. Not a product.

Tune the threshold on audio from the real rooms and microphones, not on clean read speech. A strict threshold drops words. A loose one sends noise to ASR and inflates insertions in word error rate.

### ASR, TTS, and speech translation

**Question: What is the difference between ASR, text-to-speech (TTS), and speech translation?**
They are three directions.

- **ASR** is speech to text in the same language.
- **Text-to-speech (TTS)** is text to a waveform. A modern system encodes text (often as phonemes or tokens), predicts an acoustic representation, and vocodes it to samples. Streaming TTS can start audio before the full sentence is scored.
- **Speech translation** is speech in one language to text, or to speech, in another. A **cascade** is ASR, then machine translation, then optional TTS. You can swap any stage and read the intermediate text. Errors add up: a wrong ASR word is translated faithfully into the wrong meaning. An **end-to-end** speech-translation model maps source audio straight to target text and avoids that hop. It is harder to debug and needs paired speech–translation data.

A voice assistant is a pipeline of these, not one of them: ASR, then a text model, then TTS. Speech translation replaces the text model only when the job is “say what they said, in my language.”

### Code-switching

**Question: How would you handle code-switching, such as a user speaking Telugu and English in the same sentence?**
Do not run a language id that picks one language for the whole utterance. A Telugu-only ASR will mangle the English words, and an English ASR will mangle the Telugu.

Train or pick one multilingual end-to-end ASR on code-mixed speech, and let the decoder emit the mix in one pass. Keep a language token only as a hint, not as a hard constraint. Normalize the transcript before the LLM: Unicode NFC, consistent transliteration if the rest of the stack is romanized, and expansion of numbers. Send the mixed sentence to a multilingual LLM that saw code-mix in fine-tuning. If the LLM is English-only, translate the Telugu spans, or change the LLM. For the spoken reply, use a TTS that accepts both scripts, or synthesize each span in its own voice and concatenate. Span-splitting fails when the switch is in the middle of a clause, so a single multilingual voice is the better default.

Evaluate on code-mixed audio, not on monolingual Telugu plus monolingual English. A model can ace both and still fail the mixed sentence.

### Word error rate

**Question: What is word error rate (WER), and how do you calculate it?**
**Word error rate** is the edit distance between a reference transcript and the hypothesis, divided by the number of reference words.

`WER = (S + D + I) / N`

`S` is substitutions, `D` deletions, `I` insertions, and `N` is words in the reference. `N = S + D + C`, where `C` is correct words. Align with word-level Levenshtein distance, then count. Lower is better. WER can exceed 100% when the hypothesis inserts more words than the reference has.

Reference (N = 6): `the cat sat on the mat`. Hypothesis: `the cat on a mat`. That is one deletion (`sat`) and one substitution (`the` → `a`). `WER = (1 + 1 + 0) / 6 = 0.33`.

Normalize both strings first: case, punctuation, and number style. For Indian languages also normalize Unicode and decide a rule for clitics and compounds, or the metric measures spelling convention. Report **character error rate (CER)** beside WER. CER uses the same formula on characters and is more stable when word boundaries are unclear. Always report per language. A Hindi WER and a Tamil WER are not one number.

### Spectrograms and MFCCs

**Question: What are spectrograms and Mel-frequency cepstral coefficients (MFCCs)?**
A **spectrogram** is the short-time Fourier transform viewed as time × frequency × energy. Speech is cut into overlapping frames (classically 25 ms with a 10 ms hop), each frame is windowed (Hamming), and the FFT magnitude is stored. It still has the pitch harmonics and the full frequency resolution.

**MFCCs** compress one frame of that spectrum into about 12–13 numbers that describe the vocal-tract shape. Per frame: pre-emphasis `y[n] = x[n] − α x[n−1]` with `α ≈ 0.97`, window, power spectrum, a bank of about 20–40 triangular filters spaced on the **mel** scale, log of each band energy, then a DCT. Keep the low-order coefficients. The mel map `2595 log10(1 + f / 700)` is finer at low frequency, where speech cues sit, and coarser at high frequency. The log turns the product of source and filter into a sum. The DCT decorrelates neighboring bands. The 0th coefficient tracks frame energy. Deltas (first and second differences over time) are often appended.

Log-Mel filterbank energies, without the DCT, are what Whisper and most neural ASR systems consume. MFCCs remain the classical input for smaller GMM and early neural acoustic models. Use either as a front end. Do not treat them as interchangeable feature vectors.

### Cosine similarity

**Question: How do you calculate cosine similarity between two embedding vectors in Python?**
**Cosine similarity** is the cosine of the angle between two vectors. It ignores magnitude, which is what you want when embeddings are compared by direction.

`cosine(a, b) = (a · b) / (‖a‖ ‖b‖)`

The result is in `[-1, 1]`. Equal direction is `1`. For retrieval you usually L2-normalize at index time and then use a dot product, which is the same number.

```python
import numpy as np

def cosine_similarity(a, b):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        raise ValueError("cosine similarity is undefined for a zero vector")
    return float(np.dot(a, b) / denom)
```

### Attention in code

**Question: How do you implement a basic attention mechanism in PyTorch?**
Build `Q`, `K`, and `V`, scale the dots by `√d_k`, optionally mask, softmax over the key axis, and multiply by `V`.

```python
import torch
import torch.nn.functional as F

def attention(Q, K, V, causal=False):
    # Q, K, V: (batch, heads, seq, d_k)
    scores = Q @ K.transpose(-2, -1) / Q.size(-1) ** 0.5
    if causal:
        n = scores.size(-1)
        future = torch.triu(
            torch.ones(n, n, dtype=torch.bool, device=scores.device),
            diagonal=1,
        )
        scores = scores.masked_fill(future, float("-inf"))
    weights = F.softmax(scores, dim=-1)
    return weights @ V
```

`masked_fill` with `-inf` is the mask. Softmax then gives those positions weight 0. A row that is entirely `-inf` becomes NaN, so do not mask every key. Multi-head attention is this function on per-head slices, then a concat and a linear layer.

### Python concurrency

**Question: What is the difference between Python generators, asynchronous programming, and multithreading?**
They solve different waits.

- A **generator** is a function that `yield`s. Each call to `next` runs until the next `yield` and pauses. Use it to stream tokens, or to walk a file larger than memory, without building the full list. It is lazy and single-threaded. It does not overlap work.
- **Async** (`async` / `await`, `asyncio`) is cooperative scheduling on one thread. A task gives up the thread at `await` while a socket or a subprocess is pending. Use it for an API that waits on many HTTP calls or streams. It does not run Python bytecode in parallel and does not speed a CPU-bound loop.
- **Threads** (`threading`) share memory. On the default CPython build the **GIL** lets only one thread run Python bytecode at a time, so threads help I/O and do not help pure Python CPU work. NumPy and CUDA release the GIL during the native call, so a thread can wait on a GPU kernel while another thread runs. Since Python 3.14 a **free-threaded** build is officially supported and optional. It is not the default. On that build, Python threads can run in parallel. Check `sys._is_gil_enabled()`.

CPU-bound pure Python still belongs in separate processes. A GPU inference server is usually one process per GPU, async on the request path, and a queue in front of the model.

---

## Round 3 — System design and production engineering

### Production deployment

**Question: How would you deploy a large language model for production inference?**
Serve it with a runtime that does continuous batching and paged KV cache, and put a thin API in front.

1. Choose a server: **vLLM**, **SGLang**, or **TensorRT-LLM**. Do not write your own generate loop for a multi-user service.
2. Quantize only as far as eval allows. FP8 on recent GPUs, or 4-bit AWQ/GPTQ if the card cannot hold FP8/FP16. Re-run the quality set after quantization.
3. Expose a streaming HTTP or gRPC API with auth, per-tenant rate limits, request timeouts, and a max output length.
4. Set readiness to “ready” only after weights are loaded. Use a startup probe long enough for the download.
5. Autoscale copies of the server on queue depth or p95 latency, not on CPU.
6. Load-test two numbers before launch: **time to first token** and **tokens per second** at the concurrency you sold.

Split the system if the product needs retrieval or tools. The model server generates. A separate service owns documents, embeddings, and policy. Ship the prompt template and the model version together so you can roll back both.

### Batching and KV cache

**Question: What are batching, continuous batching, and KV caching?**
**Batching** runs several requests in one forward pass so the GPU’s matrix units stay busy. A **static** batch waits until it is full, pads every sequence to the longest one, and cannot emit a finished request until the whole batch finishes. Padding and stragglers waste the card.

**Continuous batching** (iteration-level scheduling) rebuilds the batch every decode step. A finished request leaves. A queued request joins. Sequences are not padded out to a shared length. This is the default in vLLM and TensorRT-LLM.

The **KV cache** stores the key and value vectors of tokens already computed, for every layer and head. The next token attends to that cache and appends one new pair. Decode then costs one token of compute instead of the whole prefix. The cache is the memory that grows with `batch × layers × heads × sequence × bytes`. Prefill (the prompt) is compute-bound. Decode is memory-bandwidth-bound, because the chip reloads the weights and the cache to emit one token.

**PagedAttention**, used by vLLM, stores that cache in fixed-size blocks that need not be contiguous, like OS pages. The server allocates blocks as tokens arrive instead of reserving the maximum context up front. Waste is limited to the last partial block. That freed memory becomes a larger batch.

```mermaid
flowchart TD
  Q[Waiting requests] --> SCH[Scheduler each step]
  SCH --> PRE[Prefill new prompts]
  PRE --> CACHE[Paged KV cache]
  SCH --> DEC[Decode one token for running requests]
  CACHE --> DEC
  DEC --> CACHE
  DEC --> OUT[Stream finished tokens and free blocks]
```

### Latency and GPU memory

**Question: How would you optimize LLM inference latency and GPU memory consumption?**
Measure prefill and decode separately, then spend effort on the one that breaks the SLO.

Latency:

- Stream tokens. The user-visible wait is time to first token, not the full completion.
- Shorten the prompt: smaller system text, fewer retrieved chunks, a reranker so you do not stuff 20 passages.
- Use **chunked prefill** so a long prompt does not block every decode in the batch.
- **Prefix caching** reuses the KV cache for a shared system prompt.
- **Speculative decoding** drafts several tokens with a small model and verifies them in one pass of the large model. It cuts latency when the draft is often right. It does not reduce the memory of the large model.
- Tensor parallelism splits a model that does not fit on one GPU. It adds communication, so use it to fit the model, not as a default.

Memory:

- Quantize weights (FP8 or 4-bit). Keep a quality gate.
- Quantize the KV cache when sequences are long. That cache, not the weights, is what blows up at high concurrency.
- Paged attention, so you do not reserve max-context for every request.
- Cap concurrent sequences and max new tokens. A timeout that returns a partial answer is better than an out-of-memory kill.
- FlashAttention tiles the attention math so it does not materialize the full `seq × seq` score matrix.

Track GPU memory used by weights versus cache. If weights fit and requests still OOM, the cache is the problem.

### Multilingual voice assistant

**Question: How would you design a real-time multilingual voice assistant that can understand, reason, and respond in Indian languages?**
Stream four stages, and give each a latency budget. Barge-in has to be able to cancel the rest.

```mermaid
flowchart LR
  MIC[Microphone] --> VAD[VAD and endpoint]
  VAD --> ASR[Multilingual streaming ASR]
  ASR --> LLM[LLM with tools and retrieval]
  LLM --> TTS[Streaming TTS]
  TTS --> SPK[Speaker]
  MIC --> BARGE[Barge-in cancels TTS]
```

- **Audio in.** 16 kHz PCM. A neural VAD endpoints the turn and ignores silence. Partial ASR hypotheses can start the LLM before the final transcript if you accept some corrections.
- **ASR.** One model for the Indian languages you support, trained on code-mix. Return transcript, language, and confidence. Do not lock the language for the session. The next turn may switch.
- **Reasoning.** A multilingual LLM. Tools for anything that must be exact: account lookup, search, a database. Retrieval for company facts. The system prompt says: reply in the user’s language and script, keep code-mix if the user used it, and call a tool rather than guess a number. Guardrails run on the text, in that language, not only in English.
- **TTS.** Start speaking the first clause while the model is still generating. Pick the voice from the reply language. On barge-in, stop the vocoder immediately and open the microphone.
- **Failure.** Low ASR confidence: ask a short confirm. Unsupported language: say so in the detected language if you can, else in Hindi and English. Tool failure: a spoken fallback, not a stack trace.

Budget the path end to end. VAD and endpointing are tens of milliseconds. The dangerous waits are ASR finalization, time to first token, and time to first audio sample. Log each of those per language.

### Concurrent inference

**Question: How would you build a scalable inference server supporting concurrent users?**
One GPU process should serve many users. Do not start one model copy per request.

Put a queue in front of a continuous-batching engine. The API is async: it accepts a connection, pushes a request, and streams tokens back. The scheduler decides which requests are in the current prefill or decode step, up to a token budget and a KV-block budget. When the queue passes a limit, reject with a clear “busy” instead of timing out minutes later.

Scale **out** by adding replicas behind a load balancer, one or more GPUs each, the full model on each replica. That raises throughput. It does not make a single request faster. Scale **up** (tensor or pipeline parallelism) only when one replica cannot hold the model. Sticky sessions are unnecessary if the model is stateless. Keep chat history in a store, and send the turns the model needs on each call.

Protect the card: max batch, max sequence, request timeout, and a separate limit per tenant so one client cannot fill the queue. Health-check the GPU, not only the HTTP port. A process can answer `/health` while CUDA is wedged.

### Cloud inference vs. on-device inference

**Question: What are the trade-offs between cloud inference and on-device inference?**
Cloud runs a large model on GPUs you operate. On-device runs a small model on the phone, laptop, or appliance.

| | Cloud | On device |
| --- | --- | --- |
| Model size | Frontier models, tools, retrieval | Models that fit RAM and a latency budget, often 1B–8B, quantized |
| Latency | Network round trip plus queue, then fast tokens | No network. Slow if the model is too big for the chip |
| Privacy | Audio and text leave the device unless you redact | Stays on device. Required for some enterprises |
| Cost | Pay per GPU-hour or per token. Idle capacity costs money | Pay in hardware, battery, and heat. Marginal request is free |
| Updates | Ship a new weight the same day | App or firmware release. Old models linger |
| Quality | Best reasoning and best multilingual coverage | Weaker reasoning. Indian-language quality drops first when you shrink the model |
| Offline | Needs a connection | Works offline |

A practical assistant is hybrid. Wake word, VAD, and a small streaming ASR or intent model run on device. The full multilingual LLM and retrieval run in the cloud when the network is up and the query needs them. Fall back to the on-device model for simple commands when it is not.

### Monitoring

**Question: How would you monitor model quality, latency, throughput, and GPU utilization?**
Four dashboards, with an alert on each that maps to an action.

- **Quality.** Sample production requests per language. Score faithfulness and instruction following with a fixed judge prompt, and run a frozen golden set on a schedule so a judge change does not look like a model change. Track user retries, barge-ins, and thumbs-down. Alert when one language moves and the average does not.
- **Latency.** Time to first token, time per output token, and end-to-end p50/p95/p99. For voice, also time to first audio. Alert on p95 against an SLO, not on the mean.
- **Throughput.** Requests per second, tokens per second in and out, queue wait, and rejection rate. A rising queue with flat tokens/s means the GPU is saturated or stalled.
- **GPU.** Utilization, memory used, memory reserved by the KV cache, and temperature, via DCGM or the vendor exporter. High memory and low utilization during decode is normal. Utilization near zero with a growing queue means the scheduler or the data path is stuck.

Trace one request across ASR, retrieval, the model, and TTS with a single id (OpenTelemetry). Metrics without that trace tell you the system is slow and not which stage.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Self-attention | Each token is a weighted sum of the sequence values, with weights from scaled query–key dots. |
| Multi-head attention | Several self-attentions in parallel, concatenated and projected. |
| Causal mask | Future positions set to `-∞` before softmax so a decoder cannot see them. |
| Encoder-only | Full context in, a label or an embedding out. |
| Decoder-only | Past tokens in, next token out. The standard LLM. |
| Encoder-decoder | Bidirectional source encoder plus a causal decoder with cross-attention. |
| RoPE | Rotary position encoding applied to Q and K inside attention. |
| Fertility | Tokens a tokenizer spends per word or per byte. Higher is worse for Indic text on an English vocabulary. |
| Pre-training | Next-token training on raw text. |
| SFT | Next-token training on prompt–answer demonstrations. |
| RLHF | Reward model on human rankings, then PPO with a KL penalty to the SFT policy. |
| DPO | Preference training on chosen/rejected pairs without a reward model or an RL loop. |
| LoRA | Frozen `W₀` plus a trained low-rank update `(α / r) B A`. |
| QLoRA | LoRA into a 4-bit NF4 base, computed in bfloat16, with double quantization. |
| ASR | Speech to text in the same language. |
| TTS | Text to a waveform. |
| Speech translation | Speech in one language to text or speech in another. |
| VAD | Frame-level speech versus non-speech, used to segment a stream. |
| WER | `(substitutions + deletions + insertions) / reference words`. |
| CER | The same edit rate on characters. |
| Spectrogram | Time × frequency energy from a short-time Fourier transform. |
| MFCC | Log mel-band energies of a frame, compressed with a DCT. |
| KV cache | Stored past keys and values so decode attends without recomputing the prefix. |
| Continuous batching | Add or remove requests at each decode step instead of waiting for a static batch. |
| PagedAttention | KV cache stored in fixed blocks that are allocated as tokens arrive. |
| Prefill | The forward pass over the prompt. Compute-bound. |
| Decode | One new token per step, reading weights and the KV cache. Bandwidth-bound. |
| Time to first token | Wait until the first generated token. The latency users feel. |
| Cosine similarity | Dot product of two vectors divided by the product of their norms. |

---

## Formulas

- **Scaled dot-product attention:** `softmax(Q Kᵀ / √d_k) V`
- **LoRA:** `h = W₀ x + (α / r) B A x`, with `r ≪ min(d, k)`
- **QLoRA:** `Y = X dequant(W_NF4) + X B A`, storage in 4-bit NF4, matmul in bfloat16, gradients only through `A` and `B`
- **Reward-model loss:** `−log σ(r(x, y_win) − r(x, y_lose))`
- **Word error rate:** `WER = (S + D + I) / N`, `N` = words in the reference
- **Cosine similarity:** `(a · b) / (‖a‖ ‖b‖)`
- **Mel frequency:** `2595 log10(1 + f / 700)`

---

*Study aid for the Sarvam AI Engineer interview. Check serving APIs, benchmark figures, and library defaults against current docs before you quote them.*
