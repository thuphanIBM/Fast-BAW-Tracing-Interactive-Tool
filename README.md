Dynamic BAW Trace Configuration with Interactive Interface
This notebook demonstrates how to effectively enable/disable tracing on BAW instances in a CP4BA enviornment.

Key Features
⚡ Instant activation – under 3 minutes 
🎯 Zero downtime 
🤖 Intelligent - auto-detects environment 
🔄 Quick toggle - enable/disable on demand 
📊 Multi-instance support 
📥 Automated log download & collection

Prerequisites
OpenShift CLI (oc) installed
Logged into OpenShift cluster
Python packages: ipywidgets, IPython
Require a cluster administrator to run the tool

Run command in the cell:
###### Import and run the interactive UI
from fast_baw_trace_jupyter import create_interactive_ui
create_interactive_ui()
