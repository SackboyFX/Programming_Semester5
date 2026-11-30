from nicegui import ui, app, run
import ifcopenshell
import ifcopenshell.util.element
from checker import Checker, rulecheck, savecheck, summarize, writeback, collect_by_element, element_status
import pandas as pd
import io
import datetime


model = None            # the uploaded IFC model
ifc_name = None         # its file name, for the download name of the checked IFC
ruleset = None          # the uploaded rules Excel (sheet "Rules")
checker = None          # the Checker of the last check
results = None          # the results of the last check {sheet name: DataFrame}
report_bytes = None     # the finished Excel report, built in the background after the check
ifc_bytes = None        # the finished checked IFC, built in the background after the check
sitelocation = "03 Neu"

# Colours: bold accents on grey tones
ACCENT = "#2D5BFF"      # electric blue: buttons, step numbers
PASS_C = "#1FA463"      # green
FAIL_C = "#E5383B"      # red
INK = "#1E2126"         # near-black: header, headings
GREY = "#6B7079"        # secondary text

######################################################### All Functions come here ###############################################################

#IFC Upload: Accept Upload Function
async def load_ifc(document):
    global model, ifc_name
    data = await document.file.read()                       # the file's bytes
    model = ifcopenshell.file.from_string(data.decode())    # IFC is text: decode the bytes and open the model directly from memory
    ifc_name = document.file.name
    sites = [s.Name for s in model.by_type("IfcSite")]
    ifc_status.set_text(f"{ifc_name} · {len(model.by_type('IfcElement'))} elements · sites: {', '.join(sites)}")
    print("A file arrived:", ifc_name)

#IFC Upload: Reject Upload Function
async def reject_ifc(document):
    ui.notify('File rejected - Only .IFC files allowed', type="negative")

#Excel Upload: Accept Upload Function
async def load_excel_ruleset(excel):
    global ruleset
    data = await excel.file.read()                                  # the file's bytes
    ruleset = pd.read_excel(io.BytesIO(data), sheet_name="Rules")   # xlsx is binary: no decode, BytesIO makes the bytes look like a file
    rules_status.set_text(f"{excel.file.name} · {len(ruleset)} rules")
    print("A file arrived:", excel.file.name)

#Excel Upload: Reject Upload Function
async def reject_excel_ruleset(excel):
    ui.notify('File rejected - Only .xlsx files allowed', type="negative")


#Check button: run all rules, show the results, then build both files in the background
async def runcheck():
    global checker, results, report_bytes, ifc_bytes

    if model is None or ruleset is None:
        ui.notify("Upload an IFC and a ruleset first", type="warning")
        return

    check_button.props("loading")              # spinner on the button while checking
    report_bytes = None                        # old files belong to the old check
    ifc_bytes = None

    # run.io_bound runs the work in a background thread, so the window doesn't freeze meanwhile
    checker = Checker(model, sitelocation)
    results = await run.io_bound(rulecheck, checker, ruleset)
    check_button.props(remove="loading")

    if not results:
        ui.notify("No rule could be checked - look at the terminal for errors", type="negative")
        return

    show_results()
    await build_files()


#Fill the results section: key figures, summary per rule, download buttons, details
def show_results():
    global report_button, ifc_button
    statuses = [element_status(r) for r in collect_by_element(results).values()]
    failed = sum(1 for s in statuses if s != "PASS")

    results_area.clear()
    with results_area:
        section_title("03", "Results")

        # key figures
        with ui.row().classes("w-full gap-4 no-wrap"):
            kpi("Elements checked", len(statuses), INK)
            kpi("Passed", len(statuses) - failed, PASS_C)
            kpi("Failed", failed, FAIL_C)
            kpi("Rules", len(results), ACCENT)

        # summary: one row per rule
        with ui.card().classes("w-full p-0 shadow-none border border-gray-200"):
            make_table(summarize(results)).classes("w-full").props("flat")

        # downloads: start disabled with a spinner, enabled by build_files() when the files are ready
        section_title("04", "Downloads")
        with ui.row().classes("gap-3"):
            report_button = ui.button("Report (Excel)", icon="table_view", on_click=download_report).props("unelevated loading").classes("px-5")
            ifc_button = ui.button("Checked IFC", icon="view_in_ar", on_click=download_ifc).props("unelevated loading").classes("px-5")
            report_button.disable()
            ifc_button.disable()
        ui.label("Red = rule failed, green = all passed. In BIMvision: Groups → “PsetCheck FAIL” → Hide unselected.").classes("text-sm").style(f"color:{GREY}")

        # details: the full table of one rule
        section_title("05", "Details per rule")
        ui.select(list(results), label="Choose a rule", on_change=lambda e: generatetable(results[e.value])).classes("w-96").props("outlined dense")

    table_area.clear()


