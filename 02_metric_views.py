# Databricks notebook source
# MAGIC %md
# MAGIC # 02 - Metric views
# MAGIC
# MAGIC | Metric view | Source | Joined dimensions |
# MAGIC |---|---|---|
# MAGIC | `mv_admissions` | `fact_admissions` | `dim_date` (admission date), `dim_department`, `dim_hospital`, `dim_patient`, `dim_outbreak` |
# MAGIC | `mv_bed_capacity` | `fact_bed_capacity` | `dim_date` (month), `dim_department`, `dim_hospital` |
# MAGIC
# MAGIC Every dimension and measure has a `display_name`, a `comment` and `synonyms`, which is
# MAGIC what Unity Ontology and Genie read. YAML spec **1.1** (`comment:`, not `description:`).
# MAGIC
# MAGIC **Bed occupancy is deliberately not a measure here.** It divides patient days (from admissions) by
# MAGIC staffed bed days (from bed capacity), two different facts, and a metric view only aggregates its own
# MAGIC source plus its joined dimensions. Its governed formula lives in a **Page** (notebook 06), which is
# MAGIC the point of the demo: the ontology tells Genie how to combine the two metric views.

# COMMAND ----------

# MAGIC %run ./00_config

# COMMAND ----------

def money(places=0):
    return f"""
    format:
      type: currency
      currency_code: USD
      decimal_places:
        type: exact
        places: {places}"""


def number(places=0):
    return f"""
    format:
      type: number
      decimal_places:
        type: exact
        places: {places}"""


PCT_FMT = """
    format:
      type: percentage
      decimal_places:
        type: exact
        places: 1"""

PLACE_DIMS = """
  - name: department
    expr: dept.department_name
    display_name: "Department"
    comment: "General Medicine, Surgery, ICU or Maternity. The same department names exist in every hospital."
    synonyms: ["ward", "unit", "service line", "specialty"]
  - name: hospital
    expr: hosp.hospital_name
    display_name: "Hospital"
    comment: "One of the five Kindwell hospitals"
    synonyms: ["site", "facility", "campus"]
  - name: region
    expr: hosp.region
    display_name: "Region"
    comment: "Region of the hospital: Central, North, East, South, West"
    synonyms: ["area", "geography"]
  - name: hospital_type
    expr: hosp.hospital_type
    display_name: "Hospital Type"
    comment: "Teaching (the flagship, Kindwell General) or Community"
    synonyms: ["teaching vs community"]"""

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE VIEW {FQ_SCHEMA}.mv_admissions
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Hospital stays by admission date: admissions, patient days, length of stay, readmissions, current inpatients. For bed occupancy, divide patient days by staffed bed days from mv_bed_capacity (see the Bed Occupancy page)."

source: {FQ_SCHEMA}.fact_admissions

joins:
  - name: admit_day
    source: {FQ_SCHEMA}.dim_date
    on: source.admit_date_key = admit_day.date_key
  - name: dept
    source: {FQ_SCHEMA}.dim_department
    on: source.department_id = dept.department_id
  - name: hosp
    source: {FQ_SCHEMA}.dim_hospital
    on: source.hospital_id = hosp.hospital_id
  - name: pat
    source: {FQ_SCHEMA}.dim_patient
    on: source.patient_id = pat.patient_id
  - name: ob
    source: {FQ_SCHEMA}.dim_outbreak
    on: source.outbreak_id = ob.outbreak_id

