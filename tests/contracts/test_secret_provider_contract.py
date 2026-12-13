"""Every SecretProvider adapter must pass these. Secrets never leak."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from rag_platform.ports.errors import InvalidRequestError, SecretNotFoundError
from rag_platform.ports.secrets import SecretProvider

MakeSecrets = Callable[[dict[str, str]], SecretProvider]
VALUE = "hunter2-super-secret-value"


async def test_returns_the_secret(make_secrets: MakeSecrets) -> None:
    provider = make_secrets({"RAG_SECRET_API_KEY": VALUE})
    assert (await provider.get("API_KEY")).get_secret_value() == VALUE


async def test_missing_secret_raises_without_leaking_others(make_secrets: MakeSecrets) -> None:
    provider = make_secrets({"RAG_SECRET_API_KEY": VALUE})
    with pytest.raises(SecretNotFoundError) as caught:
        await provider.get("OTHER_KEY")
    assert VALUE not in str(caught.value)


async def test_blank_value_counts_as_missing(make_secrets: MakeSecrets) -> None:
    with pytest.raises(SecretNotFoundError):
        await make_secrets({"RAG_SECRET_API_KEY": ""}).get("API_KEY")


async def test_values_never_appear_in_repr_or_str(make_secrets: MakeSecrets) -> None:
    provider = make_secrets({"RAG_SECRET_API_KEY": VALUE})
    secret = await provider.get("API_KEY")
    for text in (repr(provider), str(provider), repr(secret), str(secret)):
        assert VALUE not in text


@pytest.mark.parametrize("name", ["lower_case", "has-dash", "", "A" * 65, "1STARTS_WITH_DIGIT"])
async def test_invalid_names_are_rejected(make_secrets: MakeSecrets, name: str) -> None:
    with pytest.raises(InvalidRequestError):
        await make_secrets({}).get(name)
