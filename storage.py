"""Storage adapter. One atomic same-partition transaction per new profile."""
from concurrent.futures import ThreadPoolExecutor
import os
from azure.core import MatchConditions
from azure.core.exceptions import (HttpResponseError, ResourceExistsError,
                                   ResourceModifiedError, ResourceNotFoundError)
from azure.data.tables import TableClient, UpdateMode
from azure.identity import ManagedIdentityCredential
from azure.storage.blob import BlobClient
from profiles import Item

IF_SAME = MatchConditions.IfNotModified


def address(key):
    return {"PartitionKey": key[0], "RowKey": "s" + key}


class AzureTables:
    def __init__(self):
        identity = ManagedIdentityCredential()
        self.table = TableClient(os.environ["TABLES_URL"], "Readings", credential=identity)
        self.book = BlobClient(os.environ["BLOB_URL"], "shelf", "stories.db.gz",
                               credential=identity)

    def find(self, key):
        try:
            doc = self.table.get_entity(key[0], "s" + key)
            return Item(doc.metadata["etag"], dict(doc))
        except ResourceNotFoundError:
            return None

    def claim(self, key, expected, record):
        entity = {**address(key), **record}
        try:
            if expected:
                result = self.table.update_entity(entity, mode=UpdateMode.REPLACE,
                            etag=expected.version, match_condition=IF_SAME)
            else:
                result = self.table.create_entity(entity)
            return Item(result["etag"], record)
        except (ResourceExistsError, ResourceModifiedError):
            return None

    def cancel(self, key, expected):
        try:
            self.table.delete_entity(key[0], "s"+key, etag=expected.version,
                                     match_condition=IF_SAME)
        except (ResourceNotFoundError, ResourceModifiedError):
            pass

    def complete(self, key, expected, record):
        condition = {"mode": UpdateMode.REPLACE, "etag": expected.version,
                     "match_condition": IF_SAME}
        try:
            self.table.submit_transaction([
                ("update", {**address(key), **record}, condition),
                ("create", {"PartitionKey": key[0], "RowKey": "p"+key})])
            return True
        except HttpResponseError as exc:
            if exc.status_code in (409, 412):
                return False
            raise

    def pending(self):
        def scan(prefix):
            query = "PartitionKey eq @p and RowKey ge 'p' and RowKey lt 'q'"
            rows = self.table.query_entities(query, parameters={"p":prefix}, select=["RowKey"])
            return [row["RowKey"][1:] for row in rows]
        with ThreadPoolExecutor(max_workers=4) as pool:
            return [key for batch in pool.map(scan, "0123456789abcdef") for key in batch]

    def acknowledge(self, keys):
        def remove(key):
            self.table.delete_entity(key[0], "p"+key)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(remove, keys))

    def snapshot(self):
        try:
            blob = self.book.download_blob()
            return Item(blob.properties.etag, {"data": blob.readall()})
        except ResourceNotFoundError:
            return Item(None, {})

    def swap(self, version, payload):
        match = dict(overwrite=True, etag=version, match_condition=IF_SAME) if version else {}
        try:
            self.book.upload_blob(payload, **match)
            return True
        except (ResourceModifiedError, ResourceExistsError):
            return False
