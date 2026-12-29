# Genie One demo: Kindwell Health

Hands-on demo for the Databricks **Genie One** video on the [DataBeli YouTube channel](https://www.youtube.com/@DataBeli).

Kindwell Health, a made-up network of five hospitals, has a full ICU and a plan to open six more beds. You use Genie One
to work out whether that is enough, from governed data, a PDF, a CSV and a Google Doc. Then you turn the answer into a
deck, a dashboard, a memo and a weekly brief. All data and documents are synthetic.

## What you need

- A Databricks workspace with Unity Catalog, serverless compute and a SQL warehouse. The demo was built on
  Databricks Free Edition.
- Permission to create a catalog, governed tags, Domains and Pages. A workspace admin on Free Edition has it.
- For slides and dashboards in notebook 09: **Artifacts** (Beta), which an admin turns on in **Settings > Previews**.
- For notebook 10: a Google account for Drive and Gmail. Use a demo account.

## Get it into your workspace

Clone this repo as a Git folder (**Workspace > Create > Git folder**), or use the Databricks CLI from this folder:

```bash
databricks workspace import-dir . /Users/<you>/genie_one_demo
```

Download the three documents in `files/` to your computer too: you upload them in the chat and to Google Drive.

## Set up: run 00 to 07 in order

Everything is created by code, with no UI steps.

| Notebook | What it does |
| --- | --- |
| `00_config` | Catalog and schema names. The other notebooks call it |
| `01_create_data` | 8 tables of hospital stays, beds, patients and outbreaks |
| `02_metric_views` | 2 metric views: `mv_admissions` and `mv_bed_capacity` |
| `03_certification` | Certifies the good assets and marks the old summary table as deprecated |
| `04_domains` | 4 Domains: Clinical, Capacity, Performance, Patients |
| `05_genie_agent` | The Genie Agent *Kindwell Hospital Analytics*, in its domains and certified |
| `06_pages` | 6 Pages with the business definitions and rules |
| `07_check_and_answer_key` | Checks the setup, then works out the right answers in SQL. Reads only |

The data follows the calendar, so your numbers can differ from the video. Compare Genie One's answers with notebook 07.
In a new calendar quarter, run 01 to 05 again, then 07.

## Use Genie One: 08 to 10

These hold steps and copy-paste prompts; there is nothing to run.

| Notebook | What it covers |
| --- | --- |
| `08_ask_and_analyse` | Questions on governed data, a PDF, a what-if on a CSV, memory |
| `09_create_and_automate` | Slide deck, dashboard, document, skill, schedule |
| `10_connect_and_everywhere` | Google Drive, Gmail, desktop and phone. Extra, not in the video: Slack, Chrome, Claude |

| File | Used in |
| --- | --- |
| `files/Kindwell_ICU_Escalation_Protocol.pdf` | 08: upload in the chat |
| `files/icu_staffing_plan_2027.csv` | 08: upload in the chat |
| `files/Kindwell_Capacity_Committee_Minutes.docx` | 10: put in Google Drive, save as a Google Doc |

**Tip:** name the page when you ask about a business rule ("Use the capacity review rule on our Bed Occupancy page").
A looser question can get an invented threshold, so check the answer and the page it cites.

## Clean up

1. In Genie One, delete the scheduled task, skill, memories, deck and dashboard, and disconnect the connectors.
2. Move the agent *Kindwell Hospital Analytics* to the trash.
3. Run `99_reset_demo` with the widget `confirm` set to `yes`. It permanently deletes the demo's Pages, Domains and tags.
4. To remove the data too, run `DROP CATALOG kindwell CASCADE`.

## Links

[Slack app](https://docs.databricks.com/aws/en/genie-one/genie-slack) ·
[Desktop](https://docs.databricks.com/aws/en/genie-one/desktop) ·
[Mobile](https://docs.databricks.com/aws/en/genie-one/mobile) ·
[Chrome](https://docs.databricks.com/aws/en/genie-one/chrome-extension) ·
[Genie One MCP server](https://docs.databricks.com/aws/en/agents/mcp-tools/genie-mcp)
