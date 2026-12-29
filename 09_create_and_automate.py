# Databricks notebook source
# MAGIC %md
# MAGIC # 09 - Create, save and schedule in Genie One
# MAGIC
# MAGIC Steps and copy-paste prompts; nothing runs here. Carry on in the chat from notebook 08 (steps 1-3).
# MAGIC
# MAGIC **Turn on first:** a workspace admin turns on **Artifacts** (Beta) in **Settings > Previews**. Slides and dashboards
# MAGIC need it.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. A slide deck
# MAGIC
# MAGIC ```
# MAGIC Make a 4-slide deck for the capacity committee: which department goes to review and why, ICU occupancy by hospital with the escalation level, the gap in the staffing plan, and the decision we need. Add speaker notes.
# MAGIC ```
# MAGIC
# MAGIC Open it, change one title by hand, select a chart and use **Ask Genie** to change it. Then **Present**, and kebab menu >
# MAGIC **Download PDF**. (There is no PowerPoint export in the docs.)

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. A dashboard
# MAGIC
# MAGIC ```
# MAGIC Build a dashboard called Kindwell Bed Capacity: tiles for current inpatients, patients awaiting discharge and last quarter's occupancy without outbreak patients, occupancy by quarter and department, and ICU occupancy by hospital. Add a hospital filter.
# MAGIC ```
# MAGIC
# MAGIC With live data, each viewer sees only what their own permissions allow. A deck with live data can't be saved as a PDF.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. A document
# MAGIC
# MAGIC ```
# MAGIC Draft a one-page memo to the Chief Nursing Officer: the ICU goes to capacity review, the plan is short of the target, and the decision we need by Friday. Cite the pages and files you used.
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ## 4. A skill: do it the same way every time
# MAGIC
# MAGIC ```
# MAGIC Save this as a skill called capacity-review-brief. It should apply the capacity review rule on our Bed Occupancy page to the last two completed quarters, break each department in review down by hospital, count patients awaiting discharge, and end with the decision needed. One page, percentages with one decimal.
# MAGIC ```
# MAGIC
# MAGIC Then, in a **new chat**:
# MAGIC
# MAGIC ```
# MAGIC /capacity-review-brief
# MAGIC ```

# COMMAND ----------

# MAGIC %md
# MAGIC ## 5. A schedule: every Monday, without you
# MAGIC
# MAGIC ```
# MAGIC Run the capacity-review-brief skill every Monday at 8:00 in my time zone and email me the result.
# MAGIC ```
# MAGIC
# MAGIC Open **Schedules**, check the task, and click **Run now**. The result lands in a chat thread and in your inbox, with
# MAGIC a PDF. **Pause or delete the task when you are done**, so it doesn't keep using your allowance.