#Build the Excel report and the checked IFC in the background, right after the check
async def build_files():
    global report_bytes, ifc_bytes

    def make_report():
        buffer = io.BytesIO()                 # an empty "file" that lives in memory
        savecheck(results, buffer)            # ExcelWriter writes into it instead of onto disk
        return buffer.getvalue()

    def make_ifc():
        writeback(checker, results)                    # PsetCheck + colours + groups into the model
        return checker.model.to_string().encode()      # model → text → bytes (the upload, in reverse)

    check_button.disable()                    # no new check while the model is being written

    report_bytes = await run.io_bound(make_report)
    report_button.props(remove="loading")
    report_button.enable()

    ifc_bytes = await run.io_bound(make_ifc)
    ifc_button.props(remove="loading")
    ifc_button.enable()

    check_button.enable()
    ui.notify("Report and checked IFC are ready", type="positive")


#Download buttons: the files are already built, so they just hand them over
def download_report():
    ui.download.content(report_bytes, f"Rule Check {datetime.date.today()}.xlsx")

def download_ifc():
    ui.download.content(ifc_bytes, ifc_name.removesuffix(".ifc") + "_checked.ifc")


#Show the full result table of one rule in table_area
def generatetable(dftable):
    table_area.clear()          # remove the old table
    with table_area:            # "everything created in here goes into the box"
        with ui.card().classes("w-full p-0 shadow-none border border-gray-200"):
            make_table(dftable).classes("w-full max-h-[480px]").props("flat virtual-scroll")


#Small building blocks for the layout
def make_table(df):
    """ui.table from a DataFrame, with all columns left-aligned (the default right-aligns the text columns)."""
    table = ui.table.from_pandas(df)
    table.columns = [{**column, "align": "left"} for column in table.columns]
    return table

def section_title(number, text):
    with ui.row().classes("items-baseline gap-3 mt-6"):
        ui.label(number).classes("text-sm font-bold tracking-widest").style(f"color:{ACCENT}")
        ui.label(text).classes("text-xl font-bold").style(f"color:{INK}")

def kpi(label, value, colour):
    with ui.card().classes("flex-1 p-4 shadow-none border border-gray-200").style(f"border-top: 4px solid {colour}"):
        ui.label(str(value)).classes("text-3xl font-bold").style(f"color:{colour}")
        ui.label(label).classes("text-sm").style(f"color:{GREY}")

def step_card(number, title, hint):
    card = ui.card().classes("flex-1 p-5 shadow-none border border-gray-200")
    with card:
        with ui.row().classes("items-center gap-3"):
            ui.label(number).classes("text-white text-sm font-bold rounded px-2 py-1").style(f"background:{ACCENT}")
            ui.label(title).classes("text-lg font-bold").style(f"color:{INK}")
        ui.label(hint).classes("text-sm").style(f"color:{GREY}")
    return card



######################################################### All UI, NICEGUI comes here ###############################################################

ui.colors(primary=ACCENT, positive=PASS_C, negative=FAIL_C)
ui.query("body").style("background:#F1F2F4")

#Header bar
with ui.header().classes("items-center px-8 py-3").style(f"background:{INK}"):
    ui.label("■").classes("text-2xl").style(f"color:{ACCENT}")
    ui.label("PsetCheck").classes("text-xl font-bold text-white tracking-tight")
    ui.label("IFC property check").classes("text-sm").style("color:#9BA0A8")
    ui.space()
    ui.label(f"Site: {sitelocation}").classes("text-sm").style("color:#9BA0A8")

with ui.column().classes("w-full max-w-5xl mx-auto px-6 py-6 gap-2"):

    #Step 1: the two uploads side by side
    section_title("01", "Files")
    with ui.row().classes("w-full gap-4 no-wrap"):
        with step_card("IFC", "Model", "The IFC to check"):
            ui.upload(on_upload=load_ifc, on_rejected=reject_ifc, auto_upload=True
                      ).props("accept=.ifc flat bordered").classes("w-full")
            ifc_status = ui.label("No model yet").classes("text-sm font-medium").style(f"color:{GREY}")
        with step_card("XLSX", "Rules", "Rules Excel with a sheet “Rules”"):
            ui.upload(on_upload=load_excel_ruleset, on_rejected=reject_excel_ruleset, auto_upload=True
                      ).props("accept=.xlsx flat bordered").classes("w-full")
            rules_status = ui.label("No rules yet").classes("text-sm font-medium").style(f"color:{GREY}")

    #Step 2: the check
    section_title("02", "Check")
    check_button = ui.button("Run check", icon="play_arrow", on_click=runcheck).props("unelevated size=lg").classes("w-full py-3 text-base")

    #Empty boxes, filled after a check
    results_area = ui.column().classes("w-full gap-3")    # key figures, summary, downloads, rule picker
    table_area = ui.column().classes("w-full")            # full table of the picked rule

report_button = None    # created in show_results()
ifc_button = None



####################################################  Setup #########################################################################################

app.native.settings['ALLOW_DOWNLOADS'] = True
ui.run(native=True, title="PsetCheck")
