# Finetuning Large Language Models — Q&A

Fast-reference notes for Sharon Zhou's *Finetuning Large Language Models* (DeepLearning.AI).
**Why finetune → where it fits → instruction finetuning → data preparation → training → evaluation → getting started.**

---

## Part 1 — Why Finetune

### Finetuning vs. prompting and RAG

**Question: What is finetuning?**
Continuing to train a pretrained LLM on your own data so its weights change. The model learns patterns from your examples instead of only receiving them in the prompt.

**Question: How does finetuning differ from prompt engineering?**
Prompt engineering changes the input and leaves the weights untouched; finetuning changes the weights themselves. Prompting is cheap and reversible, while finetuning is slower and produces a new model artifact.

**Question: How does finetuning differ from RAG?**
**RAG** retrieves external documents at inference and puts them in the prompt; finetuning bakes behavior into the weights. RAG is for knowledge that changes; finetuning is for consistent style, format, and task behavior.

**Question: When is finetuning a good fit?**
When you need a specific tone or style, a strict output format, better accuracy on a narrow task, or a smaller, cheaper model that behaves like a larger one. It also helps when prompts have grown long and brittle.

**Question: When should you avoid finetuning?**
When prompt engineering or RAG already meets the bar, when you lack enough clean examples, or when the required knowledge changes frequently. Finetuning is the expensive option, not the default.

**Question: Does finetuning add new knowledge?**
It can, but that is not its strength. Facts injected by finetuning can become stale or hallucinated, so retrieval is the more reliable way to supply current, verifiable knowledge. Finetuning is primarily a behavior tool — tone, structure, refusal style, and reasoning pattern.

---

## Part 2 — Where Finetuning Fits In

### The adaptation spectrum

**Question: What is the spectrum of model adaptation?**
Prompt engineering → RAG → finetuning → pretraining, in increasing order of data, compute, and commitment. Cheaper options should be tried first.

**Question: What is pretraining?**
Training a model from scratch on massive general text to learn language and world patterns. It is enormously expensive and is not how you adapt a model you already have.

**Question: How does finetuning differ from pretraining?**
Pretraining starts from random weights on broad data; finetuning starts from a pretrained model on a smaller, targeted dataset. The model already understands language, so you only teach the new behavior, which cuts the data and compute required.

**Question: Are RAG and finetuning mutually exclusive?**
No — they are complementary. A common production pattern retrieves current facts with RAG and uses finetuning to enforce response style and format.

**Question: Should you finetune a base model or an instruction-tuned model?**
A base model only predicts the next token; an instruction-tuned model has already learned to follow directions. Start from a current checkpoint that already has the behavior you want to keep, and take the id from the provider's model list.

---

## Part 3 — Instruction Finetuning

### Instruction tuning and PEFT

**Question: What is instruction finetuning?**
Training on pairs of an instruction and a desired response so the model learns to follow that kind of request. It is a form of supervised finetuning (SFT).

**Question: What does an instruction example contain?**
A request and the desired response, as a `messages` list or a prompt-completion pair. The trainer applies the model's chat template to conversational examples.

**Question: Why use a prompt template?**
Use the model's chat template, the same way at training and at inference. A hand-written `### Question:` / `### Answer:` block or an `[INST]` wrapper is an older pattern.

**Question: What is full finetuning?**
Updating every weight and saving a full checkpoint.

**Question: What is parameter-efficient finetuning (PEFT)?**
Freezing most of the base model and training a small set of added parameters. It cuts memory and storage and lets many task adapters share one base model.

**Question: What is LoRA?**
**Low-Rank Adaptation** — a PEFT method that trains two small matrices whose product is added to selected weight matrices. Only the adapters are trained and saved, so the base model stays frozen.

**Question: Why does freezing the base model help?**
It reduces trainable parameters, GPU memory, and training time, and lowers the risk of damaging the model's general abilities. The adapters are small files that can be swapped per task.

---

## Part 4 — Data Preparation

### Building the dataset

**Question: Why is data preparation so important?**
The model learns exactly what the examples teach, so quality dominates. Bad, inconsistent, or duplicated data produces a worse model no matter how long you train.

**Question: How much data is needed?**
Often hundreds to a few thousand high-quality examples for a narrow task. Quality and coverage matter more than raw volume; more data helps only when it is clean and relevant.

**Question: What makes an example high quality?**
It is accurate, relevant to the target task, consistent in format, and representative of real inputs. Remove duplicates, contradictions, and low-effort responses.

**Question: How should the data be split?**
Hold out a test portion before you judge the model, and do not use it to fit the weights. Use a validation split to tune, and report the final result on the untouched test split.

**Question: Why must the format match at inference?**
The model learns the exact prompt structure it saw during training. A different template at inference shifts the input distribution and degrades output.

**Question: What happens during tokenization?**
The model's tokenizer turns text into ids. If it has no pad token, set the pad token to the end-of-sequence token, and truncate to the model's maximum length so the response still fits.

**Question: What is a common data pitfall?**
**Leakage** — validation or test examples appearing in training. It inflates scores and hides real generalization problems.

---

## Part 5 — Training Process

### Training the model

**Question: What are the steps to train?**
(1) Load the tokenizer and a causal language model from a current checkpoint. (2) Put examples in a `messages` list or a prompt-completion pair. (3) Train with TRL's `SFTTrainer`. (4) Save the full checkpoint or the adapter. A plain Hugging Face `Trainer` is the older general trainer.

**Question: What loss does instruction finetuning use?**
Causal language modeling loss — the negative log-likelihood of each next token given the preceding tokens. The model learns to predict the response token by token.

