# Databricks notebook source
# MAGIC %md
# MAGIC # 06 - Pages, by code
# MAGIC
# MAGIC A **Page** is a governed definition or business rule, written once and cited by Genie in every chat.
# MAGIC Pages hold what lives nowhere in the data: targets, review rules, what "current inpatient" means.
# MAGIC
# MAGIC | Page | Domain |
# MAGIC |---|---|
# MAGIC | Bed Occupancy | Performance |
# MAGIC | 30-Day Readmission | Performance |
# MAGIC | Staffed Bed | Capacity |
# MAGIC | Current Inpatient | Clinical |
# MAGIC | Outbreak | Clinical |
# MAGIC | Kindwell Hospital Analytics agent | Clinical |
# MAGIC
# MAGIC No UI steps: run every cell. It creates every page that is missing, already published, and never changes a page
# MAGIC that exists. Run notebook 04 first: pages live in domains. Then open **Discover** and a domain to read them.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

FQ = FQ_SCHEMA  # used inside the page bodies

# COMMAND ----------

PAGES = [
    {"domain": "Performance", "display_name": "Bed Occupancy",
     "synonyms": ["bed occupancy", "occupancy", "occupancy rate", "bed utilization"],
     "description": "Patient days divided by staffed bed days for the same period. How full Kindwell's hospitals are.",
     "body": f"""## Definition

**Bed occupancy = patient days / staffed bed days**, both for the same period and the same slice
(department, hospital, region).

- **Patient days**, by **admission date**. Measure `patient_days` in `{FQ}.mv_admissions`.
- **Staffed bed days**, by month. Measure `staffed_bed_days` in `{FQ}.mv_bed_capacity`.

The two come from different metric views. Join them on the period (admission quarter = capacity quarter,
or admission month = capacity month) and on any shared dimension (department, hospital, region), then divide.

## What it is not

- **Not licensed beds.** The retired `occupancy_monthly_summary_legacy` table has an `occupancy_rate`
  column computed against licensed beds, the legal maximum, many of which are not open. It is deprecated
  and stopped refreshing; don't use it.
- **Outbreak patients included by default.** Report the full figure unless someone asks for it "without
  outbreak patients". Occupancy without outbreak patients = (patient days - outbreak patient days) /
  staffed bed days, with `outbreak_patient_days` from `{FQ}.mv_admissions`.

## Example

```sql
WITH a AS (SELECT admit_quarter AS quarter, MEASURE(patient_days) AS patient_days
           FROM {FQ}.mv_admissions GROUP BY ALL),
     b AS (SELECT capacity_quarter AS quarter, MEASURE(staffed_bed_days) AS staffed_bed_days
           FROM {FQ}.mv_bed_capacity GROUP BY ALL)
SELECT quarter, patient_days / staffed_bed_days AS bed_occupancy
FROM b LEFT JOIN a USING (quarter) ORDER BY quarter
```

## Business use

- **Target:** occupancy without outbreak patients **below 85%**, for the network and for each department.
- **Capacity review rule:** a department goes to capacity review when its occupancy **without outbreak
  patients** is **above 90% in each of the last two completed calendar quarters**, measured across all
  five hospitals. A quarter is completed once its last day has passed, so **the quarter we are in never
  counts**: its stays are still running. Example: on any day in Q4, the rule looks at Q2 and Q3.
"""},
    {"domain": "Performance", "display_name": "30-Day Readmission",
     "synonyms": ["readmission", "readmission rate", "30-day readmission", "bounce back"],
     "description": "A patient who comes back as an emergency within 30 days of going home. Target below 10%.",
     "body": f"""## Definition

A stay is **readmitted** when the same patient comes back as an **unplanned (Emergency) admission within
30 days** of its discharge. Column `readmitted_within_30_days` in `{FQ}.fact_admissions`; measure
`readmission_rate` in `{FQ}.mv_admissions`.

**30-day readmission rate = readmitted stays / eligible discharges.** A discharge is eligible when the
patient left alive and was not transferred: disposition Home, Home with Care or Left Against Medical Advice.

## What it is not

- **Planned returns don't count.** An elective admission inside 30 days (a scheduled operation) is not a
  readmission.
- **Deaths and transfers are left out of the denominator.** Those patients could not come back.
- **The last 30 days are not final.** A patient discharged last week can still come back, so the rate for
  the current month only goes up.

## Business use

- **Target:** below **10%** for the network. General Medicine runs highest; that is expected.
"""},
    {"domain": "Capacity", "display_name": "Staffed Bed",
     "synonyms": ["staffed bed", "staffed beds", "open beds", "available beds", "licensed beds"],
     "description": "A bed that is open and has nurses to care for a patient. Use it, not licensed beds, for occupancy.",
     "body": f"""## Definition

A **staffed bed** is open and has the nurses to care for a patient. A **licensed bed** is what the
department is legally allowed to run; many are closed for lack of staff. Measures `staffed_bed_days` and
`licensed_bed_days` in `{FQ}.mv_bed_capacity`.

## Staffed vs licensed

| | Licensed beds | Staffed beds |
|---|---|---|
| What | The legal maximum | Beds open with nurses |
| Changes | Rarely | Month to month, with staffing |
| Use for | Planning and permits | Bed occupancy, capacity review |

**Always use staffed beds as the denominator of occupancy.** Licensed beds make a full hospital look as
if it has room.
"""},
    {"domain": "Clinical", "display_name": "Current Inpatient",
     "synonyms": ["current inpatient", "current inpatients", "patients in hospital", "census", "inpatient census"],
     "description": "A patient in a bed now: stay status Admitted or Awaiting Discharge.",
     "body": f"""## Definition

A patient is a **current inpatient** when the stay's `stay_status` is **Admitted** or **Awaiting
Discharge**. Measure `current_inpatients` in `{FQ}.mv_admissions`.

| Status | In a bed? | Meaning |
|---|---|---|
| Admitted | Yes | Being treated |
| Awaiting Discharge | Yes | Medically fit to leave, waiting for a care home or community place |
| Discharged | No | The stay has ended |

## Common mistakes

- Counting only **Admitted**. Patients **Awaiting Discharge** still occupy a bed, and they are exactly
  the ones that block new admissions.
- Counting admissions in a period. A patient admitted last month and still in a bed is a current inpatient.
"""},
    {"domain": "Clinical", "display_name": "Outbreak",
     "synonyms": ["outbreak", "outbreak patients", "epidemic", "wave", "surge"],
     "description": "One illness that sends many patients to hospital within a few weeks, such as a COVID-19 wave.",
     "body": f"""## Definition

An **outbreak** is one illness that sends many patients to hospital within a few weeks. Kindwell's
infection control team codes them in `{FQ}.dim_outbreak`; a stay belongs to one when its `outbreak_id`
is set. In `{FQ}.mv_admissions`, the dimension `is_outbreak` splits Outbreak from Non-outbreak stays, and
`outbreak_patient_days` holds their patient days.

## Outbreaks in the data

- **COVID-19 wave** (Respiratory, all hospitals): General Medicine and ICU.
- **Eastbrook Salmonella outbreak** (Gastrointestinal, Kindwell Eastbrook Hospital): General Medicine.

## Business use

Report occupancy **with and without outbreak patients**. Outbreaks are short and outside the hospitals'
control; occupancy without them shows everyday demand, which is what the target and the capacity review
rule judge.
"""},
    {"domain": "Clinical", "display_name": "Kindwell Hospital Analytics agent",
     "synonyms": ["hospital agent", "Kindwell Genie", "hospital analytics"],
     "description": "Start here: what the Kindwell Genie Agent answers and how to ask it.",
     "body": f"""## What it answers

Admissions, beds and performance questions for Kindwell Health: admissions, patient days, bed occupancy,
average length of stay, 30-day readmissions, current inpatients, outbreaks and charges, by quarter,
department, hospital, region, physician and patient group.

## Data behind it

- `{FQ}.mv_admissions`: hospital stays by admission date.
- `{FQ}.mv_bed_capacity`: staffed and licensed beds by month.

## Good questions to start with

- What was our bed occupancy last quarter, with and without outbreak patients?
- Which department had the highest 30-day readmission rate this year?
- How many current inpatients does each physician have?
- How many patients did the COVID-19 wave put in hospital, by department?
"""},
]

