# Databricks notebook source
# MAGIC %md
# MAGIC # 03 - Certify the trusted assets, deprecate the stale one
# MAGIC
# MAGIC Certification is a system governed tag, `system.certification_status`, set with plain SQL:
# MAGIC
# MAGIC - every table and both metric views get **certified**
# MAGIC - `occupancy_monthly_summary_legacy` gets **deprecated** on purpose: its `occupancy_rate` divides by
# MAGIC   licensed beds and it stopped refreshing, so Genie should prefer the certified metric views
# MAGIC
# MAGIC Domain tags are not set here; notebook 04 does that once the Domains exist.
# MAGIC Set the widget `mode` to `undo` to remove the certification again (for a "before" take).

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

dbutils.widgets.dropdown("mode", "apply", ["apply", "undo"], "apply or undo")
MODE = dbutils.widgets.get("mode")

TABLES = ["dim_date", "dim_hospital", "dim_department", "dim_patient", "dim_outbreak", "fact_bed_capacity",
          "fact_admissions", "occupancy_monthly_summary_legacy"]
METRIC_VIEWS = ["mv_admissions", "mv_bed_capacity"]
DEPRECATED = {"occupancy_monthly_summary_legacy"}

# COMMAND ----------

for obj in TABLES + METRIC_VIEWS:
    kind = "VIEW" if obj in METRIC_VIEWS else "TABLE"
    fq = f"{FQ_SCHEMA}.{obj}"
    if MODE == "undo":
        spark.sql(f"UNSET TAG ON {kind} {fq} `system.certification_status`")
        print(f"uncertified  {fq}")
    else:
        status = "deprecated" if obj in DEPRECATED else "certified"
        spark.sql(f"SET TAG ON {kind} {fq} `system.certification_status` = `{status}`")
        print(f"{status:12} {fq}")

# COMMAND ----------

display(spark.sql(f"""
SELECT table_name, tag_value AS certification
FROM {CATALOG}.information_schema.table_tags
WHERE schema_name = '{SCHEMA}' AND tag_name = 'system.certification_status'
ORDER BY tag_value, table_name
"""))
