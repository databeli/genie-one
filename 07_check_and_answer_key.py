# Databricks notebook source
# MAGIC %md
# MAGIC # 07 - Ready for Genie One? Checks and the answer key
# MAGIC
# MAGIC Run this after notebooks 01-06, on the day you use Genie One. It **only reads**. It checks that the data and the
# MAGIC ontology are in place, then works out the right answers in SQL, so you can hold Genie One's answers against them.
# MAGIC
# MAGIC **Built the tables in an earlier quarter?** Run 01 and 02 again first. The data follows calendar quarters, so old
# MAGIC tables have no COVID-19 wave in "last quarter". Then run 03, 04 and 05 again, so every tag is in place.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

# The last two completed calendar quarters, e.g. 2026-Q3 and 2026-Q4 on any day in Q1 2027
from datetime import date


def quarter_back(n):
    t = date.today()
    i = t.year * 4 + (t.month - 1) // 3 - n
    return f"{i // 4}-Q{i % 4 + 1}"


LAST_Q, PREV_Q = quarter_back(1), quarter_back(2)
print("Last completed quarters:", PREV_Q, "and", LAST_Q)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Is everything there?

# COMMAND ----------

from databricks.sdk import WorkspaceClient

w = WorkspaceClient()


def list_all(path, key):
    out, token = [], None
    while True:
        r = w.api_client.do("GET", path, query={"page_size": 100, **({"page_token": token} if token else {})}) or {}
        out += r.get(key, [])
        token = r.get("next_page_token")
        if not token:
            return out


def check(label, ok, fix):
    print(("OK       " if ok else "MISSING  ") + label + ("" if ok else f"  ->  {fix}"))


for t in ("fact_admissions", "fact_bed_capacity", "mv_admissions", "mv_bed_capacity"):
    check(t, spark.catalog.tableExists(f"{FQ_SCHEMA}.{t}"), "run 01 and 02")

wave = spark.sql(f"""SELECT COUNT(*) AS n FROM {FQ_SCHEMA}.dim_outbreak o JOIN {FQ_SCHEMA}.dim_date d
                     ON o.start_date = d.calendar_date
                     WHERE o.outbreak_name = 'COVID-19 wave' AND d.year_quarter = '{LAST_Q}'""").first().n
check(f"COVID-19 wave in {LAST_Q}", wave > 0, "the tables are from an earlier quarter: run 01 and 02 again")

domains = {d.get("tag_key") for d in list_all("/api/2.0/domains", "domains")}
for d in ("Clinical", "Capacity", "Performance", "Patients"):
    check(f"domain {d}", d in domains, "run 04")
pages = {p.get("display_name") for p in list_all("/api/2.0/knowledge/pages", "pages") if p.get("state") == "PUBLISHED"}
for p in ("Bed Occupancy", "30-Day Readmission", "Staffed Bed", "Current Inpatient", "Outbreak"):
    check(f"page {p}", p in pages, "run 06")
agents = {s.get("title") for s in list_all("/api/2.0/genie/spaces", "spaces")}
check("agent Kindwell Hospital Analytics", "Kindwell Hospital Analytics" in agents, "run 05")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Answer 1: which departments go to capacity review?
# MAGIC
# MAGIC The rule, from the Bed Occupancy page: above 90% without outbreak patients in both of the last two completed quarters.

# COMMAND ----------

