## safekit_embedding

A shared embedding library providing NLP-preprocessed embedding functions for SafeKit vector stores.

### Overview

This package exposes two ChromaDB-compatible embedding functions:

- **`SkEmbeddingFunction`** — a configurable embedding function. When the requested model is supported by [FastEmbed](https://github.com/qdrant/fastembed), it uses the FastEmbed `TextEmbedding` runtime (via `fastembed_to_chromadb_embedding_function`); otherwise it falls back to ChromaDB's `SentenceTransformerEmbeddingFunction`.
- **`CleanedTextEmbedding`** — wraps `SkEmbeddingFunction` and applies NLTK-based text preprocessing before generating embeddings.

NLTK resources are checked at initialization and downloaded only if missing.
Initialization fails explicitly if a required resource cannot be installed.
The stopword set and lemmatizer are reused for all texts processed by an instance.

The preprocessing pipeline (`CleanedTextEmbedding`):

1. **Lowercasing** — normalises case
2. **Tokenization** — splits text into word tokens (NLTK `word_tokenize`)
3. **Punctuation removal** — keeps only alphabetic tokens
4. **Stopword removal** — filters out common English stopwords
5. **Lemmatization** — reduces words to their base form (`WordNetLemmatizer`)
6. **Deduplication** — keeps only unique tokens (order preserved)
7. **Truncation** — caps the token count at `max_tokens` (default `384`)

#### Model selection

`SkEmbeddingFunction` picks its runtime automatically based on the model name:

```python
from safekit_embedding.text_embedding import SkEmbeddingFunction

# Uses the FastEmbed runtime if the model is supported...
ef = SkEmbeddingFunction(model_name="BAAI/bge-small-en-v1.5")

# ...otherwise falls back to SentenceTransformer
ef = SkEmbeddingFunction(model_name="Qwen/Qwen3-Embedding-0.6B")
```

### Usage

```python
from safekit_embedding import CleanedTextEmbedding

ef = CleanedTextEmbedding()

# Use as a ChromaDB embedding function
collection = client.get_or_create_collection(
    name="my_collection",
    embedding_function=ef,
)

# Or preprocess text directly
cleaned = ef.cleaned_text("The servers are running smoothly")
# => "server running smoothly"
```

### Dependencies

| Package     | Purpose                              |
| ----------- | ------------------------------------ |
| `chromadb`  | Base embedding function & interfaces |
| `fastembed` | FastEmbed `TextEmbedding` runtime    |
| `nltk`      | Tokenization, stopwords, lemmatizer  |

### Development

#### Running tests

```bash
uv run pytest tests/ -v -o "addopts="
```

#### Build

```bash
uv build
```
