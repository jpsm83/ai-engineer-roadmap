# Generative AI for Everyone — Q&A

Fast-reference notes for Andrew Ng's *Generative AI for Everyone* (DeepLearning.AI).
**Generative AI → how it works → applications → building software → beyond prompting → business → society.**

---

## Generative AI

**Question: What is generative AI?**
AI that produces new content — text, images, audio, video, or code — from instructions. Unlike supervised learning, which outputs a label or number, it outputs rich, open-ended content.

**Question: How does generative AI relate to other kinds of AI?**
Generative AI is a subset of machine learning, which is a subset of AI. Not all AI is generative: supervised learning predicts labels or numbers; generative AI creates content.

**Question: What is a large language model (LLM)?**
A model trained on huge amounts of text to predict the next word/token. Repeated prediction generates essays, answers, summaries, translations, and more.

**Question: How does an LLM generate text?**
Given a prompt, it repeatedly predicts the most likely next token from patterns learned in training; repeating this produces a full response.

**Question: What does it mean that an LLM was trained on the internet?**
LLMs learn from a very large body of public text and other data. They capture broad knowledge and language patterns but can absorb biases, outdated information, and errors, and know only what was in training data (plus later additions).

**Question: What is a token?**
A chunk of text — often a word or part of a word — processed by the model. Models have a maximum context (token limit) for input and output.

**Question: What is the knowledge cutoff?**
The date after which information was not in a model's training data. Models may not know later events unless given them in the prompt or able to search the web.

---

## How it works

**Question: What are the key building blocks?**
Large-scale training data, a neural network architecture (the Transformer underlies most modern LLMs), massive compute, and an objective such as next-token prediction. After pretraining, models are fine-tuned and aligned with human feedback.

**Question: What is self-supervised learning for language models?**
Learning from the data itself by predicting hidden parts (e.g., the next word) — no human labels required, so training can use enormous unlabeled text.

**Question: What is fine-tuning?**
Further training a pretrained model on a smaller, targeted dataset to improve a task or style (e.g., being a helpful assistant or following a company format).

**Question: What is RLHF (Reinforcement Learning from Human Feedback)?**
Reinforcement Learning from Human Feedback: humans rank outputs, and the model is trained to produce preferred outputs — making it more helpful, harmless, and honest.

**Question: What is a hallucination?**
When a model confidently states something false or made up. Because it generates plausible text, it can produce incorrect facts, fake citations, or invented details.

**Question: What are LLM limitations?**
Hallucinations, knowledge cutoffs, limited context, inconsistent reasoning, bias, inability to verify truth reliably, and sensitivity to prompt phrasing.

**Question: Why can the same prompt give different answers?**
Generation is partly random (sampling). **Temperature** controls randomness: higher = more varied/creative; lower = more deterministic.

---

## Applications

**Question: What are common writing uses of generative AI?**
Drafting emails, reports, and essays; summarizing long documents; translating; editing and proofreading; brainstorming; rewriting in a different tone.

**Question: What are common reading and analysis uses?**
Summarizing reports, extracting key points, classifying text (sentiment, spam), answering questions about a document, and comparing documents.

**Question: What are common chat and assistant uses?**
Customer support bots, Q&A over a knowledge base, tutoring, coding assistants, and general productivity assistants.

**Question: What are common image uses?**
Text-to-image generation, editing, upscaling, product and design mockups, and illustrations.

**Question: How does a chatbot differ from RAG?**
A chatbot is an interface to an LLM. **Retrieval-augmented generation (RAG)** retrieves relevant documents (e.g., from a company knowledge base) and puts them in the prompt so answers are current and source-grounded.

**Question: What is prompt engineering?**
Writing clear, specific instructions to get better results: give context, specify format, provide examples, and iterate.

**Question: What makes a good prompt?**
Be specific about the task, provide relevant context, state the desired output format, give examples when helpful, and specify constraints (length, tone, audience).

