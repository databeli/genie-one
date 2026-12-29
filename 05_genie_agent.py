# Databricks notebook source
# MAGIC %md
# MAGIC # 05 - The Genie Agent, by code
# MAGIC
# MAGIC Creates **Kindwell Hospital Analytics**, a basic Genie Agent over the two certified metric views, with its
# MAGIC instructions and sample questions. Then it puts the agent in the **Clinical** and **Performance** domains and
# MAGIC certifies it. No UI steps: run every cell. Run notebook 04 first, so the domain tags exist.
# MAGIC
# MAGIC If an agent with this title already exists, its settings stay as they are and only missing tags are added.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

dbutils.widgets.text("agent_title", "Kindwell Hospital Analytics", "Agent title")
TITLE = dbutils.widgets.get("agent_title").strip()

DESCRIPTION = ("Admissions, beds and performance for Kindwell Health: bed occupancy, length of stay, readmissions, "
               "current inpatients and outbreaks.")

INSTRUCTIONS = """You answer questions about Kindwell Health, a network of five hospitals.
- Bed occupancy combines mv_admissions and mv_bed_capacity. Follow the governed definition in the Bed Occupancy page: patient days / staffed bed days, joined on the same period.
- Stays and their patient days count in the period of the admission date; beds by month.
- 'Last quarter' means the last full calendar quarter.
- When outbreak patients are material, show the figure with and without them.
- Show ratios as percentages with one decimal and money in US dollars with no decimals."""

SAMPLE_QUESTIONS = [
    "What was our bed occupancy last quarter, with and without outbreak patients?",
    "Which department had the highest 30-day readmission rate this year?",
    "How many current inpatients does each physician have?",
    "How many patients did the COVID-19 wave put in hospital, by department?",
]

# metric view -> its measures (every other column is a dimension)
METRIC_VIEWS = {
    "mv_admissions": {"admissions", "discharges", "current_inpatients", "patient_days", "outbreak_patient_days",
                      "avg_length_of_stay", "readmission_rate", "total_charges"},
    "mv_bed_capacity": {"staffed_bed_days", "licensed_bed_days", "staffing_rate"},
}

TAGS = {"Clinical": "", "Performance": "", "system.certification_status": "certified"}

# COMMAND ----------

import json
import uuid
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


def column_config(col, measures):
    """Dimensions get format assistance; text dimensions also let Genie match the values people type."""
    c = {"column_name": col.name}
    if col.name not in measures:
        c["enable_format_assistance"] = True
        if col.type_text.lower().startswith("string"):
            c["enable_entity_matching"] = True
    return c

# COMMAND ----------

# 1. Create the agent
agent_id = next((s["space_id"] for s in list_all("/api/2.0/genie/spaces", "spaces") if s.get("title") == TITLE), None)

if agent_id:
    print(f"agent exists, left as is: {TITLE} ({agent_id})")
else:
    warehouses = list(w.warehouses.list())
    assert warehouses, "Create a SQL warehouse first."
    warehouse = next((x for x in warehouses if x.name == "Serverless Starter Warehouse"), warehouses[0])

    # The API wants 32-character hex ids, and lists sorted by id, table name or column name
    config = {
        "version": 2,
        "config": {"sample_questions": sorted(
            [{"id": uuid.uuid4().hex, "question": [q]} for q in SAMPLE_QUESTIONS], key=lambda x: x["id"])},
        "data_sources": {"metric_views": [
            {"identifier": f"{FQ_SCHEMA}.{mv}",
             "column_configs": sorted([column_config(c, measures) for c in w.tables.get(f"{FQ_SCHEMA}.{mv}").columns],
                                      key=lambda x: x["column_name"])}
            for mv, measures in sorted(METRIC_VIEWS.items())]},
        "instructions": {"text_instructions": [
            {"id": uuid.uuid4().hex, "content": INSTRUCTIONS.splitlines(keepends=True)}]},
    }
    agent_id = api("POST", "/api/2.0/genie/spaces", {
        "title": TITLE, "description": DESCRIPTION, "warehouse_id": warehouse.id,
        "serialized_space": json.dumps(config)})["space_id"]
    print(f"agent created: {TITLE} ({agent_id}), on {warehouse.name}")

# COMMAND ----------

# 2. Domains and certification: tags on the agent, like the ones on the tables
TAG_PATH = "/api/2.0/entity-tag-assignments"
have = {t["tag_key"] for t in api("GET", f"{TAG_PATH}/geniespaces/{agent_id}/tags").get("tag_assignments", [])}
for key, value in TAGS.items():
    if key in have:
        print(f"tag exists: {key}")
    else:
        api("POST", TAG_PATH, {"entity_type": "geniespaces", "entity_id": agent_id, "tag_key": key, "tag_value": value})
        print(f"tag added:  {key} {value}")

# COMMAND ----------

# 3. Check what was saved, and open the agent to ask one of the sample questions
agent = api("GET", f"/api/2.0/genie/spaces/{agent_id}", query={"include_serialized_space": "true"})
saved = json.loads(agent["serialized_space"])
print(agent["title"])
for kind, items in saved["data_sources"].items():
    for i in items:
        print(f"  {kind}: {i.get('identifier')}")
print(f"  sample questions: {len(saved.get('config', {}).get('sample_questions', []))}")
print(f"  instructions: {len(saved.get('instructions', {}).get('text_instructions', []))}")
print(f"\nOpen it: {w.config.host.rstrip('/')}/genie/rooms/{agent_id}")
