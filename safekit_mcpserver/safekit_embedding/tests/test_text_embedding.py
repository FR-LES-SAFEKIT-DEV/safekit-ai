# Copyright 2026 Eviden
"""Tests for safekit_embedding.CleanedTextEmbedding."""

from unittest.mock import Mock
from zipfile import ZipFile

import numpy as np
import pytest

from safekit_embedding import CleanedTextEmbedding
from safekit_embedding import text_embedding


@pytest.mark.parametrize("fastembed", [True, False])
def test_embedding_logs_without_printing(monkeypatch, caplog, capsys, fastembed):
    import chromadb.utils.embedding_functions as embedding_functions

    model = Mock(return_value=[np.array([1.0, 2.0])])
    monkeypatch.setattr(text_embedding.TextEmbedding, "list_supported_models", lambda: [{"model": "test"}] if fastembed else [])
    monkeypatch.setattr(text_embedding.SkEmbeddingFunction, "fastembed_to_chromadb_embedding_function", Mock(return_value=model))
    monkeypatch.setattr(embedding_functions, "SentenceTransformerEmbeddingFunction", Mock(return_value=model))

    with caplog.at_level("INFO", logger=text_embedding.__name__):
        embedding = text_embedding.SkEmbeddingFunction("test", 42, prompt_name="query")
        embedding(["hello"])

    assert capsys.readouterr().out == ""
    backend = "FastEmbed" if fastembed else "SentenceTransformer"
    assert f"Initialized SkEmbeddingFunction with {backend} model test, max_tokens=42" in caplog.text
    if not fastembed:
        assert "Calling SkEmbeddingFunction with model test, prompt_name=query on 1 texts." in caplog.text
    model.assert_called_once_with(["hello"])


def test_build_from_config_logs_without_printing(monkeypatch, caplog, capsys):
    build = CleanedTextEmbedding.build_from_config
    constructor = Mock()
    monkeypatch.setattr(text_embedding, "CleanedTextEmbedding", constructor)

    with caplog.at_level("INFO", logger=text_embedding.__name__):
        result = build({"model": "test", "max_tokens": 42, "prompt_name": "query"})

    assert capsys.readouterr().out == ""
    assert "Building CleanedTextEmbedding from config: model=test, max_tokens=42, prompt_name=query" in caplog.text
    constructor.assert_called_once_with(model_name="test", max_tokens=42, prompt_name="query")
    assert result is constructor.return_value


@pytest.fixture
def lightweight_embedding(monkeypatch):
    stopwords = Mock()
    stopwords.words.return_value = ["the"]
    lemmatizer = Mock()
    lemmatizer.lemmatize.side_effect = lambda word: {"dogs": "dog"}.get(word, word)
    monkeypatch.setattr(text_embedding, "stopwords", stopwords)
    monkeypatch.setattr(text_embedding, "WordNetLemmatizer", Mock(return_value=lemmatizer))
    monkeypatch.setattr(text_embedding, "word_tokenize", str.split)
    model = Mock()
    model.max_tokens = 8192
    monkeypatch.setattr(text_embedding, "SkEmbeddingFunction", Mock(return_value=model))
    return stopwords, lemmatizer


def test_installed_resources_and_preprocessing_are_reused(monkeypatch, lightweight_embedding):
    monkeypatch.setattr(text_embedding.nltk.data, "find", Mock())
    download = Mock()
    monkeypatch.setattr(text_embedding.nltk, "download", download)
    embedding = CleanedTextEmbedding()

    assert embedding.cleaned_text("The dogs 8.2.5 dogs") == "dog 8.2.5"
    assert embedding.cleaned_text("The dogs") == "dog"
    lightweight_embedding[0].words.assert_called_once_with("english")
    text_embedding.WordNetLemmatizer.assert_called_once_with()
    download.assert_not_called()


def test_only_missing_resource_is_downloaded(monkeypatch, lightweight_embedding):
    installed = {resource for _, resource in text_embedding._NLTK_RESOURCES}
    installed.remove("corpora/wordnet/")

    def find(resource):
        if resource not in installed:
            raise LookupError(resource)

    def download(package, quiet):
        assert quiet
        installed.add("corpora/wordnet/")
        return True

    monkeypatch.setattr(text_embedding.nltk.data, "find", Mock(side_effect=find))
    download_mock = Mock(side_effect=download)
    monkeypatch.setattr(text_embedding.nltk, "download", download_mock)
    CleanedTextEmbedding()
    download_mock.assert_called_once_with("wordnet", quiet=True)
    assert text_embedding.nltk.data.find.call_count == len(text_embedding._NLTK_RESOURCES) + 1


