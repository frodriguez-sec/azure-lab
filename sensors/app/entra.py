"""Sign-in to PostgreSQL with a token from Entra ID, in place of a password.

In Azure each part of the system has a managed identity. Azure holds the
credential for it, so the code and its settings hold no secret. To sign in, the
part asks Azure for a token and presents the token as the password. A token
stops working after a short time. That is why a new one is requested for each
new connection and never stored.
"""

import os

# The name Entra ID uses for "Azure Database for PostgreSQL". The same value
# is used for every server.
POSTGRESQL_SCOPE = "https://ossrdbms-aad.database.windows.net/.default"


class EntraToken:
    """A function asyncpg can call to get the password for a new connection."""

    def __init__(self, credential=None) -> None:
        if credential is None:
            # Imported here so that a run with no Azure needs no Azure packages.
            from azure.identity.aio import ManagedIdentityCredential

            # AZURE_CLIENT_ID says which identity to use. A part has exactly one.
            credential = ManagedIdentityCredential(client_id=os.environ["AZURE_CLIENT_ID"])
        self._credential = credential

    async def __call__(self) -> str:
        # The credential keeps the token until it is close to its end, so this
        # does not call Entra ID for every connection.
        token = await self._credential.get_token(POSTGRESQL_SCOPE)
        return token.token

    async def close(self) -> None:
        await self._credential.close()