**Question: Should loss be computed on the instruction tokens?**
The useful signal is the response. On a prompt-completion dataset, TRL's `SFTTrainer` computes loss on the completion only (`completion_only_loss` defaults to true); on a conversational dataset, set `assistant_only_loss=True` so user turns are ignored. Copying every token into `labels` is the older pattern.

**Question: What are the key training hyperparameters?**
Learning rate, epochs, batch size, and gradient accumulation. For LoRA, also rank and alpha. Judge them by validation loss and sample quality, not by a fixed step count.

**Question: What learning rate is appropriate?**
Use a small rate for a full finetune so the model adapts without forgetting, and a higher rate for LoRA because only the new adapters train. Too high destabilizes training; too low barely changes behavior.

**Question: How many epochs should you train?**
Often one pass is enough. More epochs raise the risk of overfitting on a small dataset. Stop when validation loss or sample quality stops improving.

**Question: What is overfitting and how do you spot it?**
The model memorizes training examples instead of generalizing. Training loss keeps falling while validation loss flattens or rises.

**Question: What should you monitor during training?**
Training and validation loss curves, plus sample generations. Falling training loss with worsening samples signals a problem even when the number looks good.

**Question: What is a checkpoint?**
A saved snapshot of the weights or of the adapter. Save during training so you can return to the best point, and keep the base model id next to an adapter so you can load them together.

**Question: What does LoRA change during training?**
Only the adapter matrices receive gradients; the base weights stay frozen. The saved artifact is the small adapter, not a full model copy.

---

## Part 6 — Evaluation and Iteration

### Evaluating finetuned models

**Question: Why is evaluation essential?**
Lower training loss does not prove better behavior on real inputs. Evaluation shows whether the model actually improved and whether it regressed elsewhere.

**Question: How should a finetuned model be evaluated?**
Compare generations on held-out examples with the untuned model and with a prompted or RAG baseline. Automatic scores and human review answer different questions; use both.

**Question: What metrics are used?**
Exact match when the output must equal a target string, plus a task metric and human review for tone, usefulness, and safety. A general benchmark can show whether unrelated ability dropped, but the decision metric is the one tied to your task.

**Question: Why is human evaluation important?**
It catches tone, usefulness, and failure modes that automatic metrics miss. A model can score well and still be unhelpful or unsafe in practice.

**Question: What is the right baseline?**
The best cheaper alternative — usually the same model with prompt engineering or RAG. If finetuning does not beat it, the added cost is not justified.

**Question: How do you detect catastrophic forgetting?**
Test the finetuned model on general tasks and held-out inputs, not just the target task. A drop in unrelated abilities means the update was too aggressive.

**Question: How should you iterate after a finetuning run?**
Improve the data first, then adjust hyperparameters, then consider a different model or LoRA settings. Data fixes usually beat hyperparameter tuning.

**Question: When should you stop iterating?**
When the model reliably clears the evaluation bar on the test set and further work costs more than it gains. Ship, monitor, and retrain when data or requirements change.

---

## Part 7 — Getting Started

### Practical considerations

**Question: How should a beginner start?**
Pick one narrow, high-value task, gather a small clean dataset, and establish a baseline with prompting or RAG first. Then finetune and compare against that baseline.

**Question: When should you use a managed service vs. self-hosted training?**
Managed platforms handle infrastructure and are faster to start; self-hosting gives control and can be cheaper at scale. Choose based on data sensitivity, budget, and team skills.

**Question: What costs should you expect?**
GPU compute for training, storage for datasets and checkpoints, and ongoing inference cost. Evaluation and data cleaning usually take more effort than the training run itself.

**Question: What privacy issues arise?**
Training data may contain sensitive information that the model can memorize or leak. Anonymize or redact data and confirm the provider's handling before uploading it.

**Question: What maintenance does a finetuned model need?**
Retrain when the data, the requirements, or the base model change, and watch for drift and regressions.

**Question: What ethical risks should be checked?**
Bias inherited from training data, unsafe outputs, and overconfident wrong answers. Evaluate for fairness and safety and keep human oversight for high-stakes use.

**Question: What is the most common mistake?**
Finetuning before prompting or RAG works, or training on too little or too noisy data.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Finetuning | Further training a pretrained model on your own data |
| Prompt engineering | Shaping the input without changing weights |
| RAG | Retrieving external knowledge into the prompt at inference |
| Pretraining | Training a model from scratch on massive general data |
| Instruction finetuning | Training on instruction → response pairs |
| SFT | Supervised finetuning on labeled input/output examples |
| Instruction example | A request paired with the desired response |
| Chat template | The model's framing of turns, used the same way at train and inference |
| `SFTTrainer` | TRL trainer for supervised finetuning, including LoRA |
| `assistant_only_loss` | Compute loss on assistant turns, not on the user prompt |
| Exact match | The output string equals the target string |
| Full finetuning | Updating all model weights |
| PEFT | Training only a small set of added parameters |
| LoRA | Low-rank adapters added to frozen weights |
| Adapter | Small trained file that modifies a frozen base model |
| Causal LM loss | Next-token negative log-likelihood |
| Tokenization | Splitting text into tokens, with truncation and padding |
| Train/validation/test split | Data portions for fitting, tuning, and final scoring |
| Leakage | Test or validation data accidentally used in training |
| Overfitting | Memorizing training data instead of generalizing |
| Catastrophic forgetting | Losing general skills after aggressive finetuning |
| Checkpoint | Saved snapshot of a model or adapter |
| Baseline | The cheaper model/prompt/RAG system to beat |
| Human evaluation | Human review of output quality and safety |

---

## Formulas

- **Causal LM loss:** `L = -Σ log P(token_t | token_<t)`
- **LoRA update:** `W' = W + (α/r) · B · A`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
