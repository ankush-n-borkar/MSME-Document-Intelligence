import logging
from pymongo import MongoClient, ReturnDocument
from pymongo.database import Database
from pymongo.collection import Collection
from app.core.config import settings

logger = logging.getLogger(__name__)

_mongo_client: MongoClient | None = None


def get_mongo_client() -> MongoClient:
    """Get or initialize reusable PyMongo client."""
    global _mongo_client
    if _mongo_client is None:
        try:
            _mongo_client = MongoClient(
                settings.MONGO_URI,
                serverSelectionTimeoutMS=2000,
                connectTimeoutMS=2000
            )
            logger.info("MongoDB client initialized.")
        except Exception as e:
            logger.warning(f"MongoDB connection initialization warning: {e}")
    return _mongo_client


def get_mongo_db() -> Database:
    """Get MongoDB database instance."""
    client = get_mongo_client()
    return client[settings.MONGO_DB]


def get_collection(collection_name: str) -> Collection:
    """Get a specific collection from MongoDB."""
    db = get_mongo_db()
    return db[collection_name]


def get_next_sequence(sequence_name: str, source_collection: str, id_field: str) -> int:
    """
    Atomically allocate a monotonically increasing integer ID using a MongoDB counters
    collection, seeded from the current maximum id_field in source_collection if absent.
    """
    db = get_mongo_db()
    counters = db["counters"]
    if counters.find_one({"_id": sequence_name}) is None:
        latest = db[source_collection].find_one(
            sort=[(id_field, -1)],
            projection={"_id": 0, id_field: 1},
        )
        initial_seq = int(latest[id_field]) if latest and id_field in latest else 0
        counters.update_one(
            {"_id": sequence_name},
            {"$setOnInsert": {"seq": initial_seq}},
            upsert=True,
        )
    doc = counters.find_one_and_update(
        {"_id": sequence_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def close_mongo_client() -> None:
    """Close MongoDB client connection on shutdown."""
    global _mongo_client
    if _mongo_client is not None:
        try:
            _mongo_client.close()
            logger.info("MongoDB client closed.")
        except Exception as e:
            logger.error(f"Error closing MongoDB client: {e}")
        _mongo_client = None


def check_mongo_health() -> bool:
    """Test MongoDB connectivity via ping command."""
    try:
        client = get_mongo_client()
        client.admin.command("ping")
        return True
    except Exception as e:
        logger.warning(f"MongoDB health check failed: {e}")
        return False