dimensions:
  - name: admit_date
    expr: admit_day.calendar_date
    display_name: "Admission Date"
    comment: "Day the patient was admitted. Stays and their patient days count in the period of the admission date."
    synonyms: ["admission date", "admit date", "date admitted"]
  - name: admit_year
    expr: admit_day.year
    display_name: "Admission Year"
    synonyms: ["year"]
  - name: admit_quarter
    expr: admit_day.year_quarter
    display_name: "Admission Quarter"
    comment: "Year and quarter of the admission date, e.g. 2026-Q3"
    synonyms: ["quarter"]
  - name: admit_month
    expr: admit_day.year_month
    display_name: "Admission Month"
    synonyms: ["month"]
{PLACE_DIMS}
  - name: admission_type
    expr: source.admission_type
    display_name: "Admission Type"
    comment: "Emergency, Elective (planned) or Transfer (from another hospital)"
    synonyms: ["emergency vs elective", "planned vs unplanned"]
  - name: diagnosis_group
    expr: source.diagnosis_group
    display_name: "Diagnosis Group"
    comment: "Main reason for the stay, e.g. Respiratory, Cardiac, Orthopedic, Childbirth"
    synonyms: ["diagnosis", "condition", "reason for admission"]
  - name: stay_status
    expr: source.stay_status
    display_name: "Stay Status"
    comment: "Admitted, Awaiting Discharge or Discharged. Current inpatients = Admitted + Awaiting Discharge."
    synonyms: ["status", "patient status"]
  - name: discharge_disposition
    expr: source.discharge_disposition
    display_name: "Discharge Disposition"
    comment: "Where the patient went: Home, Home with Care, Transferred, Left Against Medical Advice, Died"
    synonyms: ["discharged to", "discharge destination"]
  - name: is_outbreak
    expr: CASE WHEN source.outbreak_id IS NOT NULL THEN 'Outbreak' ELSE 'Non-outbreak' END
    display_name: "Outbreak vs Non-outbreak"
    comment: "Outbreak if the stay belongs to a disease outbreak, otherwise Non-outbreak (everyday demand)"
    synonyms: ["outbreak flag", "surge flag"]
  - name: outbreak_name
    expr: ob.outbreak_name
    display_name: "Outbreak"
    synonyms: ["outbreak", "epidemic", "wave"]
  - name: attending_physician
    expr: source.attending_physician
    display_name: "Attending Physician"
    synonyms: ["doctor", "physician", "consultant"]
  - name: age_band
    expr: pat.age_band
    display_name: "Age Band"
    synonyms: ["age", "age group"]
  - name: sex
    expr: pat.sex
    display_name: "Sex"
    synonyms: ["gender"]
  - name: insurance_type
    expr: pat.insurance_type
    display_name: "Insurance Type"
    comment: "Who pays: Medicare, Medicaid, Commercial or Self-pay"
    synonyms: ["payer", "payor", "insurance"]

measures:
  - name: admissions
    expr: COUNT(source.admission_id)
    display_name: "Admissions"
    comment: "Number of hospital stays started in the period"
    synonyms: ["admissions", "stays", "number of admissions", "patients admitted"]{number()}
  - name: discharges
    expr: COUNT(source.admission_id) FILTER (WHERE source.stay_status = 'Discharged')
    display_name: "Discharges"
    comment: "Stays that have ended"
    synonyms: ["discharges", "discharged patients"]{number()}
  - name: current_inpatients
    expr: COUNT(source.admission_id) FILTER (WHERE source.stay_status IN ('Admitted', 'Awaiting Discharge'))
    display_name: "Current Inpatients"
    comment: "Patients in a bed now: status Admitted or Awaiting Discharge (see the Current Inpatient page)"
    synonyms: ["current inpatients", "patients in hospital", "census", "occupied beds"]{number()}
  - name: patient_days
    expr: SUM(source.patient_days)
    display_name: "Patient Days"
    comment: "Nights patients spent in hospital. The numerator of bed occupancy."
    synonyms: ["patient days", "inpatient days", "bed days used", "occupied bed days"]{number()}
  - name: outbreak_patient_days
    expr: SUM(source.patient_days) FILTER (WHERE source.outbreak_id IS NOT NULL)
    display_name: "Outbreak Patient Days"
    comment: "Patient days of stays that belong to a disease outbreak"
    synonyms: ["outbreak days", "surge patient days"]{number()}
  - name: avg_length_of_stay
    expr: SUM(source.patient_days) FILTER (WHERE source.stay_status = 'Discharged') / COUNT(source.admission_id) FILTER (WHERE source.stay_status = 'Discharged')
    display_name: "Average Length of Stay"
    comment: "Patient days per discharged stay. Patients still in hospital are left out."
    synonyms: ["ALOS", "length of stay", "LOS", "average stay"]{number(1)}
  - name: readmission_rate
    expr: COUNT(source.admission_id) FILTER (WHERE source.readmitted_within_30_days) / COUNT(source.admission_id) FILTER (WHERE source.stay_status = 'Discharged' AND source.discharge_disposition IN ('Home', 'Home with Care', 'Left Against Medical Advice'))
    display_name: "30-Day Readmission Rate"
    comment: "Share of stays discharged alive and not transferred whose patient came back as an emergency within 30 days (see the 30-Day Readmission page)"
    synonyms: ["readmission rate", "readmissions", "30-day readmissions", "bounce-back rate"]{PCT_FMT}
  - name: total_charges
    expr: SUM(source.total_charges)
    display_name: "Total Charges"
    comment: "Charges billed for the stays, USD"
    synonyms: ["charges", "billing", "cost of care"]{money()}
