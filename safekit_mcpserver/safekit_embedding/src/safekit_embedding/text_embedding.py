# Copyright 2026 Eviden
import sys
if sys.platform == 'linux':
    __import__('pysqlite3')
    sys.modules['sqlite3'] = sys.modules.pop('pysqlite3')

import re
import nltk
import string
from typing import Dict,Any
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from nltk.stem import WordNetLemmatizer

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction, register_embedding_function
from fastembed import TextEmbedding
from chromadb import Documents, EmbeddingFunction, Embeddings
import logging

_VERSION_PATTERN = re.compile(r'^\d+(\.\d+)*$')
_NLTK_RESOURCES = (
    ("punkt", "tokenizers/punkt/"),
    ("punkt_tab", "tokenizers/punkt_tab/english/"),
    ("stopwords", "corpora/stopwords/english"),
    ("wordnet", "corpora/wordnet/"),
)


class SkEmbeddingFunction(EmbeddingFunction[Documents]):

    def __init__(self,model_name="Qwen/Qwen3-Embedding-0.6B", max_tokens: int = 8192, prompt_name: str | None = None):
        self.model_name = model_name
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        supported_models = {m["model"] for m in TextEmbedding.list_supported_models()}
        self.logger.info(f"Supported FastEmbed models: {supported_models}")
        if model_name in supported_models:
        
            self.ef = self.fastembed_to_chromadb_embedding_function(model_name)
            self.logger.info("Initialized SkEmbeddingFunction with FastEmbed model %s, max_tokens=%s", model_name, max_tokens)
        else:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
            self.prompt_name = prompt_name
            kwargs = {"default_prompt_name": prompt_name} if prompt_name is not None else {}
            self.ef = SentenceTransformerEmbeddingFunction(model_name=model_name, **kwargs)
            self.logger.info("Initialized SkEmbeddingFunction with SentenceTransformer model %s, max_tokens=%s, prompt_name=%s", model_name, max_tokens, prompt_name)
        self.max_tokens = max_tokens


    @staticmethod
    def fastembed_to_chromadb_embedding_function(fastembed_model_name: str) -> EmbeddingFunction:
        """Convert a FastEmbed model to a ChromaDB embedding function."""
        fastembed_model = TextEmbedding(fastembed_model_name)
    
        class FastEmbedChromaDBEmbeddingFunction(EmbeddingFunction):
            def __call__(self, texts: Documents) -> Embeddings:
                return list(fastembed_model.embed(texts))

        return FastEmbedChromaDBEmbeddingFunction()
    
    def __call__(self, texts: Documents) -> Embeddings:
        if hasattr(self, 'prompt_name'):
            self.logger.info("Calling SkEmbeddingFunction with model %s, prompt_name=%s on %s texts.", self.model_name, self.prompt_name, len(texts))
        return self.ef(texts)

@register_embedding_function
class CleanedTextEmbedding(EmbeddingFunction):
    def __init__(self,model_name: str="microsoft/harrier-oss-v1-0.6b",max_tokens: int =  8192, prompt_name:str|None = None):
        for package, resource in _NLTK_RESOURCES:
            try:
                nltk.data.find(resource)
            except LookupError:
                if not nltk.download(package, quiet=True):
                    raise RuntimeError(f"Failed to download required NLTK resource: {package}")
                try:
                    nltk.data.find(resource)
                except LookupError as exc:
                    raise RuntimeError(f"NLTK resource {package} is still unavailable after download") from exc
        self.stop_words = set(stopwords.words('english'))
        self.lemmatizer = WordNetLemmatizer()
        self.ef = SkEmbeddingFunction(model_name, max_tokens, prompt_name=prompt_name)

    def cleaned_text(self,text):
        # Lowercase
        text = text.lower()
    
        # Tokenize
        tokens = word_tokenize(text)
        toknb = len(tokens)
        # Remove punctuation and non-alphabetic tokens, but keep version numbers (e.g. 8.2.5.1)
        tokens = [t for t in tokens if t.isalpha() or _VERSION_PATTERN.match(t)]
    
        # Remove stopwords
        tokens = [t for t in tokens if t not in self.stop_words]
    
        # Lemmatize
        tokens = [self.lemmatizer.lemmatize(t) for t in tokens]

        # Keep only unique tokens (preserve order)
        tokens = list(dict.fromkeys(tokens))
        self.ef.logger.warning(f"Cleaned text from {toknb} tokens to {len(tokens)} unique tokens after removing stopwords and lemmatization.")
        if len(tokens) > self.ef.max_tokens:
            self.ef.logger.warning(f"Text of {len(tokens)} tokens exceeds {self.ef.max_tokens} after cleaning. Dropping {tokens[self.ef.max_tokens:]}.")
            tokens = tokens[:self.ef.max_tokens]
           
        return " ".join(tokens)        

    @staticmethod
    def name() -> str:
        return "cleanedTextEmbedding"
    
    def get_config(self) -> Dict[str,Any]:
        _model_prompt_map = {"Qwen/Qwen3-Embedding-0.6B": "query", "microsoft/harrier-oss-v1-0.6b": "sts_query"}
        prompt_name = _model_prompt_map.get(self.ef.model_name, None)
        return dict(model=self.ef.model_name, max_tokens=self.ef.max_tokens, prompt_name=prompt_name)
    
    @staticmethod
    def build_from_config(config: Dict[str,Any]) -> "CleanedTextEmbedding":
        model_name = config.get("model", "Qwen/Qwen3-Embedding-0.6B")
        max_tokens = config.get("max_tokens", 384)
        prompt_name = config.get("prompt_name", None)
        logging.getLogger(__name__).info("Building CleanedTextEmbedding from config: model=%s, max_tokens=%s, prompt_name=%s", model_name, max_tokens, prompt_name)
        return CleanedTextEmbedding(model_name=model_name, max_tokens=max_tokens, prompt_name=prompt_name)
    
    def __call__(self, texts: Documents) -> Embeddings:
        return self.ef([self.cleaned_text(text) for text in texts])