display(spark.sql(f"""
WITH a AS (SELECT admit_quarter AS quarter, department,
                  MEASURE(patient_days) - COALESCE(MEASURE(outbreak_patient_days), 0) AS days
           FROM {FQ_SCHEMA}.mv_admissions WHERE admit_quarter IN ('{PREV_Q}', '{LAST_Q}') GROUP BY ALL),
     b AS (SELECT capacity_quarter AS quarter, department, MEASURE(staffed_bed_days) AS bed_days
           FROM {FQ_SCHEMA}.mv_bed_capacity WHERE capacity_quarter IN ('{PREV_Q}', '{LAST_Q}') GROUP BY ALL)
SELECT department,
       ROUND(100 * MAX(CASE WHEN quarter = '{PREV_Q}' THEN days / bed_days END), 1) AS previous_quarter_pct,
       ROUND(100 * MAX(CASE WHEN quarter = '{LAST_Q}' THEN days / bed_days END), 1) AS last_quarter_pct,
       MIN(days / bed_days) > 0.90 AS goes_to_review
FROM a JOIN b USING (quarter, department) GROUP BY department ORDER BY last_quarter_pct DESC
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Answer 2: ICU by hospital, with the escalation level
# MAGIC
# MAGIC The levels are only in the PDF you upload (`Kindwell_ICU_Escalation_Protocol.pdf`): Amber from 90%, Red from 95%.
# MAGIC Occupancy can pass 100%, because a stay's patient days all count in the quarter of its admission.

# COMMAND ----------

display(spark.sql(f"""
WITH a AS (SELECT hospital, MEASURE(patient_days) - COALESCE(MEASURE(outbreak_patient_days), 0) AS days
           FROM {FQ_SCHEMA}.mv_admissions WHERE admit_quarter = '{LAST_Q}' AND department = 'ICU' GROUP BY ALL),
     b AS (SELECT hospital, MEASURE(staffed_bed_days) AS bed_days
           FROM {FQ_SCHEMA}.mv_bed_capacity WHERE capacity_quarter = '{LAST_Q}' AND department = 'ICU' GROUP BY ALL)
SELECT hospital, ROUND(100 * days / bed_days, 1) AS icu_occupancy_pct,
       CASE WHEN days / bed_days >= 0.95 THEN 'Red' WHEN days / bed_days >= 0.90 THEN 'Amber' ELSE 'Green' END AS level
FROM a JOIN b USING (hospital) ORDER BY icu_occupancy_pct DESC
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Answer 3: is the staffing plan enough?
# MAGIC
# MAGIC `icu_staffing_plan_2027.csv` opens 6 ICU beds for $6.69M a year. This reruns last quarter with extra beds and the same
# MAGIC patients. The committee minutes cap the budget at $7.5M; a seventh bed outside Kindwell General costs $1.08M.

# COMMAND ----------

display(spark.sql(f"""
WITH q AS (SELECT COUNT(*) AS days_in_quarter FROM {FQ_SCHEMA}.dim_date WHERE year_quarter = '{LAST_Q}'),
     a AS (SELECT MEASURE(patient_days) - COALESCE(MEASURE(outbreak_patient_days), 0) AS days
           FROM {FQ_SCHEMA}.mv_admissions WHERE admit_quarter = '{LAST_Q}' AND department = 'ICU'),
     b AS (SELECT MEASURE(staffed_bed_days) AS bed_days
           FROM {FQ_SCHEMA}.mv_bed_capacity WHERE capacity_quarter = '{LAST_Q}' AND department = 'ICU'),
     n AS (SELECT EXPLODE(SEQUENCE(0, 10)) AS extra_beds)
SELECT extra_beds, ROUND(100 * days / (bed_days + extra_beds * days_in_quarter), 1) AS icu_occupancy_pct,
       days / (bed_days + extra_beds * days_in_quarter) < 0.85 AS meets_target, extra_beds = 6 AS is_the_plan
FROM n CROSS JOIN q CROSS JOIN a CROSS JOIN b ORDER BY extra_beds
"""))

# COMMAND ----------

# MAGIC %md
# MAGIC ## Answer 4: current inpatients and blocked beds, by hospital

# COMMAND ----------

display(spark.sql(f"""
WITH s AS (SELECT hospital, stay_status, MEASURE(current_inpatients) AS patients
           FROM {FQ_SCHEMA}.mv_admissions WHERE stay_status IN ('Admitted', 'Awaiting Discharge') GROUP BY ALL)
SELECT hospital, SUM(patients) AS current_inpatients,
       SUM(CASE WHEN stay_status = 'Awaiting Discharge' THEN patients ELSE 0 END) AS awaiting_discharge
FROM s GROUP BY hospital ORDER BY awaiting_discharge DESC
"""))
