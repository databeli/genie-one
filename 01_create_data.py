# Databricks notebook source
# MAGIC %md
# MAGIC # 01 - Kindwell Health: catalog, schema, tables and data
# MAGIC
# MAGIC Kindwell Health is a made-up network of five hospitals. Each has four departments: **General Medicine**,
# MAGIC **Surgery**, **ICU** and **Maternity**. This notebook builds:
# MAGIC
# MAGIC | Table | Type | Grain |
# MAGIC |---|---|---|
# MAGIC | `dim_date` | dimension | one row per day: the last 8 completed quarters and the current one, to today |
# MAGIC | `dim_hospital` | dimension | one row per hospital |
# MAGIC | `dim_department` | dimension | one row per department of a hospital (e.g. the ICU at Northgate) |
# MAGIC | `dim_patient` | dimension | one row per patient (age band, sex, home region, insurance) |
# MAGIC | `dim_outbreak` | dimension | one row per disease outbreak |
# MAGIC | `fact_bed_capacity` | fact | one row per department per month: licensed and staffed beds, bed days |
# MAGIC | `fact_admissions` | fact | one row per hospital stay: dates, department, diagnosis, status, patient days |
# MAGIC | `occupancy_monthly_summary_legacy` | legacy | an old, stale summary, **deprecated on purpose** |
# MAGIC
# MAGIC **The story in the data** (anchored to calendar quarters, so it stays true whenever you run it):
# MAGIC - A **COVID-19 wave** fills General Medicine and the ICU across the network in the middle of the
# MAGIC   **last full quarter**, so that quarter's bed occupancy jumps. Without the outbreak patients, the network is on target.
# MAGIC - A smaller **Salmonella outbreak** at Eastbrook five quarters back.
# MAGIC - **ICU demand jumps** in the last two completed quarters, so the ICU runs above 90% occupancy without
# MAGIC   outbreak patients in both: the department the capacity review rule (a Page) sends to review. No other department qualifies.
# MAGIC - The legacy table computes occupancy against **licensed** beds and stopped refreshing before those two
# MAGIC   quarters. The governed definition (a Page) uses **staffed** beds.
# MAGIC
# MAGIC Every table and column has a comment, and PK/FK constraints describe the joins. Safe to re-run: tables
# MAGIC are replaced. Inside one quarter a re-run gives the same rows; a new quarter moves the window on.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

spark.sql(f"CREATE CATALOG IF NOT EXISTS {CATALOG} "
          "COMMENT 'Kindwell Health: demo hospital network for the Unity Ontology and Genie One videos'")
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {FQ_SCHEMA} "
          "COMMENT 'Hospitals, beds, patients and admissions for Kindwell Health (synthetic data, rolling 2 years)'")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Tables

# COMMAND ----------