def test_installed_zipped_wordnet_is_not_downloaded(monkeypatch, lightweight_embedding, tmp_path):
    for path in ("tokenizers/punkt", "tokenizers/punkt_tab/english", "corpora/stopwords"):
        (tmp_path / path).mkdir(parents=True)
    (tmp_path / "corpora/stopwords/english").write_text("the", encoding="utf-8")
    with ZipFile(tmp_path / "corpora/wordnet.zip", "w") as archive:
        archive.writestr("wordnet/data.noun", "")
    monkeypatch.setattr(text_embedding.nltk.data, "path", [str(tmp_path)])
    download = Mock()
    monkeypatch.setattr(text_embedding.nltk, "download", download)

    CleanedTextEmbedding()
    download.assert_not_called()


@pytest.mark.parametrize("download_result", [False, True])
def test_unavailable_resource_raises_before_loading_model(monkeypatch, lightweight_embedding, download_result):
    monkeypatch.setattr(text_embedding.nltk.data, "find", Mock(side_effect=LookupError("missing")))
    monkeypatch.setattr(text_embedding.nltk, "download", Mock(return_value=download_result))

    with pytest.raises(RuntimeError, match="NLTK resource.*punkt"):
        CleanedTextEmbedding()
    text_embedding.SkEmbeddingFunction.assert_not_called()


@pytest.fixture(scope="module")
def embedding():
    """Create a shared CleanedTextEmbedding instance (downloads NLTK data once)."""
    return CleanedTextEmbedding()


class TestCleanedText:
    """Unit tests for the cleaned_text preprocessing method."""

    def test_lowercases_text(self, embedding):
        result = embedding.cleaned_text("HELLO WORLD")
        assert result == result.lower()

    def test_removes_stopwords(self, embedding):
        result = embedding.cleaned_text("This is a test of the system")
        assert "this" not in result.split()
        assert "is" not in result.split()
        assert "a" not in result.split()
        assert "the" not in result.split()

    def test_removes_punctuation_tokens(self, embedding):
        result = embedding.cleaned_text("Hello, world! How are you?")
        for token in result.split():
            assert token.isalpha()

    def test_lemmatizes_words(self, embedding):
        result = embedding.cleaned_text("The dogs are running quickly")
        assert "dog" in result.split()
        assert "running" in result.split() or "run" in result.split()

    def test_empty_string(self, embedding):
        result = embedding.cleaned_text("")
        assert result == ""

    def test_only_stopwords(self, embedding):
        result = embedding.cleaned_text("the a an is are was were")
        assert result == ""

    def test_only_punctuation(self, embedding):
        result = embedding.cleaned_text("... !!! ???")
        assert result == ""


class TestCall:
    """Tests for the __call__ embedding interface."""

    def test_returns_list(self, embedding):
        result = embedding(["hello world"])
        assert isinstance(result, list)
        assert len(result) == 1

    def test_embedding_is_numeric_list(self, embedding):
        result = embedding(["sample text"])
        # ChromaDB may return numpy arrays or lists
        assert hasattr(result[0], '__len__')
        assert all(float(v) == float(v) for v in result[0])  # all values are numeric

    def test_embedding_dimension_positive(self, embedding):
        result = embedding(["sample text"])
        assert len(result[0]) > 0

    def test_multiple_documents(self, embedding):
        docs = ["first document", "second document", "third document"]
        result = embedding(docs)
        assert len(result) == 3

    def test_similar_texts_have_close_embeddings(self, embedding):
        result = embedding(["the cat sat on the mat", "a cat sits on a mat"])
        # Cosine-like check: dot product of normalised vectors should be high
        import math
        a, b = result[0], result[1]
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        cosine_sim = dot / (norm_a * norm_b)
        assert cosine_sim > 0.8

    def test_different_texts_have_different_embeddings(self, embedding):
        result = embedding(["quantum physics theory", "chocolate cake recipe"])
        assert any(float(a) != float(b) for a, b in zip(result[0], result[1]))
