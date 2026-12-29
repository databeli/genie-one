# Databricks notebook source
# MAGIC %md
# MAGIC # 00 - Shared config
# MAGIC
# MAGIC Every other notebook starts with `%run ./00_config` to pick up the catalog and
# MAGIC schema names. Change the widget defaults here, or override them in the widget bar.
# MAGIC
# MAGIC Part of the **Kindwell Health** demo (Unity Ontology and Genie One videos).

# COMMAND ----------

dbutils.widgets.text("catalog_name", "kindwell", "Catalog name")
dbutils.widgets.text("schema_name", "hospitals", "Schema name")

CATALOG = dbutils.widgets.get("catalog_name").strip()
SCHEMA = dbutils.widgets.get("schema_name").strip()
FQ_SCHEMA = f"{CATALOG}.{SCHEMA}"

print(f"CATALOG   = {CATALOG}")
print(f"SCHEMA    = {SCHEMA}")
print(f"FQ_SCHEMA = {FQ_SCHEMA}")
