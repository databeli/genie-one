# Databricks notebook source
# MAGIC %md
# MAGIC # 10 - Connect Genie One, and use it everywhere
# MAGIC
# MAGIC Steps and copy-paste prompts; nothing runs here. Use **demo accounts**: a connector can read whatever the account you
# MAGIC sign in with can read.
# MAGIC
# MAGIC Two things sound alike. A **connector** lets Genie One reach another tool. The **Slack app** lets you reach Genie One
# MAGIC from Slack.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 1. Google Drive connector
# MAGIC
# MAGIC 1. Upload `files/Kindwell_Capacity_Committee_Minutes.docx` to Google Drive, open it, and choose
# MAGIC    **File > Save as Google Docs**. The connector reads Google Docs, not Word files.
# MAGIC 2. In Genie One, open **Connectors**, pick **Google Drive** and sign in. Google may show an "Unverified app" screen:
# MAGIC    **Advanced** continues.
# MAGIC 3. In the chat from notebook 08:
# MAGIC
# MAGIC ```
# MAGIC Find the Kindwell capacity committee minutes in my Google Drive. Does our staffing plan meet what the committee decided? If we add the beds we still need, are we inside the budget?
# MAGIC ```
# MAGIC
# MAGIC Look for: the plan misses the 85% target, and adding the missing beds breaks the $7.5M cap.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 2. Gmail connector
# MAGIC
# MAGIC ```
# MAGIC Draft an email to me with that conclusion in five lines, for the Chief Nursing Officer.
# MAGIC ```
# MAGIC
# MAGIC Open Gmail: it is in **Drafts**. The connector can draft an email, not send one.

# COMMAND ----------

# MAGIC %md
# MAGIC ## 3. Desktop and phone
# MAGIC
# MAGIC - **Desktop** (Windows, macOS 13 or later): install, **Log in** or **Enter workspace link**, open the committee chat.
# MAGIC - **Phone** (app name: Databricks Genie): same login. Open the Monday brief, then ask
# MAGIC   `How many patients are awaiting discharge right now?` Files can't be uploaded on the phone.

# COMMAND ----------

# MAGIC %md
# MAGIC # Extra: not shown in the video
# MAGIC
# MAGIC - **Chrome** (extension, Beta): every new tab opens Genie One.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Slack app
# MAGIC
# MAGIC 1. Use a Slack workspace where you are the admin. Your Slack email must match your Databricks email.
# MAGIC 2. Install the **Databricks Genie** app from the button in the docs (link in the README), then
# MAGIC    **Apps > Databricks Genie > Home > Connect to Databricks**.
# MAGIC 3. In a channel:
# MAGIC
# MAGIC ```
# MAGIC @Genie which departments should go to capacity review right now?
# MAGIC ```
# MAGIC
# MAGIC Channel replies are **public by default**: everyone in the channel sees them, including people without access to the
# MAGIC data. `/databricks-genie config` changes that.

# COMMAND ----------

# MAGIC %md
# MAGIC ## Genie One inside Claude (MCP)
# MAGIC
# MAGIC The server URL, with your own workspace host and ID (the number after `?o=` in your workspace URL):
# MAGIC
# MAGIC ```
# MAGIC https://<workspace-host>/ai-gateway/mcp-services/system.ai.genie_one_mcp?o=<workspace-id>
# MAGIC ```
# MAGIC
# MAGIC **Claude, web or desktop:** Settings > Connectors > **Add custom connector**. Paste the URL, set the OAuth client ID to
# MAGIC `https://claude.ai/oauth/mcp-oauth-client-metadata`, add it and sign in. A free Claude plan allows one custom connector.
# MAGIC
# MAGIC **Claude Code:**
# MAGIC
# MAGIC ```
# MAGIC claude mcp add --transport http --scope user --client-id https://claude.ai/oauth/claude-code-client-metadata --callback-port 3118 genie-one "https://<workspace-host>/ai-gateway/mcp-services/system.ai.genie_one_mcp?o=<workspace-id>"
# MAGIC ```
# MAGIC
# MAGIC Then `/mcp` and sign in. Ask either one:
# MAGIC
# MAGIC ```
# MAGIC Ask Genie which Kindwell departments should go to capacity review, and show me the page that defines the rule.
# MAGIC ```
# MAGIC
# MAGIC The old address, `/api/2.0/mcp/genie`, reached end of life on 30 November 2026.