DDL = {
"dim_date": """
  date_key      INT     NOT NULL COMMENT 'Surrogate key, YYYYMMDD',
  calendar_date DATE    NOT NULL COMMENT 'Calendar date',
  year          INT              COMMENT 'Calendar year',
  quarter       INT              COMMENT 'Calendar quarter, 1-4',
  year_quarter  STRING           COMMENT 'Year and quarter, e.g. 2026-Q3',
  month         INT              COMMENT 'Month number, 1-12',
  month_name    STRING           COMMENT 'Month name, e.g. September',
  year_month    STRING           COMMENT 'Year and month, e.g. 2026-09'
""",
"dim_hospital": """
  hospital_id   STRING NOT NULL COMMENT 'Business key of the hospital, e.g. H01',
  hospital_name STRING          COMMENT 'Hospital name, e.g. Kindwell Northgate Hospital',
  city          STRING          COMMENT 'Town the hospital is in',
  region        STRING          COMMENT 'Region of the network: Central, North, East, South, West',
  hospital_type STRING          COMMENT 'Teaching (the flagship) or Community'
""",
"dim_department": """
  department_id   STRING NOT NULL COMMENT 'Business key: hospital and department, e.g. H02-ICU',
  hospital_id     STRING NOT NULL COMMENT 'Hospital the department belongs to',
  department_name STRING          COMMENT 'General Medicine, Surgery, ICU or Maternity',
  licensed_beds   INT             COMMENT 'Beds the department is licensed for: the legal maximum, not all of them are open'
""",
"dim_patient": """
  patient_id       STRING NOT NULL COMMENT 'Business key of the patient, e.g. PT-000042 (synthetic, no real person)',
  sex              STRING          COMMENT 'F or M',
  age_band         STRING          COMMENT '18-44, 45-64, 65-74 or 75+',
  home_region      STRING          COMMENT 'Region the patient lives in',
  insurance_type   STRING          COMMENT 'Who pays: Medicare, Medicaid, Commercial or Self-pay',
  first_visit_date DATE            COMMENT 'Date the patient was first treated at Kindwell'
""",
"dim_outbreak": """
  outbreak_id   STRING NOT NULL COMMENT 'Outbreak code, e.g. OB-2026-02',
  outbreak_name STRING          COMMENT 'Name of the outbreak, e.g. COVID-19 wave',
  illness       STRING          COMMENT 'Respiratory or Gastrointestinal',
  scope         STRING          COMMENT 'Hospitals affected: one hospital name, or All hospitals',
  start_date    DATE            COMMENT 'First day of the outbreak window',
  end_date      DATE            COMMENT 'Last day of the outbreak window'
""",
"fact_bed_capacity": """
  department_id     STRING NOT NULL COMMENT 'Department the beds belong to',
  hospital_id       STRING NOT NULL COMMENT 'Hospital of the department',
  month_key         INT    NOT NULL COMMENT 'date_key of the first day of the month',
  licensed_beds     INT             COMMENT 'Beds the department is licensed for',
  staffed_beds      INT             COMMENT 'Beds open and staffed with nurses in the month',
  licensed_bed_days INT             COMMENT 'Licensed beds x days in the month (to today in the current month)',
  staffed_bed_days  INT             COMMENT 'Staffed beds x days in the month (to today in the current month). The denominator of occupancy.'
""",
"fact_admissions": """
  admission_id              STRING        NOT NULL COMMENT 'Business key of the hospital stay, e.g. ADM-0001234',
  patient_id                STRING        NOT NULL COMMENT 'Patient admitted',
  hospital_id               STRING        NOT NULL COMMENT 'Hospital of the stay',
  department_id             STRING        NOT NULL COMMENT 'Department the patient was admitted to',
  admit_date_key            INT           NOT NULL COMMENT 'date_key of the admission day',
  discharge_date_key        INT                    COMMENT 'date_key of the discharge day; NULL while the patient is still in hospital',
  admission_type            STRING                 COMMENT 'Emergency, Elective (planned) or Transfer (from another hospital)',
  diagnosis_group           STRING                 COMMENT 'Main reason for the stay, e.g. Respiratory, Cardiac, Orthopedic, Childbirth',
  outbreak_id               STRING                 COMMENT 'Outbreak the stay belongs to; NULL for other stays',
  stay_status               STRING                 COMMENT 'Admitted, Awaiting Discharge (medically fit, waiting for a care place) or Discharged',
  discharge_disposition     STRING                 COMMENT 'Where the patient went: Home, Home with Care, Transferred, Left Against Medical Advice, Died; NULL while in hospital',
  patient_days              INT                    COMMENT 'Nights in hospital: to discharge, or to today while still in hospital (a same-day stay counts 1)',
  readmitted_within_30_days BOOLEAN                COMMENT 'TRUE if the patient came back as an unplanned (Emergency) admission within 30 days of this discharge',
  total_charges             DECIMAL(12,2)          COMMENT 'Charges billed for the stay to date, USD',
  attending_physician       STRING                 COMMENT 'Doctor responsible for the patient'
""",
"occupancy_monthly_summary_legacy": """
  year_month        STRING COMMENT 'Year and month',
  department_name   STRING COMMENT 'Department',
  patient_days      BIGINT COMMENT 'Patient days of stays admitted in the month',
  licensed_bed_days BIGINT COMMENT 'Licensed beds x days in the month',
  occupancy_rate    DOUBLE COMMENT 'patient_days / licensed_bed_days (old reporting-mart formula)'
""",
}

