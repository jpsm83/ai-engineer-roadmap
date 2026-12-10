# Retrieval Augmented Generation (RAG) — RAG Overview — Q&A

Fast-reference notes for Zain Hasan's *Retrieval Augmented Generation (RAG)* (DeepLearning.AI).
**Missing knowledge → applications → architecture → next-token generation → retrieval → the augmented call.**

---

## Part 1 — Retrieval augmented generation

**Question: What is retrieval augmented generation?**
**Retrieval augmented generation (RAG)** answers by retrieving passages from an external collection and then asking a language model to write from those passages. The model still generates the words. The collection supplies facts that are not stored in its weights.

**Question: When can the model answer without retrieval?**
A general question whose facts were in the training text can be answered from the model alone. Retrieve when the facts are private, recent, or too narrow to have been in that text. The model can still be wrong on a familiar topic; retrieval is how you supply facts that live outside it.

**Question: What information is missing from a trained model?**
Three kinds of text never enter the weights: confidential databases, material that was rarely published, and anything that appeared after training. The model still produces a fluent reply, so the missing text has to be placed in the prompt for this request.

**Question: Why put that text in the prompt instead of retraining?**
The prompt is the input for this request, so the new passages affect the reply immediately. Updating the **knowledge base**, the collection those passages come from, keeps later answers current without another training run.

---

## Part 2 — Applications

**Question: Where is RAG used?**
Use it wherever the reply must follow a collection you control. The usual cases are (1) a codebase, so generated code matches that project's interfaces and style, (2) company manuals, policies, and product facts, (3) private professional sources such as case files or clinical references, (4) web results that a short summary should follow, and (5) a person's own messages, mail, and calendar.

---

## Part 3 — Architecture

**Question: What happens between the question and the reply?**
A RAG call (1) sends the question to a **retriever**, (2) searches the knowledge base, (3) builds an **augmented prompt** from the question plus the returned passages, and (4) sends that prompt to the model. A plain call skips the retrieval and sends the prompt straight to the model. The person still sees one question and one reply, after a wait for that retrieval.

**Question: What is an augmented prompt?**
The question with the retrieved passages written into it, and a short instruction to answer from those passages. Attach each passage's source when the reply should say where a claim came from.

**Question: What do you gain from the extra step, and what does it cost?**
**Grounding** makes the reply follow passages the model had not memorized, and those passages are the sources you can cite. You pay retrieval latency, a dropped passage never reaches the model, and the work stays split: the retriever selects the text and the model writes the reply.

---

## Part 4 — Language models

### Next-token prediction

**Question: How does a language model produce text?**
It predicts the next token. Given the tokens so far, it assigns a probability to every entry in its vocabulary and picks one. A **token** is a piece of text, such as a word, part of a word, or a punctuation mark, and a rare or long word splits into several tokens.

**Question: What does autoregressive generation mean?**
**Autoregressive** generation appends the chosen token and predicts again, so each new token is conditioned on everything already in the prompt and on the tokens just written. When sampling is on, the same prompt can finish differently on the next call.

**Question: Where does the model's knowledge come from?**
Training shows the network a large text collection and updates its parameters so those next-token predictions match the collection. The finished model has stored which tokens tend to follow which, which is why familiar topics come out fluently.

### Hallucination and the context window

**Question: Why does a model hallucinate?**
A **hallucination** is a fluent statement that is false. Training rewards probable text, so a gap still produces a likely-sounding continuation. RAG writes the relevant passages into the prompt so that continuation can follow them.

**Question: Why does the retriever withhold most of the collection?**
The **context window** is the maximum token count for the prompt plus the completion, and that number is on the current model card. Each new token is computed from the tokens already in the window, so spare passages add compute and can push the useful ones aside, while keeping only the single best passage can drop a second fact the question needs.

---

## Part 5 — Information retrieval

**Question: What does the retriever do?**
It reads the question, searches an **index** of the knowledge base, and returns the passages most likely to help. The index is the organized form of the collection that makes that search fast. The same job is older than language models: a search engine ranks pages, and a relational database returns the rows that match a filter.

