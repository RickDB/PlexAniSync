from configparser import ConfigParser

import pytest

from plexanisync.graphql import GraphQL


@pytest.mark.parametrize("token", ["", "not-a-token", "a.b.c", "a.e30.c", "a.W10.c"])
def test_malformed_token_is_reported(token):
    config = ConfigParser()
    config["ANILIST"] = {"access_token": token}

    with pytest.raises(RuntimeError, match="not a valid token"):
        GraphQL(config["ANILIST"])