# COMMAND ----------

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

# COMMAND ----------

domain_ids = {d["tag_key"]: d["domain_id"] for d in list_all("/api/2.0/domains", "domains")}
missing = sorted({p["domain"] for p in PAGES} - set(domain_ids))
assert not missing, f"Create these domains first (notebook 04): {missing}"

existing = {p.get("display_name") for p in list_all("/api/2.0/knowledge/pages", "pages")}
for p in PAGES:
    if p["display_name"] in existing:
        print(f"page exists, left as is: {p['display_name']}")
        continue
    r = api("POST", "/api/2.0/knowledge/pages", query={"request_id": str(uuid.uuid4())}, body={
        "display_name": p["display_name"], "description": p["description"], "body": p["body"],
        "synonyms": p["synonyms"], "domain": f"domains/{domain_ids[p['domain']]}", "state": "PUBLISHED"})
    print(f"page created:  {p['display_name']} ({p['domain']}, {r.get('state')})")

# COMMAND ----------

names = {v: k for k, v in domain_ids.items()}
display(spark.createDataFrame(
    [(p.get("display_name"), names.get(p.get("domain", "").split("/")[-1], p.get("domain")), p.get("state"))
     for p in list_all("/api/2.0/knowledge/pages", "pages")],
    "page string, domain string, state string").orderBy("domain", "page"))
