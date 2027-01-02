"""The worker loads its models at start, and a failure to do so must not keep it from starting."""

import pytest

from app.ai import warmup
from app.workers import celery_app as celery_module


@pytest.mark.unit
def test_warm_up_loads_every_model(monkeypatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(warmup, "get_embedding_model", lambda: calls.append("embedding model"))
    monkeypatch.setattr(warmup, "embed_text", lambda text: calls.append("first encode"))
    monkeypatch.setattr(warmup, "_get_nlp", lambda: calls.append("spacy"))

    warmup.warm_up_models()

    assert calls == ["embedding model", "first encode", "spacy"]


@pytest.mark.unit
def test_the_worker_start_hook_runs_the_warm_up(monkeypatch) -> None:
    calls: list[str] = []
    monkeypatch.setattr(warmup, "warm_up_models", lambda: calls.append("warmed"))

    celery_module._preload_models()

    assert calls == ["warmed"]


@pytest.mark.unit
def test_a_failed_warm_up_does_not_stop_the_worker(monkeypatch) -> None:
    def broken() -> None:
        raise RuntimeError("the model files are missing")

    monkeypatch.setattr(warmup, "warm_up_models", broken)

    celery_module._preload_models()  # must not raise: the first resume will load the models instead