**Question: What is few-shot prompting?**
Including a few examples of the desired input/output behavior so the model imitates the pattern.

**Question: What is chain-of-thought prompting?**
Asking the model to reason step by step before answering, which can improve a hard task on a model that answers in one pass. On a model that already reasons, that phrase adds little and can hurt.

**Question: Why should a human review model outputs?**
Outputs can be wrong, biased, or inappropriate. A human should verify facts, check tone, and confirm requirements.

**Question: What is a good workflow for using generative AI at work?**
(1) Define the task and success criteria, (2) write a clear prompt with context and format, (3) generate a draft, (4) review and edit, (5) iterate on the prompt, (6) own the final result.

---

## Building software

**Question: How can developers call an LLM from software?**
Through APIs that send a prompt and return generated output. The application controls the prompt, processes the response, and integrates it.

**Question: What are the main ways to build with LLMs?**
(1) Prompt engineering on a hosted model, (2) RAG to ground answers in your data, (3) fine-tuning on your data, (4) training or using specialized models.

**Question: What is an LLM API?**
An interface that lets code call a model over the network — send input (prompt + parameters), receive output (text or data) — without hosting the model.

**Question: What is a system prompt?**
Instructions set by the application defining the assistant's role, rules, and behavior, separate from the user's message.

**Question: What drives cost and latency in an LLM app?**
Token usage (cost grows with input + output length), model choice (larger = costlier and slower), context size, caching, and calls per user action.

**Question: What is an evaluation (eval)?**
A systematic way to measure output quality — e.g., a test set of prompts with expected criteria, graded by humans or a model. Essential because outputs are open-ended and change when prompts/models change.

**Question: How do you make LLM outputs reliable in production?**
Clear prompts and system instructions, RAG with trusted sources, output validation and parsing, guardrails, human review for high-stakes cases, and continuous evals.

---

## Beyond prompting

**Question: What does "beyond prompting" mean?**
Moving from simple prompts to more capable systems — RAG, fine-tuning, tool use, agents, and specialized models.

**Question: How does RAG work?**
(1) Store documents in a searchable index (often with embeddings), (2) retrieve relevant chunks for a query, (3) insert them into the prompt, (4) answer using that context. This reduces hallucinations and enables answers about private or recent data.

**Question: What is an embedding?**
A numeric vector representing the meaning of text (or images). Similar meanings have similar vectors, enabling semantic search and clustering.

**Question: What is fine-tuning used for?**
Adapting a model to a specific style, format, domain, or behavior — especially when prompting and RAG are not enough. Requires a curated dataset.

**Question: When should you use RAG vs. fine-tuning?**
RAG for specific or changing knowledge; fine-tuning to change behavior, style, or format consistently. They are often combined.

**Question: What is tool use / function calling?**
Letting the model call external tools — calculators, databases, search, APIs — to take actions and access accurate information beyond training data.

**Question: What is an AI agent?**
A system where an LLM plans and takes multiple steps, using tools and observations to reach a goal, often with autonomy and iteration.

**Question: What are the risks of AI agents?**
Errors compounding across steps, unintended actions, security concerns, cost, and the need for oversight, permissions, and limits.

**Question: What are guardrails?**
Constraints and checks keeping a system safe and on-task — input/output filtering, allowed-tool lists, content policies, and human approval for sensitive actions.

**Question: Why does data privacy matter when using generative AI?**
Inputs may contain sensitive data. Teams should understand the provider's data handling, avoid sending confidential data to untrusted tools, and follow company and legal policy.

---

## Business

**Question: How do you find good generative AI use cases?**
Look for tasks that are (1) valuable, (2) feasible with current technology, (3) low-risk to start, and (4) measurable. Start with high-value, low-risk internal productivity, then expand.

**Question: How should a company prioritize generative AI projects?**
Score by business value and technical feasibility; pick concrete, well-scoped pilots with clear success metrics, then scale what works.

