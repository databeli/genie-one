# Databricks notebook source
# MAGIC %md
# MAGIC # 08 - Ask and analyse in Genie One
# MAGIC
# MAGIC Steps and copy-paste prompts; nothing runs here. You are the **Head of Operations** at Kindwell Health, and the
# MAGIC capacity committee meets on Monday. Check each answer against notebook 07.
# MAGIC
# MAGIC **Open Genie One:** the app switcher, or add `/one` to your workspace URL. Keep steps 1-4 in **one chat**: each builds
# MAGIC on the last. The two files are in the `files` folder of this repo; download them to your computer first.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. A question the ontology answers
# MAGIC
# MAGIC ```
# MAGIC Use the capacity review rule on our Bed Occupancy page. Which departments go to capacity review, and what was their occupancy in each quarter the rule looks at?
# MAGIC ```
# MAGIC
# MAGIC Name the page. A looser question ("which departments should go to capacity review right now?") can get an
# MAGIC invented threshold, or an old answer from a past chat.
# MAGIC
# MAGIC Look for: **ICU only**, above 90% in both quarters, and the **Bed Occupancy** page cited. Open the citation and the SQL.
# MAGIC
# MAGIC ```
# MAGIC Break the ICU down by hospital for the last completed quarter, without outbreak patients. Show a chart against our 85% target.
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Add a PDF: rules that are not in Databricks
# MAGIC
# MAGIC Click **+**, upload `Kindwell_ICU_Escalation_Protocol.pdf`, then ask:
# MAGIC
# MAGIC ```
# MAGIC Using this protocol, what escalation level is each hospital's ICU at, and what does each one have to do?
# MAGIC ```
# MAGIC
# MAGIC Look for: Red and Amber hospitals that match notebook 07, and the actions from the PDF.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Add a CSV: is the plan enough?
# MAGIC
# MAGIC Upload `icu_staffing_plan_2027.csv`, then ask:
# MAGIC
# MAGIC ```
# MAGIC This is our plan to open ICU beds. If last quarter's patients came again, without outbreak patients, what would network ICU occupancy be with these extra beds? Is it below our 85% target? If not, how many beds do we need? Run the calculation in code and plot occupancy for 0 to 10 extra beds.
# MAGIC ```
# MAGIC
# MAGIC Look for: the 6 planned beds are **not** enough. Code execution needs workspace access, not consumer access only.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. Memory
# MAGIC
# MAGIC ```
# MAGIC Remember that I am the Head of Operations at Kindwell, and that I always want occupancy without outbreak patients first, then with them.
# MAGIC ```
# MAGIC
# MAGIC Start a **new chat** and ask:
# MAGIC
# MAGIC ```
# MAGIC What was our bed occupancy last quarter?
# MAGIC ```
# MAGIC
# MAGIC Look for: the figure without outbreak patients first. Then open **Customizations > Memory** to see it and delete it.