$$
""")
print("mv_admissions created")

# COMMAND ----------

spark.sql(f"""
CREATE OR REPLACE VIEW {FQ_SCHEMA}.mv_bed_capacity
WITH METRICS
LANGUAGE YAML
AS $$
version: 1.1
comment: "Beds by month: staffed and licensed bed days. Staffed bed days are the denominator of bed occupancy (see the Bed Occupancy and Staffed Bed pages)."

source: {FQ_SCHEMA}.fact_bed_capacity

joins:
  - name: cal
    source: {FQ_SCHEMA}.dim_date
    on: source.month_key = cal.date_key
  - name: dept
    source: {FQ_SCHEMA}.dim_department
    on: source.department_id = dept.department_id
  - name: hosp
    source: {FQ_SCHEMA}.dim_hospital
    on: source.hospital_id = hosp.hospital_id

dimensions:
  - name: capacity_month
    expr: cal.year_month
    display_name: "Month"
    synonyms: ["month"]
  - name: capacity_quarter
    expr: cal.year_quarter
    display_name: "Quarter"
    comment: "Year and quarter, e.g. 2026-Q3"
    synonyms: ["quarter"]
  - name: capacity_year
    expr: cal.year
    display_name: "Year"
    synonyms: ["year"]
{PLACE_DIMS}

measures:
  - name: staffed_bed_days
    expr: SUM(source.staffed_bed_days)
    display_name: "Staffed Bed Days"
    comment: "Staffed beds x days. The denominator of bed occupancy."
    synonyms: ["available bed days", "bed days", "capacity"]{number()}
  - name: licensed_bed_days
    expr: SUM(source.licensed_bed_days)
    display_name: "Licensed Bed Days"
    comment: "Licensed beds x days: the legal maximum, not what is open. Don't use it for occupancy."
    synonyms: ["licensed capacity"]{number()}
  - name: staffing_rate
    expr: SUM(source.staffed_bed_days) / SUM(source.licensed_bed_days)
    display_name: "Staffed Share of Licensed Beds"
    comment: "Staffed bed days divided by licensed bed days"
    synonyms: ["staffing rate", "beds open"]{PCT_FMT}
$$
""")
print("mv_bed_capacity created")

# COMMAND ----------

# MAGIC %md
# MAGIC ## Check: bed occupancy by quarter from the two metric views

# COMMAND ----------

display(spark.sql(f"""
WITH a AS (SELECT admit_quarter AS quarter, MEASURE(patient_days) AS patient_days,
                  MEASURE(outbreak_patient_days) AS outbreak_days, MEASURE(admissions) AS admissions
           FROM {FQ_SCHEMA}.mv_admissions GROUP BY ALL),
     b AS (SELECT capacity_quarter AS quarter, MEASURE(staffed_bed_days) AS staffed_bed_days
           FROM {FQ_SCHEMA}.mv_bed_capacity GROUP BY ALL)
SELECT quarter, admissions, staffed_bed_days, patient_days,
       ROUND(patient_days / staffed_bed_days, 3) AS occupancy,
       ROUND((patient_days - COALESCE(outbreak_days, 0)) / staffed_bed_days, 3) AS occupancy_ex_outbreak
FROM b LEFT JOIN a USING (quarter) ORDER BY quarter
"""))