TABLE_COMMENTS = {
    "dim_date": "Date dimension, one row per day; conforms both fact tables to one calendar.",
    "dim_hospital": "The five hospitals of the Kindwell Health network.",
    "dim_department": "Departments of each hospital. Department names repeat across hospitals: General Medicine, Surgery, ICU, Maternity.",
    "dim_patient": "Patients of Kindwell Health (synthetic). One patient can have several stays.",
    "dim_outbreak": "Disease outbreaks: one illness that sends many patients to hospital within a few weeks.",
    "fact_bed_capacity": "Monthly beds per department: licensed and staffed beds and bed days. Source for the denominator of bed occupancy.",
    "fact_admissions": "One row per hospital stay with its dates, department, status and patient days. Source for the numerator of bed occupancy, length of stay and readmissions.",
    "occupancy_monthly_summary_legacy": "LEGACY: monthly occupancy from the retired reporting mart. Not refreshed since it was retired. Its occupancy_rate divides by licensed beds, not the governed definition (staffed beds).",
}

# On a re-run, drop the foreign keys first: a table can't be replaced while another references it.
FKS = {"dim_department": ["fk_dept_hospital"],
       "fact_bed_capacity": ["fk_beds_dept", "fk_beds_hospital", "fk_beds_month"],
       "fact_admissions": ["fk_adm_patient", "fk_adm_hospital", "fk_adm_dept", "fk_adm_date", "fk_adm_outbreak"]}
for t, names in FKS.items():
    if spark.catalog.tableExists(f"{FQ_SCHEMA}.{t}"):
        for n in names:
            spark.sql(f"ALTER TABLE {FQ_SCHEMA}.{t} DROP CONSTRAINT IF EXISTS {n}")

for t, cols in DDL.items():
    spark.sql(f"CREATE OR REPLACE TABLE {FQ_SCHEMA}.{t} ({cols}) COMMENT '{TABLE_COMMENTS[t]}'")
    print("created", t)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Constraints (informational: they tell Genie and BI tools how tables join)

# COMMAND ----------

S = FQ_SCHEMA
constraints = [
    f"ALTER TABLE {S}.dim_date ADD CONSTRAINT pk_dim_date PRIMARY KEY (date_key)",
    f"ALTER TABLE {S}.dim_hospital ADD CONSTRAINT pk_dim_hospital PRIMARY KEY (hospital_id)",
    f"ALTER TABLE {S}.dim_department ADD CONSTRAINT pk_dim_department PRIMARY KEY (department_id)",
    f"ALTER TABLE {S}.dim_patient ADD CONSTRAINT pk_dim_patient PRIMARY KEY (patient_id)",
    f"ALTER TABLE {S}.dim_outbreak ADD CONSTRAINT pk_dim_outbreak PRIMARY KEY (outbreak_id)",
    f"ALTER TABLE {S}.fact_bed_capacity ADD CONSTRAINT pk_fact_bed_capacity PRIMARY KEY (department_id, month_key)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT pk_fact_admissions PRIMARY KEY (admission_id)",
    f"ALTER TABLE {S}.dim_department ADD CONSTRAINT fk_dept_hospital FOREIGN KEY (hospital_id) REFERENCES {S}.dim_hospital (hospital_id)",
    f"ALTER TABLE {S}.fact_bed_capacity ADD CONSTRAINT fk_beds_dept FOREIGN KEY (department_id) REFERENCES {S}.dim_department (department_id)",
    f"ALTER TABLE {S}.fact_bed_capacity ADD CONSTRAINT fk_beds_hospital FOREIGN KEY (hospital_id) REFERENCES {S}.dim_hospital (hospital_id)",
    f"ALTER TABLE {S}.fact_bed_capacity ADD CONSTRAINT fk_beds_month FOREIGN KEY (month_key) REFERENCES {S}.dim_date (date_key)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT fk_adm_patient FOREIGN KEY (patient_id) REFERENCES {S}.dim_patient (patient_id)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT fk_adm_hospital FOREIGN KEY (hospital_id) REFERENCES {S}.dim_hospital (hospital_id)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT fk_adm_dept FOREIGN KEY (department_id) REFERENCES {S}.dim_department (department_id)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT fk_adm_date FOREIGN KEY (admit_date_key) REFERENCES {S}.dim_date (date_key)",
    f"ALTER TABLE {S}.fact_admissions ADD CONSTRAINT fk_adm_outbreak FOREIGN KEY (outbreak_id) REFERENCES {S}.dim_outbreak (outbreak_id)",
]
for stmt in constraints:
    spark.sql(stmt)
