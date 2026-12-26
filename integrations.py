import os
from urllib.parse import urljoin

import requests


INTEGRATIONS = {
    "HDFS (WebHDFS)": ("HDFS_WEBHDFS_URL",),
    "Hadoop YARN": ("YARN_RESOURCE_MANAGER_URL",),
    "Kafka": ("KAFKA_BOOTSTRAP_SERVERS",),
    "MongoDB": ("MONGODB_URI", "MONGODB_DATABASE"),
}


def integration_status():
    mongo_uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    mongo_database = os.getenv("MONGODB_DATABASE", "earthscape")
    statuses = {}
    for name, variables in INTEGRATIONS.items():
        if name == "MongoDB":
            configured = bool(mongo_uri and mongo_database)
            statuses[name] = {
                "configured": configured,
                "variables": variables,
                "detail": mongo_uri,
            }
        else:
            statuses[name] = {
                "configured": all(os.getenv(variable) for variable in variables),
                "variables": variables,
            }
    return statuses


def check_live_endpoint(name):
    urls = {
        "HDFS (WebHDFS)": os.getenv("HDFS_WEBHDFS_URL"),
        "Hadoop YARN": os.getenv("YARN_RESOURCE_MANAGER_URL"),
    }
    url = urls.get(name)
    if not url:
        return {"configured": False, "live": False, "detail": "URL not configured"}
    try:
        probe = urljoin(url.rstrip("/") + "/", "ws/v1/cluster/info") if name == "Hadoop YARN" else url
        response = requests.get(probe, timeout=5)
        return {
            "configured": True,
            "live": response.ok,
            "detail": f"HTTP {response.status_code}",
        }
    except requests.RequestException as error:
        return {"configured": True, "live": False, "detail": str(error)}


def check_mongodb():
    uri = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
    try:
        from pymongo import MongoClient
        client = MongoClient(uri, serverSelectionTimeoutMS=3000)
        client.admin.command("ping")
        return {"configured": True, "live": True, "detail": "MongoDB ping succeeded"}
    except ImportError as error:
        return {
            "configured": True,
            "live": False,
            "detail": f"{error}. Run with the project's .venv Python.",
        }
    except Exception as error:
        return {"configured": True, "live": False, "detail": str(error)}
