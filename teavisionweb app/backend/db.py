
import os
from motor.motor_asyncio import AsyncIOMotorClient

MONGODB_URI = os.getenv("MONGODB_URI", "mongodb+srv://it22154576:200102400102@nipuna.swzwnwc.mongodb.net/")
carserve
client = AsyncIOMotorClient(MONGODB_URI)
db = client.carserve


async def ensure_indexes():
    """Create necessary indexes (call on startup)."""
    await db.users.create_index("email", unique=True)