print(len(constraints), "constraints added")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Synthetic data (seeded and quarter-anchored, so values repeat within a quarter)

# COMMAND ----------

import numpy as np
import pandas as pd
from datetime import date, timedelta

# The data is generated on a calendar-quarter grid, through the last day of the current quarter, and only then
# cut at today. Every random draw is made whether or not its row survives the cut. So any run inside the same
# quarter gives the same data (only stays move from Admitted to Discharged). A new quarter moves the window on:
# the numbers change, the story holds.
SEED = 13
rng = np.random.default_rng(SEED)
TODAY = date.today()


def dkey(d):
    return int(d.strftime("%Y%m%d"))


def quarter_start(d):
    return date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def add_quarters(d, n):
    m = d.year * 12 + d.month - 1 + 3 * n
    return date(m // 12, m % 12 + 1, 1)


CUR_Q = quarter_start(TODAY)
LAST_Q = add_quarters(CUR_Q, -1)                       # the last completed quarter: the COVID-19 wave
START = add_quarters(CUR_Q, -8)                        # 8 completed quarters, plus the current one
GEN_END = add_quarters(CUR_Q, 1) - timedelta(days=1)   # generate to the end of the current quarter, cut at today
ALL_DAYS = np.array([START + timedelta(days=i) for i in range((GEN_END - START).days + 1)])

# ---- dim_date
days = [START + timedelta(days=i) for i in range((TODAY - START).days + 1)]
pdf_date = pd.DataFrame({
    "date_key": [dkey(d) for d in days],
    "calendar_date": days,
    "year": [d.year for d in days],
    "quarter": [(d.month - 1) // 3 + 1 for d in days],
    "year_quarter": [f"{d.year}-Q{(d.month - 1) // 3 + 1}" for d in days],
    "month": [d.month for d in days],
    "month_name": [d.strftime("%B") for d in days],
    "year_month": [d.strftime("%Y-%m") for d in days],
})

# ---- dim_hospital, dim_department
pdf_hosp = pd.DataFrame([
    ("H01", "Kindwell General Hospital", "Kindwell", "Central", "Teaching"),
    ("H02", "Kindwell Northgate Hospital", "Northgate", "North", "Community"),
    ("H03", "Kindwell Eastbrook Hospital", "Eastbrook", "East", "Community"),
    ("H04", "Kindwell Southmere Hospital", "Southmere", "South", "Community"),
    ("H05", "Kindwell Westridge Hospital", "Westridge", "West", "Community"),
], columns=["hospital_id", "hospital_name", "city", "region", "hospital_type"])
DEPTS = {"General Medicine": "MED", "Surgery": "SUR", "ICU": "ICU", "Maternity": "MAT"}
STAFFED = {"H01": {"General Medicine": 96, "Surgery": 64, "ICU": 24, "Maternity": 28}}   # staffed beds, flagship
for hid, f in (("H02", 1.0), ("H03", 0.9), ("H04", 1.1), ("H05", 0.85)):
    STAFFED[hid] = {"General Medicine": round(48 * f), "Surgery": round(28 * f), "ICU": round(10 * f),
                    "Maternity": round(16 * f)}
pdf_dept = pd.DataFrame([(f"{hid}-{code}", hid, dname, int(round(STAFFED[hid][dname] * 1.25)))
                         for hid in pdf_hosp.hospital_id for dname, code in DEPTS.items()],
                        columns=["department_id", "hospital_id", "department_name", "licensed_beds"])
REGION_OF = dict(zip(pdf_hosp.hospital_id, pdf_hosp.region))

# ---- dim_outbreak: the COVID-19 wave in the middle of the last completed quarter, Salmonella five quarters back
covid_start = LAST_Q + timedelta(days=28)
salm_start = add_quarters(CUR_Q, -5) + timedelta(days=20)
pdf_ob = pd.DataFrame([
    (f"OB-{salm_start.year}-01", "Eastbrook Salmonella outbreak", "Gastrointestinal", "Kindwell Eastbrook Hospital",
     salm_start, salm_start + timedelta(days=11)),
    (f"OB-{covid_start.year}-02", "COVID-19 wave", "Respiratory", "All hospitals",
     covid_start, covid_start + timedelta(days=41)),
], columns=["outbreak_id", "outbreak_name", "illness", "scope", "start_date", "end_date"])
SALM, COVID = pdf_ob.iloc[0], pdf_ob.iloc[1]

# ---- dim_patient
REGIONS = list(pdf_hosp.region)
N_PAT = 45000
pat_region = rng.choice(REGIONS, N_PAT, p=[0.30, 0.18, 0.16, 0.20, 0.16])
pat_sex = rng.choice(["F", "M"], N_PAT, p=[0.53, 0.47])
pat_age = rng.choice(["18-44", "45-64", "65-74", "75+"], N_PAT, p=[0.32, 0.30, 0.18, 0.20])
u_ins = rng.random(N_PAT)
pat_ins = np.where(np.isin(pat_age, ["65-74", "75+"]), np.where(u_ins < 0.92, "Medicare", "Commercial"),
                   np.where(u_ins < 0.58, "Commercial", np.where(u_ins < 0.88, "Medicaid", "Self-pay")))
pdf_pat = pd.DataFrame({
    "patient_id": [f"PT-{i:06d}" for i in range(1, N_PAT + 1)],
    "sex": pat_sex, "age_band": pat_age, "home_region": pat_region, "insurance_type": pat_ins,
    "first_visit_date": [START - timedelta(days=int(x)) for x in rng.integers(0, 10 * 365, N_PAT)],
})
AGE_W = {"18-44": 1.0, "45-64": 1.6, "65-74": 2.4, "75+": 3.0}    # older patients are admitted more often
POOLS = {}
for r in REGIONS:
    idx = np.flatnonzero(pat_region == r)
    w = np.array([AGE_W[a] for a in pat_age[idx]])
    POOLS[(r, "adult")] = (idx, w / w.sum())
    m = idx[(pat_sex[idx] == "F") & (pat_age[idx] == "18-44")]
    POOLS[(r, "maternity")] = (m, np.full(len(m), 1 / len(m)))

# ---- fact_bed_capacity: one row per department per month (generated to GEN_END, cut at today later)
months = pd.date_range(start=START, end=date(GEN_END.year, GEN_END.month, 1), freq="MS").date
cap_rows = []
for d in pdf_dept.itertuples(index=False):
    staffed = STAFFED[d.hospital_id][d.department_name]
    for m in months:
        beds = min(d.licensed_beds, int(round(staffed * rng.uniform(0.97, 1.02))))
        cap_rows.append((d.department_id, d.hospital_id, m, d.licensed_beds, beds))

# ---- fact_admissions
# Tuned so the network runs at about 80% occupancy without outbreak patients, the COVID-19 wave lifts its quarter
# above the 85% target, and a jump in ICU demand pushes the ICU above 90% (without outbreak patients) in the
# last two completed quarters: the capacity review story.
ALOS = {"General Medicine": 5.0, "Surgery": 4.2, "ICU": 3.8, "Maternity": 2.4}       # average nights per stay
OCC = {"General Medicine": 0.66, "Surgery": 0.73, "ICU": 0.76, "Maternity": 0.63}    # occupancy the arrivals aim at (General Medicine also gets the readmissions)
ICU_SHOCK, SHOCK_FROM = 1.28, add_quarters(CUR_Q, -2)                                # ICU demand jumps in the last two completed quarters
TYPES = {"General Medicine": [0.86, 0.04, 0.10], "Surgery": [0.35, 0.60, 0.05], "ICU": [0.70, 0.08, 0.22],
         "Maternity": [0.55, 0.45, 0.0]}                                             # Emergency, Elective, Transfer
DIAG = {"General Medicine": (["Respiratory", "Cardiac", "Infection", "Gastrointestinal", "Other"], [0.26, 0.22, 0.2, 0.14, 0.18]),
        "Surgery": (["Orthopedic", "General Surgery", "Cardiac"], [0.42, 0.43, 0.15]),
        "ICU": (["Respiratory", "Cardiac", "Sepsis", "Trauma"], [0.3, 0.3, 0.25, 0.15]),
        "Maternity": (["Childbirth"], [1.0])}
DISPO = ["Home", "Home with Care", "Transferred", "Left Against Medical Advice", "Died"]
DISPO_P = {"General Medicine": [0.70, 0.18, 0.06, 0.03, 0.03], "Surgery": [0.78, 0.16, 0.04, 0.01, 0.01],
           "ICU": [0.40, 0.25, 0.25, 0.02, 0.08], "Maternity": [0.97, 0.025, 0.004, 0.0005, 0.0005]}
READMIT = {"General Medicine": 0.15, "Surgery": 0.07, "ICU": 0.11, "Maternity": 0.02}
DAILY_RATE = {"General Medicine": 2600.0, "Surgery": 3900.0, "ICU": 7800.0, "Maternity": 2300.0}
PROCEDURE_FEE = {"General Medicine": 0.0, "Surgery": 14000.0, "ICU": 0.0, "Maternity": 3500.0}
DOCTORS = ["Dr. Priya Raman", "Dr. Marcus Webb", "Dr. Elena Ortiz", "Dr. David Chen", "Dr. Sarah Okafor",
           "Dr. Tom Lindqvist", "Dr. Aisha Bello", "Dr. Ryan Murphy", "Dr. Mei Tanaka", "Dr. Jorge Silva",
           "Dr. Hannah Kim", "Dr. Omar Haddad", "Dr. Grace Mensah", "Dr. Lukas Novak", "Dr. Fatima Zahra",
           "Dr. Ben Carter", "Dr. Ana Costa", "Dr. Ivan Petrov", "Dr. Nina Patel", "Dr. Sam Whitaker"]
DOCS_AT = {hid: DOCTORS[4 * i:4 * i + 4] for i, hid in enumerate(pdf_hosp.hospital_id)}


def stays(hid, dname, n, admit_days, alos, diag=None, outbreak=None, types=None):
    """Draw n stays. Every draw is made for every stay, so the sequence never depends on today."""
    pool, p = POOLS[(REGION_OF[hid], "maternity" if dname == "Maternity" else "adult")]
    return pd.DataFrame({
        "patient_idx": rng.choice(pool, n, p=p),
        "hospital_id": hid, "department_id": f"{hid}-{DEPTS[dname]}", "department_name": dname,
        "admit_date": list(admit_days),
        "los": np.maximum(1, np.rint(alos * rng.lognormal(-0.18, 0.6, n))).astype(int),
        "admission_type": rng.choice(["Emergency", "Elective", "Transfer"], n, p=types or TYPES[dname]),
        "diagnosis_group": [diag] * n if diag else rng.choice(DIAG[dname][0], n, p=DIAG[dname][1]),
        "outbreak_id": outbreak,
        "dispo": rng.choice(DISPO, n, p=DISPO_P[dname]),
        "u_await": rng.random(n), "u_readmit": rng.random(n), "gap": rng.integers(1, 31, n),
        "charge_f": rng.lognormal(-0.02, 0.2, n),
        "doctor": rng.choice(DOCS_AT[hid], n),
    })


parts = []
# everyday stays: Poisson arrivals per department per day
for d in pdf_dept.itertuples(index=False):
    lam = np.full(len(ALL_DAYS), OCC[d.department_name] * STAFFED[d.hospital_id][d.department_name] / ALOS[d.department_name])
    if d.department_name == "ICU":
        lam = lam * np.where(ALL_DAYS >= SHOCK_FROM, ICU_SHOCK, 1.0)
    counts = rng.poisson(lam)
    parts.append(stays(d.hospital_id, d.department_name, int(counts.sum()), np.repeat(ALL_DAYS, counts),
                       ALOS[d.department_name]))


# outbreak stays: many emergency admissions within a few weeks, ramping up and down
def outbreak(event, hospitals, peak, alos, diag):
    span = (event.end_date - event.start_date).days + 1
    shape = 1 - np.abs(np.linspace(-1, 1, span))                      # a triangle: rises, peaks, falls
    window = np.array([event.start_date + timedelta(days=i) for i in range(span)])
    for hid in hospitals:
        for dname, per_bed in peak.items():
            counts = rng.poisson(per_bed * STAFFED[hid][dname] * shape)
            parts.append(stays(hid, dname, int(counts.sum()), np.repeat(window, counts), alos[dname], diag,
                               event.outbreak_id, [1.0, 0.0, 0.0]))


outbreak(SALM, ["H03"], {"General Medicine": 0.16}, {"General Medicine": 4.0}, "Gastrointestinal")
outbreak(COVID, list(pdf_hosp.hospital_id), {"General Medicine": 0.095, "ICU": 0.03},
         {"General Medicine": 7.0, "ICU": 6.0}, "Respiratory")

adm = pd.concat(parts, ignore_index=True)
adm["discharge_date"] = [a + timedelta(days=int(l)) for a, l in zip(adm.admit_date, adm.los)]

# readmissions: an unplanned General Medicine stay 1-30 days after a discharge home (drawn for every stay)
rate = adm.department_name.map(READMIT).where(adm.outbreak_id.isna(), 0.08)
src = adm[(adm.u_readmit < rate) & adm.dispo.isin(["Home", "Home with Care", "Left Against Medical Advice"])]
back = []
for hid, g in src.groupby("hospital_id", sort=True):
    s = stays(hid, "General Medicine", len(g), [dd + timedelta(days=int(x)) for dd, x in zip(g.discharge_date, g.gap)],
              ALOS["General Medicine"], None, None, [1.0, 0.0, 0.0])
    s["patient_idx"] = g.patient_idx.values
    s["readmit_of"] = g.index.values
    back.append(s)
back = pd.concat(back, ignore_index=True)
back["discharge_date"] = [a + timedelta(days=int(l)) for a, l in zip(back.admit_date, back.los)]
back = back[back.admit_date <= GEN_END]
readmit_date = dict(zip(back.readmit_of, back.admit_date))
adm["readmit_date"] = [readmit_date.get(i) for i in adm.index]
back["readmit_date"] = None
adm = pd.concat([adm, back.drop(columns=["readmit_of"])], ignore_index=True)

# ---- cut everything at today
adm = adm[adm.admit_date <= TODAY].copy()
discharged = (adm.discharge_date <= TODAY).values
in_days = np.array([(TODAY - a).days for a in adm.admit_date])
adm["patient_days"] = np.where(discharged, adm.los, in_days)
adm["stay_status"] = np.where(discharged, "Discharged",
                              np.where((adm.u_await < 0.25) & (in_days >= adm.department_name.map(ALOS)),
                                       "Awaiting Discharge", "Admitted"))
adm["discharge_date_key"] = [dkey(x) if ok else None for x, ok in zip(adm.discharge_date, discharged)]
adm["discharge_disposition"] = [x if ok else None for x, ok in zip(adm.dispo, discharged)]
adm["readmitted_within_30_days"] = [bool(ok and r is not None and r <= TODAY)
                                    for r, ok in zip(adm.readmit_date, discharged)]
adm["total_charges"] = (adm.patient_days * adm.department_name.map(DAILY_RATE) * adm.charge_f
                        + adm.department_name.map(PROCEDURE_FEE) * adm.charge_f).round(2)
adm["patient_id"] = [f"PT-{i + 1:06d}" for i in adm.patient_idx]
adm["admit_date_key"] = [dkey(x) for x in adm.admit_date]
adm["attending_physician"] = adm.doctor
adm = adm.sort_values(["admit_date_key", "department_id", "patient_id"], kind="stable").reset_index(drop=True)
adm.insert(0, "admission_id", [f"ADM-{i:07d}" for i in range(1, len(adm) + 1)])
adm["discharge_date_key"] = adm["discharge_date_key"].astype("Int64")
pdf_adm = adm[["admission_id", "patient_id", "hospital_id", "department_id", "admit_date_key", "discharge_date_key",
               "admission_type", "diagnosis_group", "outbreak_id", "stay_status", "discharge_disposition",
               "patient_days", "readmitted_within_30_days", "total_charges", "attending_physician"]]


def month_days(m):
    return (min((pd.Timestamp(m) + pd.offsets.MonthEnd(0)).date(), TODAY) - m).days + 1


pdf_cap = pd.DataFrame(
    [(dep, hid, dkey(m), lic, beds, lic * month_days(m), beds * month_days(m))
     for dep, hid, m, lic, beds in cap_rows if m <= TODAY],
    columns=["department_id", "hospital_id", "month_key", "licensed_beds", "staffed_beds",
             "licensed_bed_days", "staffed_bed_days"])

# ---- legacy summary: patient days / licensed bed days, frozen at the end of the quarter three quarters back
cutoff = dkey(add_quarters(CUR_Q, -2) - timedelta(days=1))
dept_name = dict(zip(pdf_dept.department_id, pdf_dept.department_name))


def ym(k):
    return f"{k // 10000}-{k // 100 % 100:02d}"


a = pdf_adm[pdf_adm.admit_date_key <= cutoff].assign(year_month=lambda x: x.admit_date_key.map(ym),
                                                       department_name=lambda x: x.department_id.map(dept_name))
c = pdf_cap[pdf_cap.month_key <= cutoff].assign(year_month=lambda x: x.month_key.map(ym),
                                                department_name=lambda x: x.department_id.map(dept_name))
legacy = (c.groupby(["year_month", "department_name"]).licensed_bed_days.sum().to_frame()
          .join(a.groupby(["year_month", "department_name"]).patient_days.sum(), how="left").fillna(0).reset_index())
legacy["occupancy_rate"] = (legacy.patient_days / legacy.licensed_bed_days).round(4)
pdf_legacy = legacy[["year_month", "department_name", "patient_days", "licensed_bed_days", "occupancy_rate"]]

print({"dim_date": len(pdf_date), "dim_hospital": len(pdf_hosp), "dim_department": len(pdf_dept),
       "dim_patient": len(pdf_pat), "dim_outbreak": len(pdf_ob), "fact_bed_capacity": len(pdf_cap),
       "fact_admissions": len(pdf_adm), "legacy": len(pdf_legacy)})

# COMMAND ----------

# MAGIC %md
# MAGIC ## Load

# COMMAND ----------

from pyspark.sql import functions as F


def load(table, pdf):
    target = spark.table(f"{FQ_SCHEMA}.{table}").schema
    df = spark.createDataFrame(pdf[[f.name for f in target]])
    df = df.select([F.col(f.name).cast(f.dataType).alias(f.name) for f in target])
    df.write.insertInto(f"{FQ_SCHEMA}.{table}", overwrite=True)
    print(f"{table}: {spark.table(f'{FQ_SCHEMA}.{table}').count():,} rows")


load("dim_date", pdf_date)
load("dim_hospital", pdf_hosp)
load("dim_department", pdf_dept)
load("dim_patient", pdf_pat)
load("dim_outbreak", pdf_ob)
load("fact_bed_capacity", pdf_cap)
load("fact_admissions", pdf_adm)
load("occupancy_monthly_summary_legacy", pdf_legacy)

# COMMAND ----------

# MAGIC %md
# MAGIC ## Check the story: bed occupancy by quarter, with and without outbreak patients

# COMMAND ----------

display(spark.sql(f"""
WITH a AS (
  SELECT d.year_quarter, SUM(patient_days) AS patient_days,
         SUM(CASE WHEN outbreak_id IS NULL THEN patient_days END) AS patient_days_ex_outbreak
  FROM {S}.fact_admissions f JOIN {S}.dim_date d ON f.admit_date_key = d.date_key GROUP BY 1),
b AS (
  SELECT d.year_quarter, SUM(staffed_bed_days) AS staffed_bed_days
  FROM {S}.fact_bed_capacity f JOIN {S}.dim_date d ON f.month_key = d.date_key GROUP BY 1)
SELECT b.year_quarter, staffed_bed_days, patient_days,
       ROUND(patient_days / staffed_bed_days, 3) AS occupancy,
       ROUND(patient_days_ex_outbreak / staffed_bed_days, 3) AS occupancy_ex_outbreak
FROM b LEFT JOIN a USING (year_quarter) ORDER BY 1
"""))
