# Databricks notebook source
# MAGIC %md
# MAGIC # 04 - Domains, by code
# MAGIC
# MAGIC A **Domain** groups the assets of one business area (clinical care, bed capacity, performance, patients)
# MAGIC so Genie knows where to look. Every Domain sits on a **governed tag whose key is the domain's name**:
# MAGIC tag a table `Clinical` and it belongs to the Clinical domain.
# MAGIC
# MAGIC | Domain | Assets |
# MAGIC |---|---|
# MAGIC | Clinical | `fact_admissions`, `dim_outbreak`, `mv_admissions` |
# MAGIC | Capacity | `dim_hospital`, `dim_department`, `fact_bed_capacity`, `mv_bed_capacity` |
# MAGIC | Performance | `dim_date`, `mv_admissions`, `mv_bed_capacity`, `occupancy_monthly_summary_legacy` |
# MAGIC | Patients | `dim_patient`, `fact_admissions` |
# MAGIC
# MAGIC No UI steps: run every cell. It creates the governed tags, the four Domains (published) and every domain tag,
# MAGIC and skips what already exists. Then open **Discover** in the left sidebar to see them.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

DOMAINS = [
    {"name": "Clinical", "icon": "FIRST_AID",
     "subtitle": "Admissions, hospital stays, readmissions and outbreaks",
     "description": "Everything about patient stays at Kindwell Health: who is admitted, how long they stay, "
                    "who is still in a bed, who comes back within 30 days, and which stays belong to a disease "
                    "outbreak. Start with the mv_admissions metric view and the Current Inpatient and Outbreak pages."},
    {"name": "Capacity", "icon": "BED",
     "subtitle": "Hospitals, departments and beds",
     "description": "The five hospitals, their departments, and how many beds each has: licensed (the legal "
                    "maximum) and staffed (open, with nurses). Start with the mv_bed_capacity metric view and "
                    "the Staffed Bed page."},
    {"name": "Performance", "icon": "CHART_LINE",
     "subtitle": "Bed occupancy, length of stay and readmissions",
     "description": "How well the network runs. Bed occupancy combines patient days and staffed beds, so its "
                    "governed formula, target and capacity review rule live in the Bed Occupancy page."},
    {"name": "Patients", "icon": "USERS_THREE",
     "subtitle": "Who our patients are",
     "description": "Patients by age band, sex, home region and insurance type (Medicare, Medicaid, Commercial, "
                    "Self-pay), and their stays."},
]

# asset -> its domains (an asset can sit in more than one)
DOMAIN_ASSETS = {
    "fact_admissions": ["Clinical", "Patients"],
    "dim_outbreak": ["Clinical"],
    "mv_admissions": ["Clinical", "Performance"],
    "dim_hospital": ["Capacity"],
    "dim_department": ["Capacity"],
    "fact_bed_capacity": ["Capacity"],
    "mv_bed_capacity": ["Capacity", "Performance"],
    "dim_date": ["Performance"],
    "occupancy_monthly_summary_legacy": ["Performance"],
    "dim_patient": ["Patients"],
}
METRIC_VIEWS = {"mv_admissions", "mv_bed_capacity"}

# COMMAND ----------

# REST calls go through the Databricks SDK, which uses this notebook's own login.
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

# COMMAND ----------

# 1. Governed tags: one per domain, key = domain name, no values
existing_tags = {t["tag_key"] for t in list_all("/api/2.1/tag-policies", "tag_policies")}
for d in DOMAINS:
    if d["name"] in existing_tags:
        print(f"governed tag exists:  {d['name']}")
    else:
        api("POST", "/api/2.1/tag-policies", {"tag_key": d["name"], "description": f"Domain: {d['subtitle']}"})
        print(f"governed tag created: {d['name']}")

# COMMAND ----------

# 2. Domains, published
domains = {d["tag_key"]: d for d in list_all("/api/2.0/domains", "domains")}
for d in DOMAINS:
    if d["name"] in domains:
        print(f"domain exists:  {d['name']}")
        continue
    body = {"tag_key": d["name"], "subtitle": d["subtitle"], "description": d["description"], "draft": False,
            "icon": {"name": d["icon"], "color": "#0E7C86"}}
    try:
        r = api("POST", "/api/2.0/domains", body)
    except Exception as e:   # an icon name the API doesn't know: create without it, pick one in the UI
        if "icon" not in str(e).lower():
            raise
        body.pop("icon")
        r = api("POST", "/api/2.0/domains", body)
    print(f"domain created: {d['name']} ({r['domain_id']})")

for d in list_all("/api/2.0/domains", "domains"):
    if d["tag_key"] in {x["name"] for x in DOMAINS} and d.get("effective_draft"):
        print(f"NOTE: {d['tag_key']} is still a draft. Open it in Discover and click Publish.")

# COMMAND ----------

# 3. Put the assets in their domains: a key-only tag per domain. Setting a tag that is already there is a no-op.
for obj, names in DOMAIN_ASSETS.items():
    kind = "VIEW" if obj in METRIC_VIEWS else "TABLE"
    for name in names:
        spark.sql(f"SET TAG ON {kind} {FQ_SCHEMA}.{obj} `{name}`")
    print(f"{obj:34} -> {', '.join(names)}")

# COMMAND ----------

display(spark.sql(f"""
SELECT tag_name AS domain, collect_list(table_name) AS assets
FROM {CATALOG}.information_schema.table_tags
WHERE schema_name = '{SCHEMA}' AND tag_name IN ({", ".join(f"'{d['name']}'" for d in DOMAINS)})
GROUP BY tag_name ORDER BY tag_name
"""))