**Question: How are passages ranked?**
The retriever gives each document a **similarity score** against the question and sorts by that score. An **embedding** is the numeric vector for a text: embed the question with the same model used for the stored documents, then rank by **cosine similarity**, `np.dot(q, d) / (np.linalg.norm(q) * np.linalg.norm(d))`. Keep the **top-k** scores.

**Question: Why is the number of passages a setting you measure?**
A large k fills the window with weak matches. A k of one drops a useful passage that ranked just behind the winner. The ranking is imperfect, so change k, inspect which passages arrive, and keep the value that answers the questions you care about.

**Question: Which store holds the collection?**
Use the relational database you already have when the question maps to filters and rows. Use a **vector database** when the search is similarity over embedding vectors, which is the store built for that ranking.

---

## Part 6 — Prompt augmentation

**Question: How do you call the chat model?**
Install the Together SDK with `pip install together`. `Together()` reads `TOGETHER_API_KEY`, and `chat.completions.create` takes a model id from Together's current chat list plus a `messages` list. The reply text is `response.choices[0].message.content`.

**Question: How do you send that call with the OpenAI SDK?**
Construct `OpenAI` with `api_key` set from `TOGETHER_API_KEY` and `base_url="https://api.together.ai/v1"`, then call `chat.completions.create` the same way. Helpers that still post to `api.together.xyz` are on the older host.

**Question: How do you keep earlier turns?**
Each request stands alone, so resend the conversation in `messages`. Use `system` for standing instructions, `user` for the person's text, and `assistant` for earlier replies. The question for this turn is a `user` message.

**Question: How do you turn records into passages?**
Render each retrieved record as one text block that states the fields the answer needs, and include its source when you want a citation. Separate blocks with a blank line. A field you leave out of the block cannot affect the reply.

**Question: How do you build the augmented prompt?**
Join those blocks and send them with the question. Put the instruction to answer only from the passages, and to say when they lack the answer, in a `system` message, and put the passages plus the question in the `user` message. One `user` message that already contains the instruction, the passages, and the question works as well.

```python
from together import Together

client = Together()  # reads TOGETHER_API_KEY

def augmented_prompt(question: str, passages: list[str]) -> str:
    context = "\n\n".join(passages)
    return f"Passages:\n{context}\n\nQuestion: {question}"

response = client.chat.completions.create(
    model=model,  # id from Together's current chat model list
    messages=[
        {
            "role": "system",
            "content": "Answer using only the passages. If they lack the answer, say so.",
        },
        {"role": "user", "content": augmented_prompt(question, passages)},
    ],
    temperature=0,
)
answer = response.choices[0].message.content
```

**Question: Which sampling settings fit a grounded answer?**
Set **temperature** to `0`. Together documents that value as always choosing the highest-probability token, so leave `top_p` at its default when you set it. Set `max_tokens` to the longest reply you will accept, and raise it when answers stop mid-sentence.

---

## Quick Reference

| Term | Meaning |
| --- | --- |
| Retrieval augmented generation | Retrieve passages, then generate an answer from them |
| Knowledge base | External collection of texts the model was not trained on |
| Retriever | Component that returns the passages relevant to the question |
| Augmented prompt | Question plus the retrieved passages and an instruction to use them |
| Grounding | Tying the reply to those passages, including their sources |
| Hallucination | Fluent text that is false because it was only probable |
| Token | Piece of text the model predicts, often a word or part of a word |
| Autoregressive generation | Each new token is chosen given every token already written |
| Context window | Maximum tokens for the prompt and the completion together |
| Index | Organized form of the collection that the retriever searches |
| Similarity score | Number used to rank a document against the question |
| Embedding | Numeric vector for a piece of text, used to score similarity |
| Cosine similarity | Dot product of two vectors divided by the product of their lengths |
| Top-k | The k highest-scoring passages kept for the prompt |
| Vector database | Store built for similarity search over embedding vectors |
| Temperature | How strongly sampling prefers the most probable next token |

---

## Formulas

- **Cosine similarity:** `np.dot(q, d) / (np.linalg.norm(q) * np.linalg.norm(d))`

---

*Study aid. The course supplies the outline. Commands, APIs, and practices in this file match current official documentation.*
