"""Readiness probe for the database-backed worker."""
import asyncio
import os

from service.store import Store


if __name__ == "__main__":
    asyncio.run(Store(os.environ["XAI_DATABASE_URL"]).ready())
