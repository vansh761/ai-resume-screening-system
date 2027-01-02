"""
Loads the heavy models ahead of time.

The first resume a worker processed used to pay for loading them (about 80 seconds for the
embedding model, a few more for spaCy). Calling this when the worker process starts moves that
cost to boot, where nobody is waiting for it. Nothing here changes what the models compute.
"""

from app.ai.embeddings import embed_text, get_embedding_model

# The cached spaCy loader. It is private to its module, but this is the same package.
from app.ai.skill_extraction import _get_nlp


def warm_up_models() -> None:
    get_embedding_model()
    embed_text("warm up")  # the first encode call sets up the model's internals, so do it now too
    _get_nlp()