**Question: What are typical business applications?**
Customer support automation, marketing content, sales assistance, software development, document processing, internal knowledge search, and data analysis.

**Question: How does generative AI affect productivity?**
It automates and accelerates drafting, summarizing, coding, and analysis, freeing people for judgment, creativity, and relationships — an assistant or copilot.

**Question: What is a company AI strategy?**
A plan for where and how AI creates value: choosing use cases, building skills and infrastructure, setting governance, measuring impact, and scaling responsibly.

**Question: What organizational factors make generative AI succeed?**
Executive sponsorship, clear goals and metrics, cross-functional teams, data quality and access, training, change management, and a culture of experimentation.

**Question: When should a company build vs. buy generative AI?**
Build for control, differentiation, and higher cost and effort; buy existing tools and APIs for speed, lower cost, and less control. Many teams buy first and customize where it matters.

**Question: What are common pitfalls in generative AI projects?**
Vague or low-value use cases, ignoring data quality, underestimating change management, skipping evaluation, and overpromising without safety and review processes.

**Question: Why is generative AI called a general-purpose technology?**
Like electricity or the internet, it can improve many tasks and industries. Impact comes from broad adoption and workflow integration, not from one application.

**Question: How should companies measure ROI (return on investment) on generative AI?**
Measure concrete outcomes — time saved, cost reduced, quality improved, revenue gained — in pilots before scaling. Balance quick wins with long-term transformation.

---

## Society

**Question: What are the main societal benefits of generative AI?**
Productivity, better access to information and assistance, faster scientific and medical progress, improved education and tutoring, and new creative tools.

**Question: What are the main societal risks of generative AI?**
Misinformation and deepfakes, bias and fairness issues, job displacement, privacy and surveillance, concentration of power, security risks, and environmental compute costs.

**Question: What is a deepfake?**
Synthetic media (image, audio, video) convincingly depicting people or events that did not happen; can spread misinformation and harm reputations.

**Question: How does generative AI raise bias and fairness concerns?**
Models learn from data containing stereotypes and inequality, so outputs can be biased. Mitigation needs careful data, evaluation, and human oversight.

**Question: How might AI affect jobs?**
It automates parts of many jobs, changing tasks rather than simply replacing whole roles; demand grows for judgment, oversight, domain expertise, and working with AI, and new roles appear.

**Question: How does automation differ from augmentation?**
Automation replaces a task; augmentation helps a person do it better or faster. Much generative AI impact is augmentation, though some tasks are automated.

**Question: How should generative AI risks be managed?**
Awareness and education, human review for high-stakes decisions, transparency about AI use, content provenance and labeling, security practices, regulation and policy, and ongoing evaluation.

**Question: What is responsible AI?**
Designing and deploying AI that is safe, fair, transparent, accountable, privacy-respecting, and aligned with human values throughout its lifecycle.

**Question: How should individuals prepare to work with generative AI?**
Learn how the tools work and their limits, practice on real tasks, develop judgment and verification skills, and stay current as the technology evolves.

**Question: How can leaders build a healthy generative AI culture?**
Encourage experimentation within guardrails, train staff, share best practices, set clear policies for data and output use, and celebrate measurable wins while watching for risks.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Generative AI | AI that creates new content (text, images, audio, code) |
| LLM | Large language model trained to predict the next token |
| Prompt | Instruction/input given to a model |
| Prompt engineering | Crafting prompts for better results |
| Token | A chunk of text a model processes |
| Hallucination | Confidently stated but false output |
| Knowledge cutoff | Date after which a model has no training data |
| Embedding | Vector representation of meaning |
| RAG | Grounding answers in retrieved documents |
| Fine-tuning | Further training on a targeted dataset |
| RLHF | Learning from human preferences to align behavior |
| Agent | LLM that plans and acts, often using tools |
| Guardrails | Constraints and checks that keep systems safe |
| Deepfake | Synthetic media falsely depicting people or events |
| Responsible AI | Safe, fair, accountable AI |

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
