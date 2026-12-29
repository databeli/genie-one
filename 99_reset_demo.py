# Databricks notebook source
# MAGIC %md
# MAGIC # 99 - Reset the demo to its starting point (for a retake)
# MAGIC
# MAGIC Removes only what notebooks 03-06 make, and only by their demo names:
# MAGIC
# MAGIC - the 6 demo **Pages** and the 4 demo **Domains** (Clinical, Capacity, Performance, Patients)
# MAGIC - the domain tags and the certification tags on the `kindwell.hospitals` tables and metric views
# MAGIC - the 4 governed tags behind the Domains
# MAGIC
# MAGIC The tables and metric views stay. **Deleting is permanent**, so nothing happens until you set the
# MAGIC widget `confirm` to `yes`. Two things stay manual: move the Genie Agent *Kindwell Hospital Analytics*
# MAGIC to the trash in the Genie UI, and clear old chats in Genie One (it recalls past conversations).

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

dbutils.widgets.dropdown("confirm", "no", ["no", "yes"], "Delete the demo ontology?")
CONFIRM = dbutils.widgets.get("confirm") == "yes"

DOMAIN_NAMES = ["Clinical", "Capacity", "Performance", "Patients"]
PAGE_NAMES = ["Bed Occupancy", "30-Day Readmission", "Staffed Bed", "Current Inpatient", "Outbreak",
              "Kindwell Hospital Analytics agent"]
TABLES = ["dim_date", "dim_hospital", "dim_department", "dim_patient", "dim_outbreak", "fact_bed_capacity",
          "fact_admissions", "occupancy_monthly_summary_legacy"]
METRIC_VIEWS = ["mv_admissions", "mv_bed_capacity"]

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()


def api(method, path, body=None, query=None):
    return w.api_client.do(method, path, body=body, query=query) or {}


def list_all(path, key):
    out, token = [], None
    while True:
        r = api("GET", path, query={"page_size": 100, **({"page_token": token} if token else {})})
        out += r.get(key, [])
        token = r.get("next_page_token")
        if not token:
            return out


def act(label, fn):
    print(("deleting:  " if CONFIRM else "would delete:  ") + label)
    if CONFIRM:
        fn()

# COMMAND ----------

domain_ids = {d["tag_key"]: d["domain_id"] for d in list_all("/api/2.0/domains", "domains")
              if d["tag_key"] in DOMAIN_NAMES}
demo_domains = {f"domains/{i}" for i in domain_ids.values()}

for p in list_all("/api/2.0/knowledge/pages", "pages"):
    if p.get("display_name") in PAGE_NAMES and p.get("domain") in demo_domains:
        act(f"page {p['display_name']}", lambda p=p: api("DELETE", f"/api/2.0/knowledge/{p['name']}"))

for name, i in domain_ids.items():
    act(f"domain {name}", lambda i=i: api("DELETE", f"/api/2.0/domains/{i}"))

# COMMAND ----------

# Tags on each table and metric view. information_schema.table_tags doesn't list metric view tags,
# so ask Unity Catalog for each asset instead.
for obj in TABLES + METRIC_VIEWS:
    fq = f"{FQ_SCHEMA}.{obj}"
    if not spark.catalog.tableExists(fq):
        continue
    kind = "VIEW" if obj in METRIC_VIEWS else "TABLE"
    r = api("GET", f"/api/2.1/unity-catalog/entity-tag-assignments/tables/{fq}/tags")
    for t in r.get("tag_assignments", []):
        key = t.get("tag_key")
        if key in DOMAIN_NAMES or key == "system.certification_status":
            act(f"tag {key} on {obj}",
                lambda kind=kind, fq=fq, key=key: spark.sql(f"UNSET TAG ON {kind} {fq} `{key}`"))

existing_tags = {t["tag_key"] for t in list_all("/api/2.1/tag-policies", "tag_policies")}
for name in DOMAIN_NAMES:
    if name in existing_tags:
        act(f"governed tag {name}", lambda name=name: api("DELETE", f"/api/2.1/tag-policies/{name}"))

print("\nDone." if CONFIRM else "\nNothing deleted: set the widget confirm = yes and run again.")
