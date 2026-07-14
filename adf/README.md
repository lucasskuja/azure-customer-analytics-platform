# Azure Data Factory Assets

The factory layer coordinates ingestion and cross-service dependencies. `pl_ingest_domain` is a parameterized pipeline that copies a bounded source entity into an immutable raw path, then invokes Databricks with the same run context. Production factories should generate or call this pattern from a metadata control table rather than clone it per source.

Linked service connection details are deployment parameters. Managed identity is preferred; secrets and environment URLs do not belong in these JSON files.

